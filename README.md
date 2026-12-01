# 少子高齡化與民生補助視覺化分析

以 **Vue 3 + D3.js + Bootstrap 5** 製作的互動式分析網頁，議題為「住＋育＋補」政策、敬老卡與健保補助攻防（2026 九合一選舉），從三個可量化面向切入：

1. 社福新聞報導量
2. 各縣市補助金額
3. 各縣市人口結構

## 功能

| 區塊 | 說明 |
|------|------|
| KPI 卡片 | 累計報導則數、健保全額補助縣市數、每月自付保費、老年人口比與補助的相關係數 |
| ① 新聞報導量折線圖 | 三大議題逐月趨勢、關鍵事件虛線標註，可切換顯示議題；滑過月份顯示各議題則數、合計與較上月增減 |
| ② 人口結構 × 補助氣泡圖 | X 為 65+ 占比、Y 為每位長者年補助、圓大小為人口；可篩選全部／六都／健保全額補助縣市，點擊顯示縣市明細 |
| ③ 縣市排行長條圖 | 可切換老年人口比、幼年人口比、老化指數、每位長者年補助、估算年補助總額 |
| 解讀與攻防觀察 | 依資料自動計算的文字摘要 |
| 共通設計 | 每張圖皆有顏色圖例與 Tooltip；圖②③共用選取縣市；支援深淺色主題（依系統設定） |

## 技術棧

