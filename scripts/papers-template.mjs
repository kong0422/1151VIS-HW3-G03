// 產生「各報站內搜尋」填表範本：data/papers-template.csv
// 用法：npm run papers:template  →  用試算表開啟，逐列點 url（預設為 Google：site:網域 關鍵字 + 該月日期區間），
//       把該月結果篇數填入 count 欄，再執行 npm run import:papers -- data/papers-template.csv
import { writeFileSync } from 'node:fs'
import { TOPICS, YEAR, MONTHS } from './topics.mjs'
import { PAPERS, buildUrl } from './papers.mjs'
const pad = n => String(n).padStart(2, '0')
const rows = [['paper', 'topic', 'keyword', 'month', 'count', 'url']]
for (const p of PAPERS) {
  if (!p.site && !p.url) { console.error(`「${p.name}」需要 site 或 url`); process.exit(1) }
  let first = true
  for (const [k, kws] of Object.entries(TOPICS)) for (const kw of kws) for (let m = 1; m <= MONTHS; m++) {
    const last = new Date(YEAR, m, 0).getDate()
    const nextFirst = m === 12 ? `${YEAR + 1}-01-01` : `${YEAR}-${pad(m + 1)}-01`
    const url = buildUrl(p, kw, `${YEAR}-${pad(m)}-01`, `${YEAR}-${pad(m)}-${last}`, nextFirst)
    if (first) { console.log(`[${p.name}] 範例連結（請先在瀏覽器確認結果與日期正確）：\n  ${url}`); first = false }
    rows.push([p.name, k, kw, m, '', url]) // 網址已 URL 編碼，不含逗號
  }
}
writeFileSync(new URL('../data/papers-template.csv', import.meta.url), '﻿' + rows.map(r => r.join(',')).join('\n'))
console.log(`已產生 data/papers-template.csv（${rows.length - 1} 列，${PAPERS.length} 個新聞網）。填完 count 欄後執行：npm run import:papers -- data/papers-template.csv`)
