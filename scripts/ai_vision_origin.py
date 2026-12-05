#!/usr/bin/env python3
"""
Use Gemini Flash Vision to detect the manufacturing origin/edition (HK / JP / EU)
from product packaging photos for unlabelled Nissin Demae Ramen (出前一丁) items,
caching results permanently in data/vision_origin_cache.json.

Usage:
  python3 scripts/ai_vision_origin.py
  python3 scripts/ai_vision_origin.py --max-images 10
"""

import argparse
import base64
import json
import os
import re
import sys
import time

import requests

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT_DIR, "data")
CACHE_PATH = os.path.join(DATA_DIR, "vision_origin_cache.json")

sys.path.insert(0, os.path.join(ROOT_DIR, "scripts"))
import ai_enrich as ae  # noqa: E402
import build_data as bd  # noqa: E402

DEMAE_RE = re.compile(r"出前一丁|demae|棒丁面|棒丁麵", re.I)
VALID_ORIGS = {"hk", "jp", "eu", ""}

VISION_PROMPT = """你是一位熟悉亞洲即食麵包裝的貨品鑑定專家。請只根據這張「日清 出前一丁 (Demae Ramen)」產品包裝照片上**肉眼清晰可見的視覺特徵**，謹慎判斷它的產地版本。

⚠️ 重要警告（切勿誤判）：
歐洲版（匈牙利／德國製，常見 100g）的「出前一丁」包裝正面**同樣印有大型中文「出前一丁」書法大字和清仔公仔**！
因此，**絕不可單憑看到「出前一丁」四個中文字、清仔公仔或紅色 NISSIN 日清標誌就判為 "hk"**！

請嚴格按以下標準分類：
- "hk"（香港版／香港製造）：必須在包裝正面清晰見到以下**至少一項**視覺證據：
  1. 清晰可見「香港製造」或「香港制造」印章（常見右上角黃色齒狀／星形／圓形印章）。若清楚見到此印章，即使包裝下方同時印有歐盟 "e" 重量標誌或多國語言小字（香港出口歐洲版常見），仍屬 "hk"；OR
  2. 包裝正面除品牌名「出前一丁」與紅圈「日清」外，**清楚印有繁體中文口味名稱或中文產品說明**（例如：「麻油味」、「即食湯麵」、「附有「麻油」」、「雞蓉味」、「九州豬骨湯味」、「北海道味噌」、「黑蒜油」、「五香牛肉味」、「紅燒牛肉味」、「東京醬油」、「海鮮味」、「香辣麻油味」等）。
  ⚠️ 若整張圖能辨認的中文字只有「出前一丁」（及「日清」），口味文字全為英文／歐洲文，且看不到「香港製造／香港制造」印章，**絕對不可輸出 "hk"**！
- "jp"（日本本土版）：包裝正面以日文平假名／片假名標示口味（例如「ごまラー油」、「九州とんこつ」、「しょうゆ」），並配日文「日清食品」標誌，無英文主口味標題。
- "eu"（歐洲版／歐盟製造）：包裝正面印有「出前一丁」或「DEMAE RAMEN」標題，配**純英文／歐洲語系口味名稱**（如 TONKOTSU、BEEF、CHICKEN、DUCK、SESAME、SPICY、JAPANESE CURRY、MISO、SOY 等），且**沒有「香港製造／香港制造」印章**、**沒有任何中文口味／產品說明字樣**（常見特徵：100g、e 重量標誌、綠黃色 V-Label 素食標誌、或法文／德文／荷蘭文說明）。
- ""（無法確定）：圖片模糊／太小導致看不清印章與口味文字、全白或文字占位圖、只拍到外箱側面而無正面包裝細節、或任何不肯定情況 —— **切勿猜測**，一律留空 ""。

只輸出純 JSON 物件：
{"has_hk_stamp": true | false, "has_zh_flavor": true | false, "orig": "hk" | "jp" | "eu" | "", "reason": "20字內簡短中文依據"}"""


def load_vision_cache():
    if not os.path.exists(CACHE_PATH):
        return {}
    try:
        with open(CACHE_PATH, encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_vision_cache(cache):
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp_path = CACHE_PATH + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp_path, CACHE_PATH)


def download_image_b64(url):
    try:
        r = requests.get(
            url,
            headers={"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"},
            timeout=15,
        )
        if r.status_code != 200:
            return None, f"HTTP {r.status_code}"
        content = r.content
        if not content or len(content) > 8 * 1024 * 1024:
            return None, "empty or >8MB"
        ct = (r.headers.get("content-type") or "").split(";")[0].strip().lower()
        if ct not in ("image/jpeg", "image/jpg", "image/png", "image/webp"):
            low = url.lower().split("?")[0]
            if low.endswith(".png"):
                ct = "image/png"
            elif low.endswith(".webp"):
                ct = "image/webp"
            else:
                ct = "image/jpeg"
        if ct == "image/jpg":
            ct = "image/jpeg"
        return (ct, base64.b64encode(content).decode("ascii")), ""
    except requests.RequestException as exc:
        return None, str(exc)[:80]


