# 台股 ABC+H / SOP 3.0 多股自動更新儀表板（GitHub Pages 包）

本專案將 **2313 華通**、**2308 台達電**（完整 16 頁結構）與 **2330 台積電**（基準預載）整合進單一網頁 `index.html`，並透過 `data.json` + 純標準庫 `scripts/update_data.py` + GitHub Actions 實現平日盤後自動更新。

## 檔案結構
- `index.html`：共用多股 16 頁互動式儀表板（自動讀取同目錄 `data.json`，若離線開啟則自動退回內建快照）。
- `data.json`：集中存放所有股票的價量、技術指標、籌碼、財報、月營收與 96 格證據矩陣。
- `scripts/update_data.py`：純 Python 標準庫腳本（免 `pip install`），抓取證交所 `STOCK_DAY` 並重算 MA5/10/20、Z 分數、20 日最大回撤、近 5 日報酬與進場檢核。
- `.github/workflows/update.yml`：平日台灣時間 **22:00（UTC 14:00）** 自動執行並提交更新回 `data.json`。

## 5 分鐘部署到 GitHub Pages
1. 在 GitHub 建立一個新的 Repository（可設為 Public 或 Private）。
2. 將本壓縮包內的所有檔案與資料夾（含 `.github/` 隱藏資料夾）上傳並 Push 至 `main` 分支。
3. 前往 Repo 的 **Settings → Actions → General → Workflow permissions**，勾選 **Read and write permissions** 並儲存。
4. 前往 **Settings → Pages → Build and deployment**，Source 選 **Deploy from a branch**、Branch 選 `main` / `(root)` 並儲存。
5. 前往 **Actions → Update Taiwan Stock ABC+H Dashboard → Run workflow** 手動試跑一次，確認 `data.json` 成功更新。

## 如何新增其他自選標的
只需在 `data.json` 的 `"stocks"` 物件下複製一檔既有結構（修改 `"code"` 與 `"name"`），或直接在網頁右上角點擊「**+ 自選 / 更新數據**」匯入/匯出新的 `data.json` 覆蓋上傳即可。
