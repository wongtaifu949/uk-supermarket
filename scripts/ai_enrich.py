#!/usr/bin/env python3
"""
Use Gemini Flash (REST API, zero extra dependencies) to normalize product titles
into clean Hong Kong Traditional Chinese and refine MVP categories, caching all
results permanently in data/ai_cache.json so daily runs only process new SKUs.

Usage:
  python3 scripts/ai_enrich.py --scope mvp
  python3 scripts/ai_enrich.py --scope mvp --max-batches 5   # quick test
  python3 scripts/ai_enrich.py --scope mvp --batch-size 40 --model gemini-2.5-flash
"""

import argparse
import hashlib
import json
import os
import sys
import time

import requests

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT_DIR, "data")
AI_CACHE_PATH = os.path.join(DATA_DIR, "ai_cache.json")
ENV_PATH = os.path.join(ROOT_DIR, ".env")

sys.path.insert(0, os.path.join(ROOT_DIR, "scripts"))
import build_data as bd  # noqa: E402

VALID_CATS = {
    "packet_noodles",
    "cup_noodles",
    "chips_snacks",
    "drinks",
    "hotpot",
    "soup_dried",
    "sauces",
    "other",
}

SYSTEM_PROMPT = """你是英國香港人超市格價網的資料整理專家。你會收到一批英國亞洲超市的原始商品名稱（英文或中英夾雜）與原始分類。
請為每件商品輸出 JSON 陣列，每個元素包含：
- "i": 原始編號（整數，必須與輸入一致）
- "zh": 乾淨、自然、簡潔的**香港繁體中文**商品名稱（格式：品牌 + 產品核心名 + 口味 + 規格/包裝數，例如「日清 出前一丁 麻油味即食麵 100g」、「安記 乾無花果 150g」、「卡樂B 原味蝦條 90g」、「李錦記 舊庄特級蠔油 510g」）。
  * 必須移除 Best Before / BBE / *已過最佳食用日期* / 促銷標語 / 重複英文括號。
  * 若原名稱註明了明確產地或版本（例如：香港製、港版、日本製、日版、歐盟版、台灣製、韓國製、印尼原裝），必須保留該產地標示（如「日清 出前一丁 (香港製) 雞蓉味即食麵 5包裝」）；**若原名稱並無提及產地／版本，絕不可自行猜測或加入「(香港製)」、「(日本製)」等字眼**。
  * 保留重要口味與重量（g/kg/ml/L）或連包數量（例如 5包裝、24支箱裝）。
  * 保持港式慣用譯名（如：即食麵、杯麵、薯片、蝦條、蠔油、豉油、生抽、老抽、腐竹、紅棗、桂圓、無花果、雪耳、冬菇）。
- "cat": 從以下 8 個分類代碼中揀最準確的 1 個：
  * "packet_noodles": 袋裝即食麵/公仔麵/拉麵/撈麵/拌麵/螺螄粉/酸辣粉（非杯裝碗裝）
  * "cup_noodles": 杯麵/碗麵/桶麵
  * "chips_snacks": 薯片/蝦條/脆片/紫菜零食/米餅/仙貝/百力滋/熊仔餅/辣條等香脆零食
  * "drinks": 即飲樽裝/罐裝/盒裝飲品（茶飲、維他、汽水、果汁、豆奶、奶茶；不含茶包/茶葉/沖劑/酒類）
  * "hotpot": 打邊爐湯底/火鍋底料/麻辣燙底料/酸菜魚湯底/壽喜燒湯底（不含一般毛豆粉或純豉油）
  * "soup_dried": 煲湯乾料/海味乾貨（紅棗、桂圓、無花果、百合、蓮子、枸杞、淮山、南北杏、冬菇、花菇、雪耳、木耳、瑤柱、腐竹、海帶、昆布、陳皮、羅漢果等）
  * "sauces": 調味料/豉油/生抽/老抽/蠔油/辣椒油/老乾媽/沙茶醬/豆瓣醬/麻油/醋/味醂/味噌/咖哩磚/雞粉/味精/五香粉/沙律醬
  * "other": 不屬於以上 7 類的商品（如酒類、茶包、生鮮急凍、廚具日用品、糖果朱古力等）

只輸出純 JSON 陣列，不要輸出 markdown 標記或額外解釋。"""