def classify_image_origin(api_key, model, mime_type, b64_data, prod_name):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    body = {
        "systemInstruction": {"parts": [{"text": VISION_PROMPT}]},
        "contents": [{
            "role": "user",
            "parts": [
                {"text": f"商品參考名：{prod_name}"},
                {"inlineData": {"mimeType": mime_type, "data": b64_data}},
            ],
        }],
        "generationConfig": {
            "temperature": 0.1,
            "responseMimeType": "application/json",
        },
    }

    for attempt in range(4):
        try:
            resp = requests.post(
                url,
                headers={"x-goog-api-key": api_key},
                json=body,
                timeout=45,
            )
            if resp.status_code == 429:
                wait = min(45, 8 * (attempt + 1))
                print(f"  Gemini 限流 (429)，等待 {wait} 秒重試 ({attempt + 1}/4)...")
                time.sleep(wait)
                continue
            if resp.status_code >= 500:
                time.sleep(4 * (attempt + 1))
                continue
            if resp.status_code != 200:
                raise RuntimeError(f"Gemini HTTP {resp.status_code}: {resp.text[:250]}")

            data = resp.json()
            candidates = data.get("candidates") or []
            if not candidates:
                return "", "no candidate"
            parts = candidates[0].get("content", {}).get("parts") or []
            raw_text = "".join(p.get("text", "") for p in parts).strip()
            if raw_text.startswith("```"):
                raw_text = raw_text.strip("`")
                if raw_text.lower().startswith("json"):
                    raw_text = raw_text[4:].strip()
            parsed = json.loads(raw_text)
            if isinstance(parsed, list) and parsed:
                parsed = parsed[0]
            if not isinstance(parsed, dict):
                return "", "invalid json shape"
            has_hk_stamp = bool(parsed.get("has_hk_stamp"))
            has_zh_flavor = bool(parsed.get("has_zh_flavor"))
            orig = (parsed.get("orig") or "").strip().lower()
            reason = (parsed.get("reason") or "").strip()[:40]
            if orig not in VALID_ORIGS:
                orig = ""
            if orig == "hk" and not (has_hk_stamp or has_zh_flavor):
                orig = ""
                reason = f"{reason[:26]}（缺香港版視覺證據）" if reason else "缺香港製造印章或中文口味"
            elif orig == "eu" and has_hk_stamp:
                orig = "hk"
            return orig, reason
        except (requests.RequestException, json.JSONDecodeError, ValueError) as exc:
            if attempt == 3:
                return "", f"err: {str(exc)[:30]}"
            time.sleep(2)
    return "", "rate limited"


def collect_demae_candidates():
    all_offers = []
    for store_name, filename in bd.STORE_FILES:
        if store_name == "Wah Nam Hong":
            offers = bd.load_wanahong()
        else:
            offers = bd.load_generic_store(store_name, filename)
        bd.enrich_offers(offers)
        all_offers.extend(offers)

    candidates = []
    seen_img_keys = set()
    for o in all_offers:
        if o.get("origin"):
            continue
        txt = f"{o.get('name', '')} {o.get('name_zh', '')} {o.get('name_en', '')}"
        if not DEMAE_RE.search(txt):
            continue
        img = (o.get("image") or "").strip()
        if not img.startswith("http"):
            continue
        img_key = bd.make_img_key(img)
        if img_key in seen_img_keys:
            continue
        seen_img_keys.add(img_key)
        candidates.append((img_key, o))
    return candidates


def main():
    parser = argparse.ArgumentParser(description="使用 Gemini Vision 辨識出前一丁包裝圖片產地")
    parser.add_argument("--max-images", type=int, default=None, help="最多辨識圖片張數（測試用）")
    parser.add_argument("--model", default="gemini-3.5-flash-lite", help="Gemini 模型名稱")
    parser.add_argument("--delay", type=float, default=0.5, help="每張圖之間延遲秒數")
    parser.add_argument("--refresh", action="store_true", help="忽略既有緩存，重新辨識全部候選圖片")
    args = parser.parse_args()

    api_key = ae.load_api_key()
    if not api_key:
        print("[Vision] 未偵測到 GEMINI_API_KEY（環境變數或 .env），略過圖片產地辨識。")
        return

    cache = {} if args.refresh else load_vision_cache()
    candidates = collect_demae_candidates()
    pending = [(k, o) for k, o in candidates if k not in cache]

    print(
        f"[Vision] 出前一丁不重複無產地圖片共 {len(candidates)} 張 | 已有緩存 {len(cache)} 張 | 待辨識 {len(pending)} 張"
    )
    if not pending:
        print("[Vision] 全部出前一丁圖片已有緩存，無需呼叫 API！")
        return

    if args.max_images is not None:
        pending = pending[: args.max_images]

    done = 0
    for idx, (img_key, o) in enumerate(pending, 1):
        img_url = o["image"]
        dl, dl_err = download_image_b64(img_url)
        if not dl:
            print(f"  [{idx}/{len(pending)}] 圖片下載失敗 ({o['store']}): {dl_err}")
            continue
        mime_type, b64_data = dl

        try:
            orig, reason = classify_image_origin(api_key, args.model, mime_type, b64_data, o["name"])
        except Exception as exc:
            print(f"[Vision 警告] API 中止：{exc}")
            save_vision_cache(cache)
            break

        cache[img_key] = {"orig": orig, "reason": reason}
        done += 1
        tag = orig.upper() if orig else "--"
        print(f"  [{idx}/{len(pending)}] [{tag:2s}] {o['store']} | {o['name'][:34]} -> {reason}")

        if done % 5 == 0:
            save_vision_cache(cache)
        if idx < len(pending):
            time.sleep(args.delay)

    save_vision_cache(cache)
    print(f"[Vision] 完成！本次處理 {done} 張，累計緩存 {len(cache)} 張已寫入 {CACHE_PATH}。")


if __name__ == "__main__":
    main()
