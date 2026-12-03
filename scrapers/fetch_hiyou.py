import argparse
import csv
import os
import time

import requests

BASE_URL = "https://hiyou.co"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json",
}

# Targeted collections ordered so all 7 curated MVP categories are covered before rate limits hit
MVP_COLLECTIONS = [
    "instant-noodles-ramen",
    "asian-sauces",
    "asian-drinks",
    "asian-crisp",
    "asian-hot-pot-soup-base",
    "asian-dried-food",
    "asian-herbal-tonic-soup",
    "asian-dry-seasoning",
    "asian-seaweed-snacks",
    "asian-noodles",
    "asian-hot-pot-soups",
    "asian-seasoning-oil",
]

ALL_EXTRA_COLLECTIONS = [
    "chinese-korean-japanese-snacks",
    "asian-rice-noodles",
    "asian-dried-fruit-vegetables",
]


def _to_float(val):
    if val in (None, ""):
        return None
    try:
        v = float(val)
        return round(v, 2) if v > 0 else None
    except (TypeError, ValueError):
        return None


def fetch_collection(session, handle, scope, max_pages_per_col, seen_ids, out_list):
    url = f"{BASE_URL}/collections/{handle}/products.json"
    page = 1
    default_cap = 1 if scope == "mvp" else 2
    cap = min(max_pages_per_col, 2) if max_pages_per_col else default_cap
    added = 0
    rate_limited = False

    while page <= cap:
        resp = None
        for attempt in range(2):
            try:
                r = session.get(url, params={"limit": 250, "page": page}, timeout=20)
                if r.status_code == 429:
                    wait = int(r.headers.get("Retry-After", 10))
                    print(f"  [{handle}] 第 {page} 頁觸發限流 (429)，等待 {wait} 秒...")
                    time.sleep(min(wait, 20))
                    continue
                resp = r
                break
            except requests.RequestException as exc:
                print(f"  [{handle}] 第 {page} 頁連線異常: {exc}")
                time.sleep(3)

        if resp is None or resp.status_code != 200:
            code = resp.status_code if resp is not None else 429
            print(f"  [{handle}] 第 {page} 頁停止 (HTTP {code})")
            if code == 429:
                rate_limited = True
            break

        items = resp.json().get("products") or []
        if not items:
            break

        for item in items:
            prod_id = str(item.get("id", ""))
            title = (item.get("title") or "").strip()
            prod_handle = (item.get("handle") or "").strip()
            if not title or not prod_handle:
                continue

            images = item.get("images") or []
            image_url = images[0].get("src", "") if images else ""

            cat_parts = [handle.replace("-", " ")]
            ptype = (item.get("product_type") or "").strip()
            if ptype and ptype.lower() not in {c.lower() for c in cat_parts}:
                cat_parts.append(ptype)
            tags = item.get("tags") or []
            if isinstance(tags, str):
                tags = [t.strip() for t in tags.split(",") if t.strip()]
            for t in tags:
                ts = str(t).strip()
                if ts and ts.lower() not in {c.lower() for c in cat_parts}:
                    cat_parts.append(ts)
            categories = ", ".join(cat_parts[:12])

            variants = item.get("variants") or []
            if not variants:
                continue

            multi_variant = len(variants) > 1
            for v in variants:
                vid = str(v.get("id") or prod_id)
                if vid in seen_ids:
                    continue
                seen_ids.add(vid)

                in_stock = bool(v.get("available", False))
                if scope == "mvp" and not in_stock:
                    continue

                cur = _to_float(v.get("price"))
                if cur is None:
                    continue
                cmp_p = _to_float(v.get("compare_at_price"))
                reg = cmp_p if (cmp_p is not None and cmp_p > cur) else cur
                on_sale = reg > cur

                vtitle = (v.get("title") or "").strip()
                full_name = title
                if multi_variant and vtitle and vtitle.lower() != "default title":
                    if vtitle.lower() not in title.lower():
                        full_name = f"{title} ({vtitle})"

                prod_url = f"{BASE_URL}/products/{prod_handle}"
                if multi_variant and vid:
                    prod_url = f"{prod_url}?variant={vid}"

                out_list.append({
                    "store": "HiYou",
                    "id": vid,
                    "sku": (v.get("sku") or "").strip(),
                    "name": full_name,
                    "current_price": cur,
                    "regular_price": reg,
                    "on_sale": on_sale,
                    "in_stock": in_stock,
                    "categories": categories,
                    "url": prod_url,
                    "image_url": image_url,
                })
                added += 1

        if len(items) < 250:
            break
        page += 1
        time.sleep(3.5)

    print(f"  分類 [{handle}] 完成，新增 {added} 件 (累計 {len(out_list)})")
    time.sleep(3.5)
    return rate_limited


def fetch_all_hiyou(scope="mvp", max_pages=None):
    session = requests.Session()
    session.headers.update(HEADERS)
    all_products = []
    seen_ids = set()

    cols = list(MVP_COLLECTIONS)
    if scope == "all":
        cols.extend(ALL_EXTRA_COLLECTIONS)

    print(f"開始抓取 HiYou ({len(cols)} 個精選分類, scope={scope})...")
    for handle in cols:
        hit_429 = fetch_collection(session, handle, scope, max_pages, seen_ids, all_products)
        if hit_429:
            print("偵測到 Shopify 限流，保留已抓取資料並提前結束。")
            break

    return all_products


def save_to_csv(products, filename="data/hiyou_products.csv"):
    if not products:
        print("沒有新抓取的 HiYou 商品資料，保留現有檔案。")
        return
    os.makedirs(os.path.dirname(filename), exist_ok=True)
    # 若本次因限流只抓到部分資料，合併現有 CSV 以免覆蓋舊資料
    merged = {}
    if os.path.exists(filename):
        try:
            with open(filename, encoding="utf-8-sig") as f:
                for row in csv.DictReader(f):
                    if row.get("id"):
                        merged[str(row["id"])] = row
        except Exception:
            pass
    for p in products:
        merged[str(p["id"])] = p
    rows = list(merged.values())
    keys = products[0].keys()
    with open(filename, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=keys)
        writer.writeheader()
        writer.writerows(rows)
    print(f"成功儲存 {len(rows)} 件 HiYou 商品到 {filename}（本次新增/更新 {len(products)} 件）")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="抓取 HiYou (hiyou.co) 商品資料")
    parser.add_argument(
        "--scope",
        default="mvp",
        choices=["all", "mvp"],
        help="抓取範圍：mvp（7 大精選分類有貨商品）或 all（擴展分類全品項）",
    )
    parser.add_argument("--max-pages", type=int, default=None, help="每個分類最多抓取頁數（上限 4）")
    parser.add_argument("--output", default="data/hiyou_products.csv", help="輸出 CSV 路徑")
    args = parser.parse_args()

    data = fetch_all_hiyou(scope=args.scope, max_pages=args.max_pages)
    save_to_csv(data, filename=args.output)
