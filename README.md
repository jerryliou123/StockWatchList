# StockWatchList 整合套件（股票＋生活，一包）

台股／美股觀察清單與生活 dashboard 合併成一個套件、一個 zip，
目錄結構與 GitHub repo `jerryliou123/StockWatchList` 一致，解壓即可對應上傳。
之後改版只更新這一個整合 zip，舊的股票 zip 與 life zip 不再更新。

## 怎麼跑（本機）

```bash
python run_daily.py --market all   # 台股＋美股 -> output/tw.html、output/us.html、output/index.html
python run_life.py                 # 生活 dashboard -> output/life.html
python fetch_quotes.py             # 盤中報價快照 -> output/quotes_tw.json、output/quotes_us.json
```

純 Python 3.10+ 標準函式庫，不用安裝套件。

## 怎麼上傳 GitHub

- 只改哪個檔就只上傳哪個檔（路徑照整合包內的相對路徑），不用整包重傳。
- 共用檔只有一份：`.github/workflows/daily.yml`、`intraday.yml`、`fetch_quotes.py`。
- 不要上傳 `cache/`、`output/`、`__pycache__/`（本機快取與產出，雲端會自己產生）。
- 上傳後在 Actions 手動 Run 每日 workflow（market=all）即可重建全部頁面。

---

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
  失敗的股票；Yahoo／證交所／櫃買暫時擋請求時，程式會退回快取並在頁面誠實標示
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

- **量身訂製 GUI（手機＋電腦都常看）**：搜尋框固定在最上方，接著是大盤狀態卡
  （指數、大盤強弱一句話、大字統計先看），再依序是題材輪動、A級、B級、右下角。
  響應式版面：手機單欄、平板雙欄、電腦三欄卡片牆，詳情頁在電腦上
  雙欄（詳情左圖右公司介紹／判讀）。清單卡片精簡只留關鍵數字與標籤，
  點進詳情才看「公司在做什麼」、完整指標與輔助畫線判讀。
  深淺色跟隨系統（prefers-color-scheme），不用手動切換。
- **台股與美股一致來源分級版面**：A級候選、B級觀察、右下角依序，
  大字統計同為「A級候選 X 檔｜B級觀察 X 檔｜右下角正式 X 檔｜擱置 X 檔」，
  每區標級別與歷史勝率，不混算（信心分數回測反單調，不做分數越高越值得進）。
  - A級 TW-GAP15：跳空上漲 >5% 收黑（歷史勝率 62.8%、樣本外 64.6%），
    隔日開盤進場（再跳空 >5% 放棄），+15% 止盈、ATR 止損（5–12%）、
    最長 20 日；指標分數僅參考、不設門檻。
  - B級觀察：跳空 4–5% 收黑增量（54.5%）＋低檔放量長紅漲幅 ≥7%（50.6%），
    同出場；品質低於 A 級，紙上觀察累積紀錄。
  - 右下角開盤觀察清單最後：築底結構、量能、均線、外資、KD/RSI、
    相對強度評分，門檻 70，防追高過濾；參考進場（頸線）、止損、1R/1.5R/2R；
    大盤偏弱時符合條件者標「先擱置」；分數最高名單附未列入／擱置原因。
- **今日題材輪動熱力圖 treemap（台股＋美股）**：A級上方，相近產業合併成
  大題材分區（台股 43 類合併為 24 類，如 IC設計＋IC設計服務＋矽智財、
  CCL＋CCL材料、PCB＋PCB設備耗材；美股細分為 20 區（2026-12-24，原 8 大題材拆細、每區至少 3 檔））、每檔股票一格，
  大型權值股靠左靠上（台股如台積電、聯發科、聯電；美股如 NVDA、TSM、TSLA），
  格子大小依今日成交額
  （無市值資料以成交額代替，平方根縮放避免單檔占滿），紅漲綠跌、
  顏色越深漲跌幅越大（台股美股一致），格內顯示代號、名稱、漲跌%。
  點股票格進個股詳情，點題材標題進入該題材股票頁（列全部股票，
  依當日漲幅排序，點股票看技術圖、返回還原位置）。
  1 檔的類別只代表個股；僅供看資金輪動方向，不是買進依據。
