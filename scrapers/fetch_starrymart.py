import argparse
import csv
import os
import re
import time

import requests
from bs4 import BeautifulSoup

BASE_URL = "https://starrymart.co.uk"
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

# Starry Mart 主要頂層分類（涵蓋全店商品）
TOP_CATEGORIES = [
    ("Cooking", "https://starrymart.co.uk/cooking.html"),
    ("Noodles", "https://starrymart.co.uk/noodles.html"),
    ("Confectionery & Snacks", "https://starrymart.co.uk/confectionery-snacks.html"),
    ("Drinks", "https://starrymart.co.uk/drinks.html"),
    ("Fresh & Frozen", "https://starrymart.co.uk/fresh-frozen.html"),
    ("Grain & Flour", "https://starrymart.co.uk/grain-flour.html"),
    ("Ready Meal", "https://starrymart.co.uk/ready-meal.html"),
    ("Bubble Tea Ingredients", "https://starrymart.co.uk/bubble-tea-ingredients.html"),
    ("Alcohol", "https://starrymart.co.uk/alcohol-drinks.html"),
    ("Home", "https://starrymart.co.uk/home.html"),
    ("Kitchen", "https://starrymart.co.uk/kitchen.html"),
    ("Stationery", "https://starrymart.co.uk/stationery.html"),
    ("Beauty & Wellbeing", "https://starrymart.co.uk/beauty-wellbeing.html"),
    ("Anime IP Products", "https://starrymart.co.uk/anime-ip-products.html"),
    ("Gift Set", "https://starrymart.co.uk/gift-idea.html"),
    ("Box Sale", "https://starrymart.co.uk/box-sale.html"),
]

MVP_CATEGORIES = [
    ("Cooking", "https://starrymart.co.uk/cooking.html"),
    ("Noodles", "https://starrymart.co.uk/noodles.html"),
    ("Confectionery & Snacks", "https://starrymart.co.uk/confectionery-snacks.html"),
    ("Drinks", "https://starrymart.co.uk/drinks.html"),
    ("Box Sale", "https://starrymart.co.uk/box-sale.html"),
]


def parse_amount(el):
    if not el:
        return None
    amt = el.get("data-price-amount")
    if amt is not None:
        try:
            return round(float(amt), 2)
        except ValueError:
            pass
    m = re.search(r"£\s*([\d,]+(?:\.\d{1,2})?)", el.get_text("", strip=True))
    return round(float(m.group(1).replace(",", "")), 2) if m else None


def parse_product_item(item, category_name):
    price_box = item.select_one(".price-box[data-product-id]")
    prod_id = price_box.get("data-product-id", "") if price_box else ""
    if not prod_id:
        inp = item.select_one('input[name="product"]')
        prod_id = inp.get("value", "") if inp else ""

    form = item.select_one("form[data-product-sku]")
    sku = form.get("data-product-sku", "") if form else ""

    name_link = item.select_one("a.product-item-link")
    name = name_link.get_text(" ", strip=True) if name_link else ""
    url = name_link.get("href", "") if name_link else ""

    img = item.select_one("img.product-image-photo")
    image_url = ""
    if img:
        image_url = img.get("src") or img.get("data-src") or ""

    final_el = item.select_one('[data-price-type="finalPrice"]')
    old_el = item.select_one('[data-price-type="oldPrice"]')
    current_price = parse_amount(final_el)
    old_price = parse_amount(old_el)

    if current_price is not None and old_price is not None and old_price > current_price:
        regular_price = old_price
        on_sale = True
    else:
        regular_price = current_price
        on_sale = False

    # 庫存狀態：有 Add to Cart 按鈕且沒有 Out of stock 標記
    has_cart_btn = item.select_one("button.tocart") is not None
    stock_unavail = item.select_one(".stock.unavailable") is not None
    in_stock = has_cart_btn and not stock_unavail

    return {
        "store": "Starry Mart",
        "id": prod_id,
        "sku": sku,
        "name": name,
        "current_price": current_price,
        "regular_price": regular_price,
        "on_sale": on_sale,
        "in_stock": in_stock,
        "categories": category_name,
        "url": url,
        "image_url": image_url,
    }


def fetch_all_starrymart(scope="all", max_pages=None):
    products_by_id = {}
    pages_fetched = 0
    target_cats = MVP_CATEGORIES if scope == "mvp" else TOP_CATEGORIES

    for cat_name, cat_url in target_cats:
        page = 1
        while True:
            if max_pages is not None and pages_fetched >= max_pages:
                print(f"已達測試上限 max_pages={max_pages}，停止抓取。")
                return list(products_by_id.values())

            pages_fetched += 1
            print(f"正在抓取 [{cat_name}] 第 {page} 頁 (總第 {pages_fetched} 頁)...")

            try:
                resp = requests.get(cat_url, params={"p": page}, headers=HEADERS, timeout=20)
            except requests.RequestException as e:
                print(f"請求失敗 ({cat_url}?p={page}): {e}")
                break

            if resp.status_code != 200:
                print(f"停止抓取 [{cat_name}]，HTTP 狀態碼: {resp.status_code}")
                break

            soup = BeautifulSoup(resp.text, "html.parser")
            items = soup.select("li.product-item")
            if not items:
                print(f"[{cat_name}] 第 {page} 頁無商品，切換下一個分類。")
                break

            new_count = 0
            for item in items:
                row = parse_product_item(item, cat_name)
                pid = row["id"] or row["url"]
                if pid:
                    if pid not in products_by_id:
                        products_by_id[pid] = row
                        new_count += 1
                    else:
                        existing_cats = products_by_id[pid]["categories"].split(", ")
                        if cat_name not in existing_cats:
                            existing_cats.append(cat_name)
                            products_by_id[pid]["categories"] = ", ".join(existing_cats)

            print(f"  本頁解析 {len(items)} 件，新增 {new_count} 件（累計 {len(products_by_id)} 件）")

            next_link = soup.select_one("a.action.next")
            if not next_link:
                print(f"[{cat_name}] 已到最後一頁。")
                break

            page += 1
            time.sleep(1)

    return list(products_by_id.values())


def save_to_csv(products, filename="data/starrymart_products.csv"):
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
    parser = argparse.ArgumentParser(description="抓取 Starry Mart 商品資料")
    parser.add_argument(
        "--scope",
        default="all",
        choices=["all", "mvp"],
        help="抓取範圍：all（全店）或 mvp（僅抓麵類/零食/飲品/箱裝特價）",
    )
    parser.add_argument("--max-pages", type=int, default=None, help="最多抓取頁數（預設不限）")
    parser.add_argument("--output", default="data/starrymart_products.csv", help="輸出 CSV 路徑")
    args = parser.parse_args()

    data = fetch_all_starrymart(scope=args.scope, max_pages=args.max_pages)
    save_to_csv(data, filename=args.output)
