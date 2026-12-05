#!/usr/bin/env python3
"""
一鍵重抓四間英國亞超最新商品資料，並自動重建前端 catalog.json 與更新 30 日歷史價。
用法：
  python3 scripts/update_all.py                          # 預設極速 MVP 模式並行抓取 + 重建
  python3 scripts/update_all.py --scope all              # 完整全店抓取 + 重建
  python3 scripts/update_all.py --max-pages 2            # 測試模式（每店最多 2 頁）
  python3 scripts/update_all.py --skip-scrape            # 跳過爬蟲直接重建 JSON
  python3 scripts/update_all.py --stores waso,starrymart
"""

import argparse
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SCRAPERS = {
    "wanahong": "scrapers/fetch_wanahong.py",
    "orientalmart": "scrapers/fetch_orientalmart.py",
    "waso": "scrapers/fetch_waso.py",
    "starrymart": "scrapers/fetch_starrymart.py",
    "hiyou": "scrapers/fetch_hiyou.py",
    "fabulous": "scrapers/fetch_fabulous.py",
    "koreafoods": "scrapers/fetch_koreafoods.py",
}


def run_step(cmd, label, capture=False):
    print(f"\n========== {label} ==========")
    t0 = time.time()
    proc = subprocess.run(
        cmd,
        cwd=ROOT_DIR,
        capture_output=capture,
        text=True,
    )
    elapsed = time.time() - t0
    if capture:
        if proc.stdout:
            print(proc.stdout.rstrip())
        if proc.stderr:
            print(proc.stderr.rstrip(), file=sys.stderr)
    if proc.returncode != 0:
        raise RuntimeError(f"{label} 失敗（exit code={proc.returncode}）")
    print(f"完成 {label}（耗時 {elapsed:.1f} 秒）")


def main():
    parser = argparse.ArgumentParser(description="一鍵更新英國亞超格價網資料")
    parser.add_argument("--max-pages", type=int, default=None, help="每間店最多抓取頁數（測試用）")
    parser.add_argument(
        "--stores",
        default="wanahong,orientalmart,waso,starrymart,hiyou,fabulous,koreafoods",
        help="要更新的商店（逗號分隔：wanahong,orientalmart,waso,starrymart,hiyou,fabulous,koreafoods）",
    )
    parser.add_argument("--skip-scrape", action="store_true", help="跳過爬蟲，直接由現有 CSV 重建 JSON")
    parser.add_argument("--skip-ai", action="store_true", help="跳過 AI 商品整理步驟")
    parser.add_argument(
        "--scope",
        default="mvp",
        choices=["mvp", "all"],
        help="資料與爬蟲範圍：mvp（4 大精選類極速抓取）或 all（全店商品）",
    )
    parser.add_argument(
        "--sequential",
        action="store_true",
        help="依序執行爬蟲（預設並行同時抓 4 間店）",
    )
    parser.add_argument(
        "--continue-on-error",
        action="store_true",
        help="單間商店失敗時仍繼續用其餘最新資料重建 catalog.json（適合 CI 自動排程）",
    )
    args = parser.parse_args()

    t_start = time.time()
    selected = [s.strip().lower() for s in args.stores.split(",") if s.strip()]
    jobs = []
    for key in selected:
        if key not in SCRAPERS:
            print(f"略過未知商店: {key}")
            continue
        cmd = [sys.executable, SCRAPERS[key], "--scope", args.scope]
        if args.max_pages is not None:
            cmd.extend(["--max-pages", str(args.max_pages)])
        jobs.append((key, cmd))

    if not args.skip_scrape and jobs:
        failures = []
        if args.sequential or len(jobs) == 1:
            for key, cmd in jobs:
                try:
                    run_step(cmd, f"抓取 {key} ({args.scope})", capture=False)
                except Exception as exc:
                    failures.append(str(exc))
                    if not args.continue_on_error:
                        raise
        else:
            print(f"並行啟動 {len(jobs)} 間商店爬蟲 (scope={args.scope})...")
            with ThreadPoolExecutor(max_workers=min(7, len(jobs))) as pool:
                future_map = {
                    pool.submit(run_step, cmd, f"抓取 {key} ({args.scope})", True): key
                    for key, cmd in jobs
                }
                for fut in as_completed(future_map):
                    key = future_map[fut]
                    try:
                        fut.result()
                    except Exception as exc:
                        print(f"[警告] {key} 抓取異常: {exc}", file=sys.stderr)
                        failures.append(str(exc))
            if failures and not args.continue_on_error:
                raise RuntimeError("部分商店抓取失敗: " + "; ".join(failures))
            if failures and len(failures) == len(jobs):
                raise RuntimeError("全部商店抓取均失敗，終止重建。")

    if not args.skip_ai:
        try:
            run_step(
                [sys.executable, "scripts/ai_enrich.py", "--scope", args.scope],
                f"AI 整理新商品名稱與分類 ({args.scope})",
            )
        except Exception as exc:
            print(f"[警告] AI 整理步驟異常（不影響重建）：{exc}", file=sys.stderr)
        try:
            run_step(
                [sys.executable, "scripts/ai_vision_origin.py"],
                "AI 圖片辨識出前一丁產地（有緩存自動跳過）",
            )
        except Exception as exc:
            print(f"[警告] Vision 圖片產地辨識異常（不影響重建）：{exc}", file=sys.stderr)

    run_step(
        [sys.executable, "scripts/build_data.py", "--scope", args.scope],
        f"清洗資料並重建 catalog.json ({args.scope})",
    )
    print(f"\n全部更新完成！總耗時 {time.time() - t_start:.1f} 秒。")


if __name__ == "__main__":
    main()