- **美股分級**（與台股一致，趨勢股 16 檔在題材輪動與 A級之間）：
  - A級 US-E06W：60 日漲 >20% 且 RSI2 <20 且指標分數 ≥40
    （歷史勝率 67.6%、樣本外 65.3%），+10% 止盈、-10% 止損、最長 60 日。
  - B級觀察：US-E06 指標分數 <40（未過門檻，歷史勝率 57.1%、樣本外 53.1%）
    ＋ US-A17 對照組（勝率 70.0% 但小賺出場、期望值僅 +0.70%，證據不足），
    不與 A 級混算。美股低檔放量長紅尚未回測，不列入，避免套用台股數字。
  - 「右下角正式符合」只代表通過右下角評分與防追高／觸發檢查，不是雙訊號；
    只有同一檔同時是 A 級候選待進場，才另外標
    「★ 強進場提示（雙策略同時訊號）」（歷史上極少出現，仍是紙上觀察）。
    B 級重疊、擱置、已進場都不算雙訊號。
  - 近 30 日紙上紀錄 A級／B級／右下角分開列（台美一致，不混算）：訊號日、紙上進場、最新收盤、狀態分開顯示；
    右下角正式符合才紙上進場結算（2R 止盈、止損、5 日時間出場、最長 20 日），
    擱置只記錄未進場、不計損益；
    持有狀態寫明持有天數與最新收盤損益，不再每檔重複「不是新進場點」（區塊標題已寫）。紙上紀錄卡不再重複標題已寫的分級／策略標籤
    （B級只留來源子類）；已結算（含止損）保留在近30日內，以訊號日計算超過30日自動移出。
- **趨勢股 16 檔（台美一致）**在今日題材輪動與 A級候選之間：台股為權值股（台積電、聯發科、鴻海、台達電、聯電、日月光投控、廣達、緯創、智邦、大立光、中信金、富邦金、中華電、長榮、技嘉、緯穎），美股為大型股（NVDA、SpaceX、Anthropic、美光、台積電ADR、Google、Microsoft 等）。趨勢分看均線排列／斜率、價格相對均線、RSI/MACD、量能、相對大盤強弱，與右下角評分不同，只是大型股趨勢參考，不是進場訊號。美股另含 S&P 500／Nasdaq／費城半導體 SOX 指數卡。
- 每檔有產業／產品標籤；搜尋框在頁面最上方，可搜尋代號／名稱／產業並顯示符合檔數；「顯示全部產業」下拉移到 A級候選上方，只篩選其下方 A級／B級／右下角清單（趨勢股與題材輪動不受影響）；整張卡可點進個股詳情。
- **台股搜尋全部上市櫃（2026-12-31）**：台股搜尋框除 120 檔觀察池外，全部上市＋上櫃普通股與 ETF（約 2,377 檔，權證／ETN／特別股／REIT 排除）都可搜代號（前綴）或名稱（部分比對）；搜尋結果區分池內／池外兩段：池內 120 檔全部（含趨勢股與今天無訊號者）列代號、名稱、產業與趨勢/A級/B級/右下角標示，點開完整詳情；池外列代號、名稱、上市／上櫃、ETF 標籤。搜尋時下方大盤/趨勢/A/B/右下角整段隱藏只看結果，清除搜尋還原（2027-01-01 修池內趨勢股搜不到），點選即時抓報價（TradingView，上市備援 CNBC，延遲約 15–20 分鐘、上櫃約即時）與 K 線（上市 CNBC 日線、備援證交所月資料；上櫃東方財富日線），含 MA5/10/20/60、EMA9、KD、RSI14，圖可縮放平移；池外沒有訊號判定、產業說明與籌碼，詳情明標來源與延遲，抓不到誠實顯示。清單每日重建時抓證交所／櫃買官方 open data（`watchlist/all_tw.py`），失敗退快取／包內種子 `data/tw_all_seed.csv` 並標清單日期，不擋重建。
- **美股搜尋全部股票（2027-01-01）**：美股搜尋框除 120 檔觀察池外，Nasdaq／NYSE／NYSE American／NYSE Arca／Cboe BZX／IEX 等交易所掛牌普通股（含 ADS、BRK.B 等 class shares）與 ETF（約 11,800 檔，warrant／unit／right／特別股／senior notes／test issue 排除）都可搜代號（前綴）或英文名稱（部分比對、不分大小寫）；結果區池內／池外兩段比照台股，池外列代號、名稱、交易所、ETF 標籤，點選即時抓報價（CNBC 即時為主、TradingView 備援可能延遲）與 K 線（CNBC harmony 日線），含 MA5/10/20/60、EMA9、KD、RSI14；池外沒有訊號判定、產業說明與籌碼，詳情明標來源，抓不到誠實顯示。清單每日重建時抓 Nasdaq 官方 symbol directory（`watchlist/all_us.py`，nasdaqlisted.txt＋otherlisted.txt），失敗退快取／包內種子 `data/us_all_seed.csv` 並標清單日期，不擋重建。
- 詳情 K 線可縮放（雙指捏合／滾輪）與平移（拖曳），期間快捷鈕與重置；點選任一根 K 棒（桌機也可滑鼠停留）會以十字線標示並在圖下方顯示當日開盤／最高／最低／收盤／漲跌%／成交量；
  輔助畫線：支撐（藍）、壓力（橘）、供給區（紫）、趨勢線（青）、
  Fib 回撤（灰藍）、EMA9，各組開關顏色與線對應，避開 K 線紅綠。
  畫線是固定規則自動計算，**未回測驗證，只輔助判讀位置**。
