// 各報站內搜尋：以 Google 搜尋語法 site:{網域} 搭配日期區間，逐月查詢「關鍵字」的結果。
// 要新增新聞網，只要在 PAPERS 加一行 { name, site }：
//   name  顯示名稱（會出現在圖①的 Tooltip 與 CSV）
//   site  網域或「網域/路徑」，不含 https://。例：'news.ltn.com.tw'、'udn.com/news'、'www.cna.com.tw'
// 進階（選填）：
//   url   自訂查詢網址範本，取代 Google；可用佔位符 {kw} {start} {end}（YYYY-MM-DD）、
//         {start_slash} {end_slash}（YYYY/MM/DD）、{start_compact} {end_compact}（YYYYMMDD）
// 設定後執行 npm run papers:template，終端機會印出每家的第一個連結，請先開啟確認。
export const PAPERS = [
  { name: '自由時報', site: 'ltn.com.tw' },
  { name: '聯合新聞網', site: 'udn.com' },
  { name: '中國時報', site: 'chinatimes.com' },
  { name: '中央社', site: 'cna.com.tw' },
  { name: '風傳媒', site: 'storm.mg' },
  { name: 'ETtoday', site: 'ettoday.net' }

  // { name: '某某新聞網', site: 'example.com.tw' },
  // { name: '某報（自訂搜尋頁）', url: 'https://example.com/search?q={kw}&from={start_slash}&to={end_slash}' },
]

// 關鍵字是否加雙引號做精確比對（建議開啟，否則 Google 會把詞拆開比對）
export const EXACT = true

const dateParts = d => {
  const [y, m, dd] = d.split('-'); return { iso: d, slash: `${y}/${m}/${dd}`, compact: `${y}${m}${dd}`, us: `${+m}/${+dd}/${y}` }
}

// 產生單一連結。s=月初、e=月底（YYYY-MM-DD，含）；Google 的 before: 不含當天，故以「次月 1 日」當上界。
export function buildUrl(p, kw, s, e, nextFirst) {
  if (p.url) {
    const S = dateParts(s), E = dateParts(e)
    return p.url.replaceAll('{kw}', encodeURIComponent(kw)).replaceAll('{start}', S.iso).replaceAll('{end}', E.iso)
      .replaceAll('{start_slash}', S.slash).replaceAll('{end_slash}', E.slash).replaceAll('{start_compact}', S.compact).replaceAll('{end_compact}', E.compact)
  }
  const term = EXACT ? `"${kw}"` : kw
  const q = `site:${p.site} ${term} after:${s} before:${nextFirst}`
  // tbs=cdr 是 Google 介面「自訂日期範圍」的參數，與 after:/before: 並用，雙重限定月份
  const S = dateParts(s), E = dateParts(e)
  return `https://www.google.com/search?q=${encodeURIComponent(q)}&tbs=${encodeURIComponent(`cdr:1,cd_min:${S.us},cd_max:${E.us}`)}&hl=zh-TW&gl=tw&num=100`
}
