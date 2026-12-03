# 🇬🇧 英國亞超格價網 (UK Asian Supermarket Price Compare)

為在英港人及亞超買餸用家而設嘅靜態格價網，統一比較四間英國熱門網上亞超嘅價錢、優惠同英國本土免運門檻：

- **華南行（Wah Nam Hong）**
- **Oriental Mart**
- **Waso**
- **Starry Mart**

目前 MVP 版本專注於四大高頻品類：**袋裝即食麵・公仔麵**、**杯麵・碗麵**、**薯片・蝦條・脆片**、**飲品・維他・茶飲**，並支援：
- 中英文（繁簡兼容）即時搜尋 ＋ 網址同步分享連結
- 跨店同款比價 ＋ 「跨店價差王」排序 ＋ 平均每件單價
- **一籃子格價 + 湊免運計算機**（連英國各店免運門檻與「拆單 vs 單店買齊」對比）
- 輕量 30 日歷史價格追蹤（`data/price_history.json`）

---

## 資料夾結構

```text
├── scrapers/                 # 四間超市爬蟲（支援 --scope mvp 極速模式 / --scope all 全店）
├── scripts/
│   ├── build_data.py         # 資料清洗、跨店配對、歷史價記錄、生成 catalog.json
│   └── update_all.py         # 一鍵並行重抓 4 間店 + 重建前端資料
├── data/                     # 原始 CSV 及 30 日價格歷史 price_history.json
├── web/                      # Vite + React 靜態前端
└── .github/workflows/
    └── daily-update.yml      # GitHub Actions 每日自動抓價 + 部署 GitHub Pages
```

---

## 本機指令

### 1. 本機預覽網頁
```bash
cd web
npm install
npm run dev
```

### 2. 更新資料（極速 MVP 模式，約 2–3 分鐘）
```bash
pip install -r requirements.txt
python3 scripts/update_all.py --scope mvp
```
如果只想用現有 CSV 重新計算配對與前端 JSON：
```bash
python3 scripts/build_data.py --scope mvp
```
如果想改抓全店所有商品：
```bash
python3 scripts/update_all.py --scope all
```

---

## 上線與每日自動更新（GitHub Pages / Vercel）

1. 將整個專案推上 GitHub Repository（包含 `data/` 同 `web/public/data/catalog.json`）。
2. **啟用 GitHub Pages**：到 Repo 的 **Settings → Pages → Source**，揀選 **GitHub Actions**。
3. **授權自動提交**：到 **Settings → Actions → General → Workflow permissions**，揀選 **Read and write permissions**。
4. 之後每日英國時間凌晨（04:00 UTC）會自動執行 `.github/workflows/daily-update.yml` 抓最新價錢、更新歷史價並重新發布網站；你亦可以隨時喺 **Actions** 分頁手動按 **Run workflow** 立即更新。
5. （可選）如果部署去 **Vercel**，將 Root Directory 設為 `web` 即可，GitHub Actions 每日推返新嘅 `catalog.json` 上 GitHub 後 Vercel 亦會自動重新建置。