- 返回清單會回到原卡片位置並高亮。

## 資料來源與限制

- 股價：Yahoo Finance chart API（公開但非官方，還原價基準；
  除權息／分割後與市價可能有小差異）。Yahoo 若整批缺某交易日
  （2026-12-22 美股曾 OHLCV 全空、頁面停在 12-21），程式自動改抓
  CNBC chart 日線只補缺漏日（不覆蓋 Yahoo 已有資料，台股上櫃
  CNBC 查不到、不補）；補不到就維持原資料並警告，頁面標示實際日期。
- 台灣50／櫃買日線：CNBC（.FTSETW50／.TWOII）當歷史，最新一根
  落後時用 Yahoo 補（台灣50 ^TSE50、櫃買 IX0043.TWO，2026-12-29
  實測收盤與 MIS 一致；CNBC 曾在收盤後重建仍停前一交易日）。
  指數卡帶自身資料日期，落後全域資料日期會標「指數資料落後」；
  快照收盤價逐檔以指數自身日期判斷套用，不被全域日期擋掉。
- 外資買賣超：證交所 T86（上市）＋櫃買 insti/dailyTrade（上櫃）官方資料，
  一天一請求、全市場一次回來，逐日快取在 `cache/insti_YYYYMMDD.json`，
  之後每天只補新的一天（2 個請求）。舊版 FinMind 逐檔抓 120 次會撞免費
  額度（HTTP 402 警告刷屏），已停用；本機若留有舊 FinMind 快取會自動
  沿用當歷史、不重抓。官方資料約收盤後傍晚公布，尚未公布或抓取失敗時
  程式只彙總警告一次、該日改用舊快取或缺漏，下次運行自動再補。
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
  data.py             Yahoo / 證交所・櫃買官方外資抓取與快取、未收盤棒剔除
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


## 今日題材輪動與題材股票頁（2026-12-22）

台股與美股頁都有「今日題材輪動（產業平均漲跌）」：相近產業合併成大題材（台股 43 類→24 類、美股→20 區，如 AI晶片／算力、記憶體／儲存、雲端／AI平台、銀行、支付／金融科技）統計平均漲跌、上漲家數與最強個股；卡片產業標籤仍保留細分類，產業篩選與熱力圖共用合併後題材。大型權值股在熱力圖靠左靠上，格子大小仍依今日成交額。點題材標題進入題材股票頁，列出該題材全部股票（收盤、今日漲跌、公司做什麼、右下角評分與狀態），點股票看技術圖，返回回到題材頁。

右下角區分三段避免混淆：右下角正式符合（只符合右下角條件，不是雙訊號；雙訊號另標「★ 強進場提示」）、擱置（符合條件但大盤偏弱先擱置）、分數最高但未列入（每檔寫明未列入原因，如高於月線過多、不在築底區間、量比不足）。

## 美股分級與台股一致（2026-12-22）

美股改與台股相同版面：今日題材輪動、趨勢股 16 檔、產業篩選、A級候選（US-E06W 分數≥40，歷史勝率 67.6%、樣本外 65.3%）、B級觀察（US-E06 分數<40，57.1%/53.1%；US-A17 對照組小賺出場）、右下角最後；大字統計四個。美股低檔放量長紅尚未回測，不列入。

## 走勢圖、熱力圖與多國語言（2026-12-22）

