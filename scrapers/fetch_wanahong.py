import argparse
import csv
import os
import time

import requests

BASE_API = "https://www.wanahong.co.uk/wp-json/wc/store/v1/products"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
}


def fetch_all_wanahong(scope="all", max_pages=None):
    all_products = []
    page = 1

    while True:
        if max_pages is not None and page > max_pages:
            print(f"已達測試上限 max_pages={max_pages}，停止抓取。")
            break

        print(f"正在抓取第 {page} 頁 (scope={scope})...")
        params = {"per_page": 100, "page": page}
        if scope == "mvp":
            params["stock_status"] = "instock"

        resp = requests.get(
            BASE_API,
            params=params,
            headers=HEADERS,
            timeout=20,
        )

        if resp.status_code != 200:
            print(f"停止抓取，HTTP 狀態碼: {resp.status_code}")
            break

        items = resp.json()
        if not items:
            print("已抓完全部商品！")
            break

        for item in items:
            prices = item.get("prices", {})
            minor_unit = prices.get("currency_minor_unit", 2)
            divisor = 10 ** minor_unit

            # 轉換便士為英鎊小數
            raw_price = prices.get("price")
            raw_regular = prices.get("regular_price")
            current_price = round(int(raw_price) / divisor, 2) if raw_price else None
            regular_price = round(int(raw_regular) / divisor, 2) if raw_regular else None

            # 圖片與分類
            images = item.get("images", [])
            image_url = images[0].get("src", "") if images else ""
            categories = ", ".join([c.get("name", "") for c in item.get("categories", [])])

            all_products.append({
                "store": "Wah Nam Hong",
                "id": item.get("id"),
                "sku": item.get("sku", ""),
                "name": item.get("name", ""),
                "current_price": current_price,
                "regular_price": regular_price,
                "on_sale": item.get("on_sale", False),
                "in_stock": item.get("is_in_stock", False),
                "categories": categories,
                "url": item.get("permalink", ""),
                "image_url": image_url,
            })

        page += 1
        time.sleep(1)  # 禮貌延遲 1 秒

    return all_products


def save_to_csv(products, filename="data/wanahong_products.csv"):
    if not products:
        print("沒有可儲存的商品資料。")
        return
    os.makedirs(os.path.dirname(filename), exist_ok=True)
    keys = products[0].keys()
    with open(filename, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=keys)
        writer.writeheader()
        writer.writerows(products)
    print(f"成功儲存 {len(products)} 件商品到 {filename}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="抓取華南行商品資料")
    parser.add_argument(
        "--scope",
        default="all",
        choices=["all", "mvp"],
        help="抓取範圍：all（全店）或 mvp（僅抓有貨商品，約 34 頁極速完成）",
    )
    parser.add_argument("--max-pages", type=int, default=None, help="最多抓取頁數（預設不限）")
    parser.add_argument("--output", default="data/wanahong_products.csv", help="輸出 CSV 路徑")
    args = parser.parse_args()

    data = fetch_all_wanahong(scope=args.scope, max_pages=args.max_pages)
    save_to_csv(data, filename=args.output)
