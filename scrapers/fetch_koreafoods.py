import argparse
import csv
import os
import time

import requests

BASE_API = "https://www.koreafoods.co.uk/wp-json/wc/store/v1/products"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json",
}


def fetch_all_koreafoods(scope="mvp", max_pages=None):
    session = requests.Session()
    session.headers.update(HEADERS)
    all_products = []
    seen_ids = set()
    page = 1

    while True:
        if max_pages is not None and page > max_pages:
            print(f"已達測試上限 max_pages={max_pages}，停止抓取。")
            break

        print(f"正在抓取 Korea Foods 第 {page} 頁 (scope={scope})...")
        params = {"per_page": 100, "page": page}
        if scope == "mvp":
            params["stock_status"] = "instock"

        resp = None
        for attempt in range(3):
            try:
                r = session.get(BASE_API, params=params, timeout=20)
                if r.status_code == 429:
                    wait = 4 * (attempt + 1)
                    print(f"  觸發限流 (429)，等待 {wait} 秒重試...")
                    time.sleep(wait)
                    continue
                if r.status_code >= 500:
                    time.sleep(3 * (attempt + 1))
                    continue
                resp = r
                break
            except requests.RequestException as exc:
                print(f"  第 {page} 頁連線異常 ({attempt + 1}/3): {exc}")
                time.sleep(2)

        if resp is None or resp.status_code != 200:
            code = resp.status_code if resp is not None else "ERR"
            print(f"停止抓取，HTTP 狀態碼: {code}")
            break

        items = resp.json()
        if not items:
            print("已抓完全部 Korea Foods 商品！")
            break

        for item in items:
            pid = str(item.get("id") or "")
            if not pid or pid in seen_ids:
                continue
            seen_ids.add(pid)

            prices = item.get("prices") or {}
            minor_unit = prices.get("currency_minor_unit", 2)
            divisor = 10 ** minor_unit

            raw_price = prices.get("price")
            raw_regular = prices.get("regular_price")
            current_price = round(int(raw_price) / divisor, 2) if raw_price else None
            regular_price = round(int(raw_regular) / divisor, 2) if raw_regular else None
            if current_price is None or current_price <= 0:
                continue
            if regular_price is None or regular_price < current_price:
                regular_price = current_price

            images = item.get("images") or []
            image_url = images[0].get("src", "") if images else ""
            categories = ", ".join(
                [c.get("name", "") for c in (item.get("categories") or []) if c.get("name")]
            )

            all_products.append({
                "store": "Korea Foods",
                "id": pid,
                "sku": (item.get("sku") or "").strip(),
                "name": (item.get("name") or "").strip(),
                "current_price": current_price,
                "regular_price": regular_price,
                "on_sale": bool(item.get("on_sale", False)),
                "in_stock": bool(item.get("is_in_stock", False)),
                "categories": categories,
                "url": (item.get("permalink") or "").strip(),
                "image_url": image_url,
            })

        if len(items) < 100:
            print("已達最後一頁，完成 Korea Foods 抓取！")
            break

        page += 1
        time.sleep(0.8)

    return all_products


def save_to_csv(products, filename="data/koreafoods_products.csv"):
    if not products:
        print("沒有可儲存的 Korea Foods 商品資料。")
        return
    os.makedirs(os.path.dirname(filename), exist_ok=True)
    keys = products[0].keys()
    with open(filename, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=keys)
        writer.writeheader()
        writer.writerows(products)
    print(f"成功儲存 {len(products)} 件 Korea Foods 商品到 {filename}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="抓取 Korea Foods (koreafoods.co.uk) 商品資料")
    parser.add_argument(
        "--scope",
        default="mvp",
        choices=["all", "mvp"],
        help="抓取範圍：mvp（僅抓有貨商品，約 24 頁）或 all（全店含缺貨）",
    )
    parser.add_argument("--max-pages", type=int, default=None, help="最多抓取頁數（預設不限）")
    parser.add_argument("--output", default="data/koreafoods_products.csv", help="輸出 CSV 路徑")
    args = parser.parse_args()

    data = fetch_all_koreafoods(scope=args.scope, max_pages=args.max_pages)
    save_to_csv(data, filename=args.output)