- **大盤小走勢圖**：大盤狀態卡的每個指數（加權／S&P 500／Nasdaq／SOX）下方有近 30 日迷你走勢圖與 30 日漲跌，點指數卡仍進完整 K 線圖。
- **題材熱力圖 treemap**：今日題材輪動改為單一 treemap（取代熱力色塊＋長條圖重複呈現）：依題材分區、每檔一格、大小依今日成交額（平方根縮放）、紅漲綠跌；點股票格進個股詳情，點題材標題進題材股票頁。
- **卡片迷你走勢線**：清單與題材頁每張股票卡右上角有近 30 日 sparkline 與 30 日漲跌。
- **介面多語**：搜尋框右側語言切換器，支援繁體中文（預設）、English、Tiếng Việt、ไทย、Español、Deutsch；選擇會記住（localStorage），入口頁同步。介面、卡片欄位、狀態與說明段落跟著切換。
- **公司介紹繁中＋英文**：台美共 240 檔都有英文產業標籤與簡短英文介紹（`data/*_universe.csv` 的 `industry_tag_en`、`company_desc_en` 欄位）；切到英／越／泰／西／德時公司介紹顯示英文版。英文介紹以產業標籤為準，不編造客戶或市占；台股公司名維持中文（專有名詞）。
- 新增檔案 `watchlist/i18n.py`（語言字典與產業標籤英譯對照）；上傳 GitHub 時需一併新增此檔，否則 workflow 會因缺模組失敗。

## 趨勢股位置、放棄門檻與 K 棒點選（2026-12-22 深夜）

- 台股新增趨勢股 16 檔（權值股），美股趨勢股 16 檔由頁面最後移到今日題材輪動與 A級候選之間，台美一致。
- 「顯示全部產業」下拉移到 A級候選上方，標明只篩選下方 A級／B級／右下角清單。
- 候選卡標籤改清楚：「隔日開盤放棄門檻（高於此價不進場）」是進場前判斷（隔日開盤高於訊號日收盤＋5% 就放棄），不是止盈也不是止損；「止盈價（進場後出場）」「止損價（進場後出場）」另外列，待進場以訊號日收盤預估、進場後依實際進場價，已放棄未進場不列止盈／止損。右下角紙上紀錄卡也列止盈（2R）／止損。
- 紙上持有狀態只寫持有天數、進場價、最新收盤與損益%，拿掉每檔重複的「不是新進場點」（區塊標題已寫）。
- 個股詳情點選 K 棒顯示當日開盤／最高／最低／收盤／漲跌%／成交量，十字線標示所選日期；桌機滑鼠停留也可看，拖曳仍是平移。

## UI 加分（2026-12-23 凌晨）

- **錨點導航**：搜尋框下方固定一排快速跳區按鈕（大盤／熱力圖／趨勢股／A級／B級／右下角），點了平滑捲到該區，不用一直往下滑。
- **近30日紙上紀錄預設摺疊**：A級／B級／右下角三區都摺疊成一行（標題＋筆數），點開才渲染卡片；展開狀態會記住，搜尋時自動展開。
- **熱力圖切換漲跌期間**：今日／5日／20日三顆按鈕，格子大小（今日成交額）不變，只換顏色、個股漲跌%與題材平均／上漲家數；顏色深淺門檻依期間調整（今日 ±4%、5日 ±8%、20日 ±15% 達最深）。
- **台股卡片外資小標**：清單、題材頁與個股詳情顯示外資買超／賣超（張，證交所/櫃買官方）、連買天數（≥2 日）與 5 日累計，滑鼠停留看外資資料日；美股無此資料不顯示。
- **載入速度**：頁面資料改緊湊 JSON、價格取 2 位小數、清單項目不再重複帶公司介紹（只留一份）、紙上紀錄卡片延遲渲染、卡片離屏不渲染（content-visibility）。單頁檔案約由 3.8MB 降到 3.0MB。

## 盤中即時刷新（2026-12-23 凌晨）