def load_api_key():
    key = (os.environ.get("GEMINI_API_KEY") or "").strip()
    if key:
        return key
    if os.path.exists(ENV_PATH):
        try:
            with open(ENV_PATH, encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    k, v = line.split("=", 1)
                    if k.strip() == "GEMINI_API_KEY":
                        return v.strip().strip('"').strip("'")
        except OSError:
            pass
    return ""


def make_ai_key(store, raw_name):
    raw = f"{(store or '').strip()}::{(raw_name or '').strip().lower()}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]


def load_cache():
    if not os.path.exists(AI_CACHE_PATH):
        return {}
    try:
        with open(AI_CACHE_PATH, encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_cache(cache):
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp_path = AI_CACHE_PATH + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp_path, AI_CACHE_PATH)


def call_gemini_batch(api_key, model, batch_payload):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    user_text = json.dumps(batch_payload, ensure_ascii=False)
    body = {
        "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": [{"role": "user", "parts": [{"text": user_text}]}],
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
                timeout=60,
            )
            if resp.status_code == 429:
                wait = min(60, 8 * (attempt + 1))
                print(f"  Gemini 限流 (429)，等待 {wait} 秒重試 ({attempt + 1}/4)...")
                time.sleep(wait)
                continue
            if resp.status_code >= 500:
                wait = 5 * (attempt + 1)
                print(f"  Gemini 伺服器暫時忙碌 ({resp.status_code})，等待 {wait} 秒重試...")
                time.sleep(wait)
                continue
            if resp.status_code != 200:
                err_txt = resp.text[:300]
                raise RuntimeError(f"Gemini API HTTP {resp.status_code}: {err_txt}")

            data = resp.json()
            candidates = data.get("candidates") or []
            if not candidates:
                raise RuntimeError("Gemini 回傳空白 candidates")
            parts = candidates[0].get("content", {}).get("parts") or []
            raw_text = "".join(p.get("text", "") for p in parts).strip()
            if raw_text.startswith("```"):
                raw_text = raw_text.strip("`")
                if raw_text.lower().startswith("json"):
                    raw_text = raw_text[4:].strip()
            parsed = json.loads(raw_text)
            if not isinstance(parsed, list):
                raise RuntimeError("Gemini 回傳格式非 JSON 陣列")
            return parsed
        except (requests.RequestException, json.JSONDecodeError, ValueError) as exc:
            if attempt == 3:
                raise
            print(f"  批次請求異常 ({attempt + 1}/4): {exc}，3 秒後重試...")
            time.sleep(3)

    raise RuntimeError("多次觸發 Gemini 限流 (429)，停止本次整理並保留已完成進度。")


def collect_target_offers(scope="mvp"):
    all_offers = []
    for store_name, filename in bd.STORE_FILES:
        if store_name == "Wah Nam Hong":
            store_offers = bd.load_wanahong()
        else:
            store_offers = bd.load_generic_store(store_name, filename)
        store_offers = bd.enrich_offers(store_offers)
        if scope == "mvp":
            filtered = []
            for o in store_offers:
                cat = bd.classify_mvp_category(o)
                if cat:
                    o["_rule_cat"] = cat
                    filtered.append(o)
                elif o.get("clearance") and o.get("in_stock"):
                    o["_rule_cat"] = "clearance_other"
                    filtered.append(o)
            store_offers = filtered
        all_offers.extend(store_offers)
    return all_offers


def main():
    parser = argparse.ArgumentParser(description="使用 Gemini Flash 整理英國亞超商品名稱與分類（含永久緩存）")
    parser.add_argument("--scope", default="mvp", choices=["mvp", "all"])
    parser.add_argument("--batch-size", type=int, default=40, help="每批處理商品數量（預設 40）")
    parser.add_argument("--max-batches", type=int, default=None, help="最多處理批數（測試用）")
    parser.add_argument("--model", default="gemini-3.5-flash-lite", help="Gemini 模型名稱")
    parser.add_argument("--delay", type=float, default=1.5, help="每批間隔秒數（避免觸發免費版 RPM 限制）")
    args = parser.parse_args()

    api_key = load_api_key()
    if not api_key:
        print("[AI] 未偵測到 GEMINI_API_KEY（環境變數或 .env），略過 AI 整理步驟。")
        return

    cache = load_cache()
    offers = collect_target_offers(scope=args.scope)

    # Deduplicate by ai_key and find uncached offers
    pending = []
    seen_keys = set()
    for o in offers:
        raw_name = o.get("raw_name") or o.get("name") or ""
        k = make_ai_key(o["store"], raw_name)
        if k in cache or k in seen_keys:
            continue
        seen_keys.add(k)
        pending.append((k, o))

    print(
        f"[AI] 目標商品共 {len(offers)} 件 | 已有緩存 {len(cache)} 件 | 本次待整理 {len(pending)} 件"
    )
    if not pending:
        print("[AI] 全部商品已有緩存，無需呼叫 API！")
        return

    total_batches = (len(pending) + args.batch_size - 1) // args.batch_size
    if args.max_batches is not None:
        total_batches = min(total_batches, args.max_batches)

    updated = 0
    for b_idx in range(total_batches):
        start = b_idx * args.batch_size
        chunk = pending[start : start + args.batch_size]
        payload = []
        for local_i, (_, o) in enumerate(chunk):
            payload.append({
                "i": local_i,
                "s": o["store"],
                "n": o.get("raw_name") or o.get("name") or "",
                "en": o.get("name_en") or "",
                "rc": (o.get("raw_cats") or "")[:80],
            })

        print(f"[AI] 處理第 {b_idx + 1}/{total_batches} 批（{len(chunk)} 件，模型 {args.model}）...")
        try:
            results = call_gemini_batch(api_key, args.model, payload)
        except Exception as exc:
            print(f"[AI 警告] 第 {b_idx + 1} 批中止：{exc}")
            print(f"[AI] 已安全儲存之前完成的 {updated} 件結果到 {AI_CACHE_PATH}。")
            break

        batch_ok = 0
        for row in results:
            if not isinstance(row, dict):
                continue
            idx = row.get("i")
            if not isinstance(idx, int) or idx < 0 or idx >= len(chunk):
                continue
            zh = (row.get("zh") or "").strip()
            cat = (row.get("cat") or "").strip()
            if cat not in VALID_CATS:
                cat = ""
            if not zh:
                continue
            k, _ = chunk[idx]
            cache[k] = {"zh": zh, "cat": cat}
            batch_ok += 1
            updated += 1

        save_cache(cache)
        print(f"  -> 本批完成 {batch_ok}/{len(chunk)} 件（緩存累計 {len(cache)} 件）")

        if b_idx + 1 < total_batches:
            time.sleep(args.delay)

    print(f"[AI] 完成！本次新增 {updated} 件，總緩存 {len(cache)} 件已寫入 {AI_CACHE_PATH}。")


if __name__ == "__main__":
    main()
