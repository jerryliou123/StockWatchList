# 台股／美股觀察清單 Python 腳本包

每天自己跑一次，產生台股與美股觀察清單網頁（靜態 HTML，瀏覽器直接開）。
**紙上觀察用，不是買進推薦，也不預測漲跌。** 策略證據不足以投入真實資金，
先累積紙上紀錄再評估。

## GitHub 雲端版（自動跑＋免費網站，推薦）

不用開自己電腦：GitHub Actions 每天自動抓資料產生網頁，GitHub Pages
免費託管，固定連結分享給別人也能看。程式碼裡沒有個人財務資訊、沒有憑證。

### 先知道兩件事

- **repo 要公開（Public）才能免費**：GitHub 免費帳號的 Pages 只支援公開 repo，
  Actions 在公開 repo 也不扣免費額度。公開的意思是別人看得到程式碼和策略規則
  （頁面上本來就寫了），但看不到你的帳號密碼或財務資料。
  私人 repo 的 Pages 需要付費方案（GitHub Pro 以上）。
- **排程時間是台北時間對照**（GitHub cron 用 UTC，檔案裡已換算好）：

  | 觸發 | 台北時間 | 用途 |
  |---|---|---|
  | 週一至週五 20:54 | 台股收盤後 | 更新台股（美股頁同步重建，顯示最近收盤） |
  | 週二至週六 08:23 | 美股收盤後 | 更新美股（台股頁同步重建，顯示最近收盤） |

  排程每次都跑台股＋美股（`--market all`），兩頁不會互相消失；
  未收盤市場的盤中資料會被剔除，頁面標示實際資料日期。
  GitHub 排程可能延遲幾分鐘到十幾分鐘，屬正常現象。

### 一步一步放上去（不用 git，純網頁操作）

1. **建立 repo**：登入 GitHub → 右上角「+」→「New repository」→
   Repository name 填例如 `watchlist` → 選 **Public** →「Create repository」。
2. **上傳檔案**：在 repo 頁面點「uploading an existing file」
   （或 Add file → Upload files），把解壓後資料夾裡的檔案拖進去：
   `run_daily.py`、`README.md`、`requirements.txt`、`.gitignore`、
   `watchlist` 資料夾、`data` 資料夾。
   **不要上傳 `cache` 和 `output` 資料夾**（快取和產出，雲端會自己產生）。
   拖完點「Commit changes」。
3. **建立排程檔**：`.github` 是隱藏資料夾，拖曳上傳常被漏掉，
   所以手動建：在 repo 點 Add file → Create new file，
   檔名欄位直接打 `.github/workflows/daily.yml`（打 `/` 會自動變成資料夾），
   再把本套件 `.github/workflows/daily.yml` 的內容整份複製貼上
   （用記事本／文字編輯器打開複製），點「Commit changes」。
   （如果第 2 步拖曳時 `.github` 資料夾有成功上傳，這步可跳過，
   到 repo 裡確認 `.github/workflows/daily.yml` 存在即可。）
4. **開啟 Pages**：repo 上方 Settings → 左邊 Pages →
   「Build and deployment」的 Source 選 **GitHub Actions**。
5. **啟用並測試 workflow**：repo 上方 Actions 分頁 →
   如果出現啟用按鈕（「I understand my workflows, enable them」）點下去 →
   左邊選「每日更新觀察清單網站」→ 右邊「Run workflow」→
   market 選 `all` → Run。等幾分鐘，出現綠色勾勾就是成功。
6. **打開網站**：連結格式是 `https://你的帳號.github.io/watchlist/`
   （repo 名不同就換成你的 repo 名）。入口頁可點進台股／美股頁，
   各自標示資料日期。之後每天自動更新，連結不變。

### 常見失敗排查

- **Actions 裡沒有 workflow**：`.github/workflows/daily.yml` 沒上傳成功，
  回到第 3 步手動建立；檔名和路徑要一字不差。
- **Run workflow 成功但網站打不開（404）**：Pages 的 Source 還沒選
  GitHub Actions（第 4 步），或第一次發布要等幾分鐘；確認連結的帳號和 repo 名拼字。
- **deploy 那步失敗、寫 Pages 相關錯誤**：同上，先確認第 4 步設定，
  再到 Actions 重新 Run workflow。
- **抓資料失敗**：點進失敗的那次執行看 log。「抓資料並產生網頁」步驟會列出
  失敗的股票；Yahoo／FinMind 暫時擋請求時，程式會退回快取並在頁面誠實標示
  資料日期，隔天排程通常就恢復。全部失敗時等一陣子手動 Run workflow 重跑。
- **排程沒準時跑**：GitHub 排程本來就可能延遲；另外公開 repo 若 60 天
  沒有任何活動，GitHub 會自動停用排程，到 Actions 分頁重新啟用即可。
  排程只在預設分支（main）上生效。

### 之後要改程式

在 GitHub 網頁上點檔案 → 鉛筆圖示直接編輯 → Commit changes，
下次排程就用新版。想立刻更新就手動 Run workflow 一次。

---

## 本機版（自己電腦跑）

## 安裝

只需要 **Python 3.10 以上**，不用安裝任何套件（純標準函式庫）。

- Windows：到 python.org 安裝 Python，勾選「Add Python to PATH」。
- macOS：系統通常已有 `python3`，或用 Homebrew `brew install python`。

確認版本：

```bash
python --version    # Windows
python3 --version   # macOS
```

## 每日運行

在這個資料夾裡執行：

```bash
python run_daily.py --market all    # 台股＋美股（Windows）
python3 run_daily.py --market all   # macOS
```