- 大盤卡下方有「盤中即時刷新」開關（預設開啟、選擇會記住）與「立即刷新」按鈕，狀態列顯示更新時間（台北時間）與下次刷新倒數秒數（盤中每秒更新、刷新中顯示「刷新中…」、盤外/關閉不顯示倒數；手動刷新後重新倒數 15 秒）。
- 盤中每 15 秒由瀏覽器端抓免費公開報價（抓不到就維持舊價、倒數後重試；連續失敗自動拉長到 30/60 秒避免被來源限流，成功即恢復 15 秒）：美股 CNBC restQuote 批次直連（有 CORS，2026-12-23 實測 120/120 檔＋S&P 500/Nasdaq/SOX 全通；Yahoo spark 無 CORS、公開 proxy 當時 allorigins 逾時／corsproxy 401／codetabs 521，故 Yahoo 只當備援）；台股 CNBC 直連上市股與加權指數（延遲約 20 分鐘，2026-12-23 盤中實測上市 90/90 檔＋指數有今日價；上櫃 CNBC 查不到、維持收盤資料）。TWSE mis 無 CORS 標頭、瀏覽器直連被擋且公開 proxy 全滅，故 mis 只作平行直連嘗試（能通就用即時價含上櫃），不再逐一等 proxy 逾時；盤中來源若還回昨收，狀態列會明說延遲中、不誤報已更新。全部連不上時維持收盤資料並顯示提示、稍後自動重試。
- 更新大盤指數、熱力圖（今日漲跌與成交額）、卡片現價／漲跌，並即時補今日 K 棒：用報價的開高低收量新增/更新今日那一根（頁面資料停在前一交易日也補得上，如美股盤中 K 線不再停在前一日），EMA9/MA5/10/20/60 以今日即時價重算，個股詳情頁開著也會同步跳動；今日 K 棒盤中未定案。訊號、紙上紀錄、參考進場／止盈／止損維持收盤資料，不因盤中價改寫。
- 盤外（台股平日 09:00–13:35、美股美東平日 09:30–16:05 以外）自動停止刷新，顯示收盤資料；分頁切到背景時暫停、切回來立即刷新。
- 免費公開報價可能延遲約 15 分鐘或被來源限流，僅供看盤參考，不作下單依據。

### 同源報價快照（2026-12-24）

- 使用者瀏覽器/網路會擋跨域報價網域（CNBC、TradingView 直連都失敗），改由伺服器端抓價：`fetch_quotes.py`（台股主來源證交所基本市況 MIS、CNBC/TradingView 備援補缺，含上市/上櫃/加權指數；美股 CNBC 主、TradingView 補缺）寫 `output/quotes_tw.json`／`quotes_us.json` 跟網站一起發布，頁面先讀同源快照（年齡 ≤20 分鐘才用，狀態列顯示「網站快照 HH:MM（N 分鐘前）」），快照太舊才改走直連來源。
- `.github/workflows/intraday.yml` 盤中約每 5 分鐘跑一次（台股台北 09:00–13:45、美股美東 09:30–16:15，腳本判盤、盤外不發布）：先下載現站 index/tw/us/life 頁面，跟新快照一起發布，現站抓不到就中止、絕不只發布快照洗掉網站；concurrency group 與 daily.yml 相同避免發布競態。GitHub 排程常延遲數分鐘，價格實際約每 5–10 分鐘更新、不是逐秒即時。
- `daily.yml` 每日發布前也會跑 `fetch_quotes.py`，確保快照檔存在；新快照檔數不到一半且舊檔較多時保留舊檔不覆蓋。
- MIS 盤中只回少數檔修復（2026-12-31）：根因是 MIS 欄位 `z` 為當盤成交價、撮合間隔時多數個股 `z='-'`，`pz` 前一盤成交價才是最近成交價；舊版丟掉 `z='-'`，盤中只剩 17–27 檔（指數連續計算永遠有值、收盤後 `z` 填最後成交價才抓滿）。改為 `z` 空時取 `pz`（須有今日成交證據：量>0 或開盤價有值，避免開盤前把昨收當今日價）。快照 `sources.twse_mis.diag` 含 z/pz 使用數、無成交數、上市/上櫃/指數回檔數、每批 HTTP 狀態。台指期期交所 MIS 仍未抓到（GitHub 上請求有回但篩不到、本機被 Cloudflare 擋無法驗證參數），改試 CID=TX/TXF 並把每種組合結果寫進 `sources.taifex_mis.error` 供下次定位；抓不到維持 TradingView TXF1! 備援（延遲約 15 分）。
- 分時走勢回補與標示（2026-12-29）：快照序列稀疏時伺服器端用 Yahoo spark 5 分鐘回補，含台灣50（^TSE50）與櫃買（IX0043.TWO），任一指數稀疏就觸發；台指期無代碼維持累積。非台指期時段外報價時間（台股 13:33、美股盤前 02:21）不進序列。快照過舊改直連時，頁面端再用 CNBC chart 1D（實測有 CORS）回填當日走勢（指數＋個股、稀疏才抓、每輪上限 40 檔、同檔 10 分鐘節流；櫃買/台指期/上櫃 CNBC 無 1D，維持累積）。點數不足 5 點畫點不畫線並標最後一點時間；已收盤但走勢沒走到收盤標「已收盤（走勢不完整）／最後一點 HH:MM」，不把停更時間誤標收盤時間。

