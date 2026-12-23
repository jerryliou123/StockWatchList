# 生活總覽 Dashboard

五個分頁：**總覽 / 錢與房 / 出行 / 娛樂 / 民生用品**。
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
