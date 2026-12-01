import data from './news.json'
// 三個議題
export const topics = [
  { k: 'a', n: '住＋育＋補', c: 'var(--bs-primary)' },
  { k: 'b', n: '敬老卡', c: 'var(--bs-danger)' },
  { k: 'c', n: '健保補助', c: 'var(--bs-success)' }
]
// 資料來源（news.json 由 npm run fetch:trends / import:papers 更新；series 為 null 表示尚無資料）
const S = data.sources
export const sources = [
  { id: 'trends', label: 'Google Trends 搜尋熱度', short: 'Google Trends', unit: '搜尋熱度指數（多關鍵字議題為各詞平均）', suffix: '', sumable: false, detailLines: true,
    hint: '執行 npm run fetch:trends 取得 2026 年 1–11 月搜尋熱度。', ...S.trends },
  { id: 'papers', label: '各報站內搜尋', short: '各報站內搜尋', unit: '每月篇數', suffix: ' 篇', sumable: true,
    hint: '執行 npm run papers:template 產生填表範本，查完各報站內搜尋填入篇數後，執行 npm run import:papers -- data/papers-template.csv。', ...S.papers },
  { id: 'ptt', label: 'PTT 討論量', short: 'PTT', unit: '每月發文篇數（標題含關鍵字）', suffix: ' 篇', sumable: true,
    hint: '執行 npm run fetch:ptt，統計 scripts/ptt.mjs 所列看板 2026 年 1–11 月的發文篇數。', ...S.ptt },
  { id: 'sample', label: '示意資料', short: '示意資料', unit: '每月則數（示意）', suffix: ' 則（示意）', sumable: true, ...S.sample }
]
// 預設顯示第一個有資料的真實來源；都沒有才用示意資料
export const defaultSource = (sources.find(s => s.series && s.id !== 'sample') ?? sources.find(s => s.series)).id
// 事件：[月份索引(0起), 標籤, 新聞大綱(每行一點), 來源]
export const events = [
  [3, '南投健保補助上路', [
    '4/1 起南投縣「老人健保自付額補助計畫」上路',
    '對象：設籍南投、年滿 65 歲長者，及 55 歲以上原住民',
    '每月補助 826 元，一年約省近 1 萬元；不排富、免申請',
    '3 月底前入籍即可納入；縣府與健保署跨機關比對，自動代繳',
    '南投 65 歲以上約 10.7 萬人（占 22.84%），預算約 10 億元'], 'TVBS 健康，2026-06-23'],
  [6, '高雄敬老卡改制', [
    '7/1 起敬老卡由「每年 1,200 點」改為「每月 600 點」，年額度最高 7,200 點',
    '公車、渡輪、輕軌全額免費；高捷、台鐵半價扣點',
    '特約計程車單趟扣抵上限提高至 85 點',
    '全台首創門診掛號費折抵：市立醫院與區衛生所每筆扣 50 點',
    '7/1 先開通 6 家院所，7/27 再追加 5 家醫院'], 'NOWnews，2026-06-27'],
  [7, '參選人加碼政見', [
    '8/1 宜蘭縣長參選人林國漳：55 歲以上原民提高敬老卡至每年 1.2 萬點',
    '併提健保費全額補助、帶狀皰疹疫苗全額補助',
    '9 月台中市長參選人何欣純：續辦老人健保補助、補助帶狀疱疹疫苗',
    '敬老卡每月 1000 點不再月底歸零，可累積至當年度，並擴大至藥局、超商、超市、農漁會'], '自由時報 2026-08-01；聯合新聞網'],
  [10, '11/28 投票', [
    '2026 九合一選舉投票日',
    '敬老卡與健保補助為各縣市候選人政見攻防焦點，長期財源（不排富、全額補助）為主要爭點'], '本專案整理']
]