### GitHub 排程不可靠與外部排程備援（2026-12-29）

GitHub `schedule` 官方明說高負載時可能延遲、queued job 可能被丟棄；本專案 12/28、12/29 連續兩天盤中快照排程延遲/跳過（快照停在開盤前）。已加雙組錯開 cron 冗餘，但根治要靠外部排程觸發 `workflow_dispatch`。二選一：

**共同前提：fine-grained PAT（最小權限）**
GitHub → Settings → Developer settings → Personal access tokens → Fine-grained tokens → Repository access 只勾 `StockWatchList`、Permissions 只給 **Actions: Read and write**（其餘 No access）、到期 90–180 天。不要用 classic PAT（需 `repo` 全權限）。Token 只放外部服務的 Secret/設定，**絕不放進 repo 或頁面**（公開 repo 放了等於公開）。注意 Actions:write 能觸發該 repo 任何 workflow、取消/停用 run，但不能 push 程式碼、不能碰其他 repo。

**方案 A（長期首選）：Cloudflare Workers Cron**
免費：5 個 Cron Triggers、10 萬 requests/日。步驟：註冊 Cloudflare（免信用卡、開 2FA）→ Workers & Pages → Create Worker → 貼上下方程式 → Settings → Variables and Secrets 新增 **Secret** `GH_TOKEN`（加密存放，設定後看不到原值）→ Settings → Triggers → Cron Triggers 加 `*/5 * * * *`。程式自己判斷台/美盤中時段（含夏令時間），盤外不觸發。

```js
export default {
  async scheduled(event, env, ctx) {
    const now = new Date();
    const tw = new Date(now.toLocaleString('en-US', {timeZone: 'Asia/Taipei'}));
    const us = new Date(now.toLocaleString('en-US', {timeZone: 'America/New_York'}));
    const mins = d => d.getHours() * 60 + d.getMinutes();
    const wd = d => d.getDay() >= 1 && d.getDay() <= 5;
    const twOpen = wd(tw) && mins(tw) >= 535 && mins(tw) <= 830;   // 台北 08:55–13:50
    const twNight = wd(tw) && mins(tw) >= 890 && mins(tw) <= 1435; // 台指期夜盤 14:50–23:55
    const usOpen = wd(us) && mins(us) >= 565 && mins(us) <= 970;   // 美東 09:25–16:10
    if (!twOpen && !twNight && !usOpen) return;
    for (let i = 0; i < 3; i++) {
      const r = await fetch('https://api.github.com/repos/jerryliou123/StockWatchList/actions/workflows/intraday.yml/dispatches', {
        method: 'POST',
        headers: {Authorization: `Bearer ${env.GH_TOKEN}`,
          Accept: 'application/vnd.github+json',
          'X-GitHub-Api-Version': '2022-11-28',
          'User-Agent': 'stockwatchlist-cron'},
        body: JSON.stringify({ref: 'main'})  // ref 填 repo 預設分支
      });
      if (r.ok) return;
      await new Promise(res => setTimeout(res, 10000));
    }
    throw new Error('dispatch failed');
  }
};
```
不要留公開 `fetch` handler，避免 workers.dev 網址被外人觸發。

**方案 B（最快止血，約10分鐘）：cron-job.org**
免費、捐款營運、無準時保證；token 以 header 值存在 job 設定（明文等價，帳號開 MFA）。Create cronjob：URL `https://api.github.com/repos/jerryliou123/StockWatchList/actions/workflows/intraday.yml/dispatches`、時區 Asia/Taipei、週一至五每 5 分鐘（台股 09:00–13:35 一個 job；美股另建 job 用 America/New_York 時區 09:30–16:05）；Advanced：POST、headers 加 `Authorization: Bearer <PAT>`、`Accept: application/vnd.github+json`、`X-GitHub-Api-Version: 2022-11-28`、body `{"ref":"main"}`。開失敗通知信；連續失敗逾 25 次會被自動停用（PAT 到期約 2 小時就會觸發，通知信要看）。