- [Vue 3](https://vuejs.org/)（`<script setup>`）
- [D3.js v7](https://d3js.org/)
- [Bootstrap 5.3](https://getbootstrap.com/)
- [Vite 5](https://vitejs.dev/)

## 快速開始

需求：Node.js 18 以上。

```bash
npm install
npm run dev       # 開發模式
npm run build     # 打包至 dist/
npm run preview   # 預覽打包結果
```

## 專案結構

```
.
├─ index.html
├─ package.json
├─ vite.config.js
└─ src/
   ├─ main.js                 進入點：載入 Bootstrap、依系統設定切換主題
   ├─ App.vue                 版面：header / main / footer
   ├─ assets/app.css          D3 圖表與 Tooltip 的全域樣式
   ├─ utils/tooltip.js        共用 Tooltip
   ├─ data/                   所有資料皆放這裡
   │  ├─ counties.js          縣市人口結構、敬老卡額度、健保補助，並計算衍生欄位
   │  ├─ news.js              每月報導量與關鍵事件
   │  ├─ metrics.js           排行指標定義與顏色對照
   │  └─ references.js        參考資料清單（顯示於頁尾）
   └─ components/
      ├─ AppHeader.vue        Bootstrap navbar 與錨點導覽
      ├─ AppFooter.vue        參考資料與資料說明
      ├─ KpiCards.vue
      ├─ NewsTrendChart.vue   圖①
      ├─ ScatterChart.vue     圖②
      ├─ RankChart.vue        圖③
      ├─ InsightPanel.vue
      └─ ChartLegend.vue      共用顏色圖例
```

## 資料說明

| 資料 | 狀態 | 來源 |
|------|------|------|
| 人口結構（65+、0–14 歲占比、人口） | ✅ 真實：內政部戶政司 2026 年 9 月底 | 老喬報整理表；另以 Care喵 2026-08 資料交叉核對 |
| 六都敬老卡額度 | ✅ 真實：2026 年新聞整理 | NOWnews（台北、新北、高雄 600／桃園 800／台中 1000 點每月；1 點＝1 元） |
| 長者健保全額補助縣市 | ✅ 真實：新聞整理 | 風傳媒：新竹市、苗栗、南投、嘉義市、屏東、花蓮、台東；每月 826 元 |
| 新聞報導量／聲量 | ⚠️ 需自行取得：Google Trends 搜尋熱度、各報站內搜尋篇數（預設僅有示意資料） | 見下 |

### 已知限制
- 人口百分比取小數 1 位，估算總額可能有些微誤差。
- 敬老卡額度僅納入六都定額點數；台南為公車免費搭乘（無點數，未計入）；非六都縣市自辦的敬老金、重陽禮金等未納入，因此「0」不代表沒有補助。
- 嘉義市長者健保補助預計 10 月起試辦、雲林預計 2027 上路，資料以新聞發布時的狀態為準，請以各縣市公告為準。
- 估算年補助總額＝65+ 人口 × 每位長者年補助，假設全員領取，僅作規模比較。

### src/data/counties.js
欄位：`[縣市, 65+占比%, 0–14占比%, 人口(萬), 敬老卡年額度(元), 健保全額補助(1/0), 備註]`；程式自動計算每位長者年補助、老化指數、估算年補助總額。

### 圖①資料來源（src/data/news.json）
圖①可切換四種來源；沒有資料的來源會顯示「尚無資料」與操作提示，預設顯示第一個有資料的真實來源。

| 來源 | 意義 | 取得方式 |
|------|------|----------|
| Google Trends 搜尋熱度 | 民眾搜尋的相對熱度（0–100），**不是**新聞則數 | `npm run fetch:trends` |
| 各報站內搜尋 | 各報站內搜尋該月的結果篇數，可在 Tooltip 看到各報分項 | `npm run papers:template` → 填表 → `npm run import:papers -- data/papers-template.csv` |
| PTT 討論量 | 各看板標題含關鍵字的每月發文篇數（不含推文），Tooltip 可看各看板分項 | `npm run fetch:ptt` |
| 示意資料 | 展示用假資料，圖上會警示 | 預設內建 |

關鍵字定義在 `scripts/topics.mjs`，兩種來源共用，口徑一致：
- 住＋育＋補 ＝「婚育宅」「租金補貼」「住宅補貼」「育兒補助」「生育補助」「育兒津貼」六詞**合計**（「住育補」在 Google Trends 查無資料，故改用）；
- 敬老卡 ＝「敬老卡」；健保補助 ＝「健保補助」。

各報站內搜尋與 PTT 同樣將該議題的關鍵字篇數合計；注意同時含多個關鍵字的文章會重複計算，合計值可能高於實際不重複的篇數。

**Google Trends**
```bash
npm install
npm run fetch:trends                 # 以「敬老卡」為錨點分批查詢（Trends 單次最多 5 詞，本專案有 8 詞），換算至同一尺度後依議題合計
npm run fetch:trends -- --separate   # 各關鍵字單獨查詢，各自 0–100 後合計（各詞權重相同，不代表真實量級，僅供參考）
```
使用非官方套件 `google-trends-api`，Google 可能限流（429），腳本會自動等待重試；仍失敗請稍後或換網路再試，也可在 trends.google.com.tw 手動下載 CSV 後整理成月平均。週資料以週起始日所屬月份取平均。

**各報站內搜尋**
```bash
npm run papers:template              # 產生 data/papers-template.csv（每家報紙 8 個關鍵字 × 11 個月 = 88 列）
# 用試算表開啟，逐列點 url 查詢，把該月結果篇數填入 count 欄（可分批填）
npm run import:papers -- data/papers-template.csv
```
- 報紙與查詢網址在 `scripts/papers.mjs`，預設只有自由時報（網址可帶日期區間）。要加其他報紙：到該報網站搜尋、設好日期區間後，複製瀏覽器網址列，把關鍵字與日期換成 `{kw}`、`{start}`、`{end}`（也支援 `{start_slash}`、`{start_compact}` 等格式）貼進去；`npm run papers:template` 會印出範例連結供你先確認。不能用網址帶日期的網站，不適合這種做法。
- 若要寫爬蟲自動計數，請先確認各站使用條款與 robots 規範。
- 未填的月份以 0 計；匯入可分批執行，會與既有資料合併。

**PTT（www.ptt.cc）**
- 要統計的看板在 `scripts/ptt.mjs`，預設 Gossiping, HatePolitics, home-sale, tax, 有發現新的看版可以直接增加。
- 計數為「標題含關鍵字的發文」，含 Re: 回文，不含推文與內文；PTT 討論量代表特定族群的討論熱度，不等同新聞報導量。

## 新增指標

在 `src/data/metrics.js` 的 `metrics` 加入一筆 `{ n: '名稱', f: d => 數值 }`，圖③的下拉選單會自動出現。

## 參考資料

完整清單見 `src/data/references.js`，也顯示於網頁頁尾，包含風傳媒、TVBS、聯合新聞網、自由時報、NOWnews、常春月刊等新聞報導。
