import argparse
import csv
import json
import os
import re
import time
from collections import deque

import requests

BASE_URL = "https://hk.orientalmart.co.uk"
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

# 起始分類 handles（爬蟲亦會從商品的 collections 欄位自動發現其他分類）
SEED_CATEGORIES = [
    "instant-noodles",
    "snacks",
    "drinks",
    "sauces",
    "frozen",
    "fresh",
    "noodles",
    "alcohol",
    "special-offer",
]

MVP_SEED_CATEGORIES = [
    "instant-noodles",
    "noodles",
    "packet-noodles",
    "bowl-cup-noodles",
    "noodle-multipacks",
    "korean-instant-noodles",
    "chinese-instant-noodles",
    "thai-instant-noodles",
    "buldak-flavoured-noodles",
    "snacks",
    "crisps-and-chips",
    "biscuits-wafers-and-crackers",
    "seaweed-snacks",
    "drinks",
    "soft-drinks",
    "teas",
    "bubble-tea-drinks",
    "health-beverages",
    "milk-teas",
    "sauces",
    "hot-pot",
    "dried-chinese-soup-ingredients",
    "cooking-oils",
    "clearance",
    "offers",
    "price-drop",
    "special-offer",
]

MVP_HANDLE_RE = re.compile(
    r"noodle|ramen|buldak|snack|chip|crisp|biscuit|seaweed|drink|tea|beverage|soda|juice|offer|"
    r"sauce|soy|oil|vinegar|hot-pot|soup|dried|mushroom|clearance|price-drop",
    re.I,
)


def extract_rsc_payload(html):
    """合併 Next.js App Router 的 RSC payload 字串。"""
    chunks = []
    for match in re.finditer(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)', html, re.S):
        try:
            chunks.append(json.loads('"' + match.group(1) + '"'))
        except Exception:
            continue
    return "".join(chunks)


def parse_products_from_rsc(rsc_text):
    """從 RSC payload 解析出 Shopify Product JSON 物件列表。"""
    decoder = json.JSONDecoder()
    products = []
    pos = 0
    marker = '{"id":"gid://shopify/Product/'

    while True:
        idx = rsc_text.find(marker, pos)
        if idx == -1:
            break
        try:
            obj, end = decoder.raw_decode(rsc_text, idx)
            products.append(obj)
            pos = end
        except Exception:
            pos = idx + len(marker)

    return products


def normalize_product(obj):
    gid = obj.get("id", "")
    prod_id = gid.rsplit("/", 1)[-1] if "/" in gid else gid

    variants = obj.get("variants") or []
    first_variant = variants[0] if isinstance(variants, list) and variants else {}
    sku = first_variant.get("sku", "") if isinstance(first_variant, dict) else ""

    price_range = obj.get("priceRange") or {}
    min_price_str = (price_range.get("minVariantPrice") or {}).get("amount")
    current_price = round(float(min_price_str), 2) if min_price_str is not None else None

    compare_range = obj.get("compareAtPriceRange") or {}
    compare_str = (compare_range.get("minVariantPrice") or {}).get("amount")
    compare_price = round(float(compare_str), 2) if compare_str is not None else 0.0

    if current_price is not None and compare_price > current_price:
        regular_price = compare_price
        on_sale = True
    else:
        regular_price = current_price
        on_sale = False

    collections = obj.get("collections") or []
    cat_titles = []
    cat_handles = []
    for c in collections:
        if isinstance(c, dict):
            if c.get("title"):
                cat_titles.append(c["title"])
            if c.get("handle"):
                cat_handles.append(c["handle"])

    handle = obj.get("handle", "")
    url = f"{BASE_URL}/{handle}" if handle else ""
    featured_image = obj.get("featuredImage") or {}
    image_url = featured_image.get("url", "") if isinstance(featured_image, dict) else ""

    row = {
        "store": "Oriental Mart",
        "id": prod_id,
        "sku": sku or "",
        "name": obj.get("title", ""),
        "current_price": current_price,
        "regular_price": regular_price,
        "on_sale": on_sale,
        "in_stock": bool(obj.get("availableForSale", False)),
        "categories": ", ".join(dict.fromkeys(cat_titles)),
        "url": url,
        "image_url": image_url,
    }
    return row, cat_handles


def fetch_all_orientalmart(scope="all", max_pages=None):
    seeds = MVP_SEED_CATEGORIES if scope == "mvp" else SEED_CATEGORIES
    effective_max = max_pages
    if scope == "mvp":
        effective_max = 90 if max_pages is None else min(max_pages, 90)

    queue = deque(seeds)
    visited = set()
    products_by_id = {}
    pages_fetched = 0

    while queue:
        if effective_max is not None and pages_fetched >= effective_max:
            print(f"已達抓取上限 max_pages={effective_max}，停止抓取。")
            break

        handle = queue.popleft()
        if handle in visited:
            continue
        visited.add(handle)

        url = f"{BASE_URL}/{handle}"
        pages_fetched += 1
        print(f"正在抓取第 {pages_fetched} 頁: {url} ...")

        try:
            resp = requests.get(url, headers=HEADERS, timeout=20)
        except requests.RequestException as e:
            print(f"請求失敗 ({url}): {e}")
            continue

        if resp.status_code != 200:
            print(f"略過 {url}，HTTP 狀態碼: {resp.status_code}")
            continue

        rsc = extract_rsc_payload(resp.text)
        raw_products = parse_products_from_rsc(rsc)
        new_count = 0

        for obj in raw_products:
            row, discovered_handles = normalize_product(obj)
            pid = row["id"]
            if pid and pid not in products_by_id:
                products_by_id[pid] = row
                new_count += 1
            for h in discovered_handles:
                if h not in visited:
                    if scope == "mvp" and not MVP_HANDLE_RE.search(h):
                        continue
                    queue.append(h)

        print(f"  本頁解析 {len(raw_products)} 件，新增 {new_count} 件（累計 {len(products_by_id)} 件）")
        time.sleep(1)

    return list(products_by_id.values())


def save_to_csv(products, filename="data/orientalmart_products.csv"):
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
    parser = argparse.ArgumentParser(description="抓取 Oriental Mart 商品資料")
    parser.add_argument(
        "--scope",
        default="all",
        choices=["all", "mvp"],
        help="抓取範圍：all（全店）或 mvp（僅抓麵類/零食/飲品/特價分類，最多 60 頁）",
    )
    parser.add_argument("--max-pages", type=int, default=None, help="最多抓取頁數（預設不限）")
    parser.add_argument("--output", default="data/orientalmart_products.csv", help="輸出 CSV 路徑")
    args = parser.parse_args()

    data = fetch_all_orientalmart(scope=args.scope, max_pages=args.max_pages)
    save_to_csv(data, filename=args.output)