外部排程上線後 GitHub schedule 保留當備援（concurrency 排隊、不重複發布）；穩定 2–3 個交易日後可把 GitHub schedule 視為漏觸發補位。UptimeRobot 免費版無自訂 header，無法觸發 dispatch，不要用。


---

# 生活總覽 Dashboard

七個分頁：**總覽 / 錢與房 / 天氣 / 交通 / 娛樂 / 時尚 / 民生用品**（時尚為真人模特兒照片，來源 Pexels）。
首頁只放摘要卡和今日提醒，詳細都在分頁裡。手機單欄、電腦多欄，跟隨系統深淺色。

## 怎麼跑

```bash
python run_life.py
```

產生 `output/life.html`，用瀏覽器打開即可。純 Python 3.10+ 標準函式庫，不用安裝任何套件。
網路抓不到時頁面照樣產生，抓不到的區塊顯示「資料暫缺」，不會編數字。

放上 GitHub 後，`.github/workflows/daily.yml` 會跟台股／美股頁同一個排程一起跑、一起發布
（台股平日 20:54、美股週二至週六 08:23、生活頁每天台北 07:10），網址是同網站的 `life.html`。

## 每個分頁看什麼

- **總覽**：天氣警示、美元匯率、國際油價、金價、便宜機票跌幅排名、今日 NBA、娛樂與民生摘要。
- **錢與房**：匯率（美元/日圓/歐元）、國際油價、金價、房貸/定存/信貸利率、房價指數、水電價、台灣零售油價。
- **出行**：台北天氣警示（降雨機率、AQI，只做警示不取代天氣 app）、國道壅塞官方查詢連結、
  便宜機票（可搜尋國家或城市，總覽列比平常跌最兇的，點航線連 Google Flights 查即時可訂價）。
- **娛樂**：籃球為主（NBA 比分即時抓、台灣職籃附官方連結）、其他運動進分頁搜尋、
  電影只挑大作／評價最好的幾部、演唱會先列熱門場次。
- **民生用品**：傳統市場／超市／百貨超市分欄，同一品項換算單位價
  （雞蛋每顆、鮮奶每公升、青菜每公斤、衛生紙每抽），特價/會員價/買一送一分開標。

## 資料來源與限制（重要）

每個數字在頁面上都標來源與資料日期。分兩種：

**即時抓取（免金鑰公開來源）**

- 匯率：ExchangeRate-API（每日更新的參考匯率，不是銀行牌告買賣價）
- 國際金價 / 油價：Yahoo Finance（GC=F、CL=F、BZ=F）
- 台北天氣 / 空氣品質：Open-Meteo
- NBA 與其他運動比分：ESPN 公開 scoreboard

**設定檔手動更新（`data_life/*.json`，頁面標「設定檔資料」與日期）**

這些沒有免費可靠的即時 API，所以用設定檔，沒填就顯示「待更新」，不亂編：

- `data_life/flights.json`：機票。填 `current_price_twd`（目前來回含稅價）和
  `usual_price_twd`（近30日平常價），頁面自動算跌幅、總覽自動排名。更新時改 `updated` 日期。
- `data_life/rates.json`：房貸/定存/信貸利率，填 `value` 和 `updated`。
- `data_life/house_utilities.json`：房價指數、水電價、台灣零售油價。
- `data_life/freeway.json`：國道即時路況需要交通部 TDX 金鑰，本站不放金鑰，附 1968 官方連結；
  `status` 可手動填重要壅塞提醒。
- `data_life/entertainment.json`：電影精選（`movies`）、熱門演唱會（`concerts`）、台灣職籃（`taiwan_basketball`）。
  **追蹤歌手名單**填在 `singer_watchlist`（例如 `["歌手A", "歌手B"]`），之後想追蹤誰就加誰。
- `data_life/goods.json`：民生用品價格。每個品項三個通路各填 `price`（單位價）、
  `promo_type`（特價/會員價/買一送一/原價）、`date`（查價日期）、`source`（來源，例：全聯DM）。
  台灣沒有官方即時超市比價 API，適合每週更新特價與重點品項。

## 檔案

- `run_life.py`：主程式
- `life_dashboard/fetchers.py`：即時抓取
- `life_dashboard/render.py`：產生 HTML
- `data_life/*.json`：手動更新的設定檔
- `.github/workflows/daily.yml`：整合版排程（台股/美股/生活頁一起發布）
