import argparse
import csv
import os
import time

import requests

BASE_URL = "https://fabulous-store.com"
CLEARANCE_COL_HANDLE = "%E5%8D%B3%E6%9C%9F%E8%89%AF%E5%93%81"  # 即期良品 (即期特惠)
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json",
}


def _to_float(val):
    if val in (None, ""):
        return None
    try:
        v = float(val)
        return round(v, 2) if v > 0 else None
    except (TypeError, ValueError):
        return None


def _get_json(session, url, params):
    for attempt in range(4):
        try:
            r = session.get(url, params=params, timeout=20)
            if r.status_code == 429:
                wait = min(30, 5 * (attempt + 1))
                print(f"  觸發限流 (429)，等待 {wait} 秒重試...")
                time.sleep(wait)
                continue
            if r.status_code >= 500:
                time.sleep(3 * (attempt + 1))
                continue
            if r.status_code != 200:
                print(f"  HTTP 狀態碼 {r.status_code}: {url}")
                return None
            return r.json()
        except requests.RequestException as exc:
            print(f"  連線異常 ({attempt + 1}/4): {exc}")
            time.sleep(2)
    return None


def fetch_clearance_ids(session):
    """Fetch product IDs in Fabulous Store's genuine clearance collection (即期特惠)."""
    url = f"{BASE_URL}/collections/{CLEARANCE_COL_HANDLE}/products.json"
    clearance_ids = set()
    page = 1

    while page <= 10:
        data = _get_json(session, url, {"limit": 250, "page": page})
        if not data:
            break
        items = data.get("products") or []
        if not items:
            break
        for item in items:
            pid = str(item.get("id") or "")
            if pid:
                clearance_ids.add(pid)
        if len(items) < 250:
            break
        page += 1
        time.sleep(0.6)

    print(f"Fabulous Store 即期特惠清單共有 {len(clearance_ids)} 件商品。")
    return clearance_ids


def fetch_all_fabulous(scope="mvp", max_pages=None):
    session = requests.Session()
    session.headers.update(HEADERS)

    clearance_ids = fetch_clearance_ids(session)

    url = f"{BASE_URL}/products.json"
    all_products = []
    seen_vids = set()
    page = 1

    while True:
        if max_pages is not None and page > max_pages:
            print(f"已達測試上限 max_pages={max_pages}，停止抓取。")
            break

        print(f"正在抓取 Fabulous Store 第 {page} 頁 (scope={scope})...")
        data = _get_json(session, url, {"limit": 250, "page": page})
        if not data:
            break

        items = data.get("products") or []
        if not items:
            print("已抓完全部 Fabulous Store 商品！")
            break

        for item in items:
            prod_id = str(item.get("id") or "")
            title = (item.get("title") or "").strip()
            handle = (item.get("handle") or "").strip()
            if not title or not handle:
                continue

            images = item.get("images") or []
            image_url = images[0].get("src", "") if images else ""

            cat_parts = []
            ptype = (item.get("product_type") or "").strip()
            if ptype:
                cat_parts.append(ptype)
            tags = item.get("tags") or []
            if isinstance(tags, str):
                tags = [t.strip() for t in tags.split(",") if t.strip()]
            for t in tags:
                ts = str(t).strip()
                if ts and ts.lower() not in {c.lower() for c in cat_parts}:
                    cat_parts.append(ts)
            if prod_id in clearance_ids:
                for label in ("Clearance", "即期特惠"):
                    if label.lower() not in {c.lower() for c in cat_parts}:
                        cat_parts.append(label)
            categories = ", ".join(cat_parts[:14])

            variants = item.get("variants") or []
            if not variants:
                continue

            multi_variant = len(variants) > 1
            for v in variants:
                vid = str(v.get("id") or prod_id)
                if vid in seen_vids:
                    continue
                seen_vids.add(vid)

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

                prod_url = f"{BASE_URL}/products/{handle}"
                if multi_variant and vid:
                    prod_url = f"{prod_url}?variant={vid}"

                all_products.append({
                    "store": "Fabulous Store",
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

        if len(items) < 250:
            print("已達最後一頁，完成 Fabulous Store 抓取！")
            break

        page += 1
        time.sleep(2.0)

    return all_products


def save_to_csv(products, filename="data/fabulous_products.csv"):
    if not products:
        print("沒有新抓取的 Fabulous Store 商品資料，保留現有檔案。")
        return
    os.makedirs(os.path.dirname(filename), exist_ok=True)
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
    print(f"成功儲存 {len(rows)} 件 Fabulous Store 商品到 {filename}（本次抓取 {len(products)} 件）")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="抓取 Fabulous Store (fabulous-store.com) 商品資料")
    parser.add_argument(
        "--scope",
        default="mvp",
        choices=["all", "mvp"],
        help="抓取範圍：mvp（有貨商品）或 all（全店含缺貨）",
    )
    parser.add_argument("--max-pages", type=int, default=None, help="最多抓取頁數（預設不限）")
    parser.add_argument("--output", default="data/fabulous_products.csv", help="輸出 CSV 路徑")
    args = parser.parse_args()

    data = fetch_all_fabulous(scope=args.scope, max_pages=args.max_pages)
    save_to_csv(data, filename=args.output)
