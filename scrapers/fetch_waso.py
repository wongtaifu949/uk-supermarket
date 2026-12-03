import argparse
import csv
import os
import re
import time
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

BASE_URL = "https://waso.uk"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
}
FIELDNAMES = [
    "store",
    "id",
    "sku",
    "name",
    "current_price",
    "regular_price",
    "on_sale",
    "in_stock",
    "categories",
    "url",
    "image_url",
]

# Waso 為 Ruby on Rails 網站（非 Shopify，/products.json 會回傳 404），
# 因此透過主要分類頁（Groceries 與 WASO-Dishes）分頁抓取。
CATEGORIES = [
    ("Groceries", "/categories/Groceries"),
    ("WASO Dishes", "/categories/WASO-Dishes"),
]

MVP_CATEGORIES = [
    ("Noodles", "/categories/Noodles"),
    ("Snacks", "/categories/Snacks"),
    ("Snacks & Confectionery", "/categories/Snacks-and-Confectionery"),
    ("Beverage", "/categories/Beverage"),
    ("Seasoning & Condiments", "/categories/Seasoning-and-Condiments"),
    ("Soup, Miso & Curry", "/categories/Soup-Miso-soup-and-Curry"),
    ("Powdered, Dried & Canned", "/categories/Powdered-Dried-and-Canned-Food"),
    ("Inspiration & Offers", "/categories/Inspiration--Offers"),
]


def parse_price(text):
    if not text:
        return None
    m = re.search(r"£\s*([\d,]+(?:\.\d{1,2})?)", text)
    if not m:
        return None
    return round(float(m.group(1).replace(",", "")), 2)


def parse_product_card(card, category_name):
    testid = card.get("data-testid", "")
    prod_id = testid.replace("product-card-", "") if testid.startswith("product-card-") else ""

    link = card.select_one("a[data-select-item-product-id]")
    if not prod_id and link:
        prod_id = link.get("data-select-item-product-id", "")

    href = link.get("href", "") if link else ""
    url = urljoin(BASE_URL, href) if href else ""

    img = card.select_one("img[data-id]") or card.select_one("img")
    image_url = img.get("src", "") if img else ""

    name_el = card.select_one('[data-testid="product-name"]')
    name = name_el.get_text(" ", strip=True) if name_el else (img.get("alt", "") if img else "")

    # 價格解析：粗體為現價，刪除線為原價
    cur_el = card.select_one("span.tw\\:text-content-emphasis")
    current_price = parse_price(cur_el.get_text("", strip=True)) if cur_el else None

    reg_el = card.select_one("span.tw\\:line-through")
    reg_price_parsed = parse_price(reg_el.get_text("", strip=True)) if reg_el else None

    if current_price is not None and reg_price_parsed is not None and reg_price_parsed > current_price:
        regular_price = reg_price_parsed
        on_sale = True
    else:
        regular_price = current_price
        on_sale = False

    # 庫存狀態：按鈕區顯示 "Sold Out" 為缺貨，"Add to Cart" 為有貨
    btn_wrap = card.select_one(f'[data-testid="product-button-{prod_id}"]') if prod_id else None
    btn_text = btn_wrap.get_text(" ", strip=True).lower() if btn_wrap else ""
    in_stock = ("add to cart" in btn_text) and ("sold out" not in btn_text)

    return {
        "store": "Waso",
        "id": prod_id,
        "sku": "",  # Waso 列表頁未提供 SKU 欄位
        "name": name,
        "current_price": current_price,
        "regular_price": regular_price,
        "on_sale": on_sale,
        "in_stock": in_stock,
        "categories": category_name,
        "url": url,
        "image_url": image_url,
    }


def fetch_all_waso(scope="all", max_pages=None):
    products_by_id = {}
    pages_fetched = 0
    target_cats = MVP_CATEGORIES if scope == "mvp" else CATEGORIES

    for cat_name, cat_path in target_cats:
        page = 1
        while True:
            if max_pages is not None and pages_fetched >= max_pages:
                print(f"已達測試上限 max_pages={max_pages}，停止抓取。")
                return list(products_by_id.values())

            url = f"{BASE_URL}{cat_path}"
            pages_fetched += 1
            print(f"正在抓取 [{cat_name}] 第 {page} 頁 (總第 {pages_fetched} 頁)...")

            try:
                resp = requests.get(url, params={"page": page}, headers=HEADERS, timeout=20)
            except requests.RequestException as e:
                print(f"請求失敗 ({url}?page={page}): {e}")
                break

            if resp.status_code != 200:
                print(f"停止抓取 [{cat_name}]，HTTP 狀態碼: {resp.status_code}")
                break

            soup = BeautifulSoup(resp.text, "html.parser")
            cards = soup.select('div[data-testid^="product-card-"]')
            if not cards:
                print(f"[{cat_name}] 第 {page} 頁無商品，切換下一個分類。")
                break

            new_count = 0
            for card in cards:
                row = parse_product_card(card, cat_name)
                pid = row["id"]
                if pid:
                    if pid not in products_by_id:
                        products_by_id[pid] = row
                        new_count += 1
                    else:
                        # 若跨分類重複出現，合併分類名稱
                        existing_cats = products_by_id[pid]["categories"].split(", ")
                        if cat_name not in existing_cats:
                            existing_cats.append(cat_name)
                            products_by_id[pid]["categories"] = ", ".join(existing_cats)

            print(f"  本頁解析 {len(cards)} 件，新增 {new_count} 件（累計 {len(products_by_id)} 件）")

            # 檢查是否有下一頁
            next_link = soup.select_one(f'a[href*="page={page + 1}"]')
            if not next_link:
                print(f"[{cat_name}] 已到最後一頁。")
                break

            page += 1
            time.sleep(1)

    return list(products_by_id.values())


def save_to_csv(products, filename="data/waso_products.csv"):
    if not products:
        print("沒有可儲存的商品資料。")
        return
    os.makedirs(os.path.dirname(filename), exist_ok=True)
    with open(filename, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(products)
    print(f"成功儲存 {len(products)} 件商品到 {filename}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="抓取 Waso 商品資料")
    parser.add_argument(
        "--scope",
        default="all",
        choices=["all", "mvp"],
        help="抓取範圍：all（全店）或 mvp（僅抓麵類/零食/飲品分類）",
    )
    parser.add_argument("--max-pages", type=int, default=None, help="最多抓取頁數（預設不限）")
    parser.add_argument("--output", default="data/waso_products.csv", help="輸出 CSV 路徑")
    args = parser.parse_args()

    data = fetch_all_waso(scope=args.scope, max_pages=args.max_pages)
    save_to_csv(data, filename=args.output)