只跑單一市場：

```bash
python run_daily.py --market tw     # 產生 output/tw.html
python run_daily.py --market us     # 產生 output/us.html
```

產生的 `output/index.html`（入口頁）、`output/tw.html`、`output/us.html`
用瀏覽器開啟即可（離線也能開，資料已內嵌在檔案裡）。建議運行時間：

- 台股：交易日收盤後（約 14:00 後，外資資料較晚，20:00 後較完整）
- 美股：美股收盤後（台灣時間約 08:30 後，夏令約 07:30 後）

未收盤時跑，程式會自動剔除盤中 K 棒，頁面顯示的是最近一個收盤日資料，
並標示資料日期。

其他參數：

```bash
python run_daily.py --market tw --no-download   # 只用 cache/ 快取，不連網
```

## 自動排程範例

### Windows（工作排程器）

1. 開啟「工作排程器」→ 建立基本工作。
2. 觸發程序：每週一到週五 20:30（台股）；美股可另建一個 08:30。
3. 動作：啟動程式，程式填 `python`，引數填
   `run_daily.py --market tw`，開始位置填這個資料夾的完整路徑。

### macOS（crontab）

```bash
crontab -e
# 平日 20:30 跑台股、08:30 跑美股（路徑改成你的）
30 20 * * 1-5 cd /path/to/watchlist-python-package && /usr/bin/python3 run_daily.py --market tw >> run.log 2>&1
30 8  * * 1-5 cd /path/to/watchlist-python-package && /usr/bin/python3 run_daily.py --market us >> run.log 2>&1
```

## 頁面內容

- **右下角開盤觀察清單在前**：築底結構、量能、均線、外資（台股）、KD/RSI、
  相對強度評分，門檻 70，防追高過濾；參考進場（頸線）、止損、1R/1.5R/2R 目標；
  大盤偏弱時符合條件者標「先擱置」；分數最高名單附未列入原因。
- **候選策略訊號在後**：
  - 台股 TW-GAP15：跳空上漲 >5% 收黑，隔日開盤進場（再跳空 >5% 放棄），
    +15% 止盈、ATR 止損（5–12%）、最長 20 日；指標分數僅參考、不設門檻。
  - 美股 US-E06W：60 日漲 >20% 且 RSI2 <20 且指標分數 ≥40，
    +10% 止盈、-10% 止損、最長 60 日；US-A17 為對照組。
  - 同一檔同時出現在右下角與候選待進場，標「★ 強進場提示（雙策略同時訊號）」
    （歷史上極少出現，仍是紙上觀察）。
  - 近 30 日紙上紀錄：訊號日、紙上進場、最新收盤、狀態分開顯示；
    已進場者明示「不是新進場點」。
- **美股趨勢股 16 檔**在最後，含 S&P 500／Nasdaq／費城半導體 SOX 指數卡。
- 每檔有產業／產品標籤，可搜尋與依產業篩選；整張卡可點進個股詳情。
- 詳情 K 線可縮放（雙指捏合／滾輪）與平移（拖曳），期間快捷鈕與重置；
  輔助畫線：支撐（藍）、壓力（橘）、供給區（紫）、趨勢線（青）、
  Fib 回撤（灰藍）、EMA9，各組開關顏色與線對應，避開 K 線紅綠。
  畫線是固定規則自動計算，**未回測驗證，只輔助判讀位置**。
- 返回清單會回到原卡片位置並高亮。

## 資料來源與限制

- 股價：Yahoo Finance chart API（公開但非官方，還原價基準；
  除權息／分割後與市價可能有小差異）。
- 外資買賣超：FinMind 公開 API（免費額度有限，抓不到時頁面外資欄位會偏低，
  程式會在終端機警告並退回舊快取）。
- 股票池：台股 120 檔流動性股票、美股 120 檔大型流動性股票
  （`data/tw_universe.csv`、`data/us_universe.csv`，含產業標籤；
  股票池是固定快照，不會自動換股，要更新請手動編輯 CSV）。
- 回測數字有倖存者偏誤（用今天的贏家回測過去）、參數經搜尋挑選，
  勝率／期望值系統性偏樂觀：右下角台股回測勝率約 31–38%（最高約 45.9%），
  未達 50% 標準；候選策略樣本外台股約 64.5%、美股約 65.3%，
  但組合容量與群聚未驗證。**紙上觀察，不要投入真實資金。**
- 抓取失敗的股票會列在終端機警告，頁面不會編造資料；
  全部失敗時請檢查網路後重跑。
- `cache/` 是下載快取，可刪除（下次運行會重抓）；
  `output/` 是產生的網頁。

## 檔案結構

```
run_daily.py          主入口
watchlist/
  data.py             Yahoo / FinMind 抓取與快取、未收盤棒剔除
  indicators.py       均線/EMA/RSI/KD/ATR/MACD/型態代理
  strategies.py       右下角評分、候選策略、紙上結算、趨勢分
  aux.py              支撐/壓力/供給區/趨勢線/Fib 輔助畫線計算
  render.py           HTML 頁面產生（卡片、詳情圖、縮放、開關）
data/
  tw_universe.csv     台股 120 檔＋產業標籤
  us_universe.csv     美股 120 檔＋產業標籤與公司說明
requirements.txt      無需安裝套件
.github/workflows/
  daily.yml           GitHub Actions 排程＋Pages 發布（雲端版用）
output/               產生的 index.html / tw.html / us.html（不用上傳）
cache/                下載快取（不用上傳）
```
