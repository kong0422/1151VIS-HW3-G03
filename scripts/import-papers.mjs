// 匯入「各報站內搜尋」篇數：npm run import:papers -- data/papers-template.csv
// 讀 paper、topic、keyword、month、count 欄；count 空白的列略過；可分批匯入（與既有資料合併）。
// 議題有多個關鍵字時，各報該議題的月數值 = 各關鍵字篇數的合計（未填的關鍵字以 0 計）。
import { readFileSync, writeFileSync } from 'node:fs'
import { TOPICS, MONTHS, sum, r1 } from './topics.mjs'
const file = process.argv[2]
if (!file) { console.error('請指定 CSV：npm run import:papers -- data/papers-template.csv'); process.exit(1) }
const FILE = new URL('../src/data/news.json', import.meta.url)
const data = JSON.parse(readFileSync(FILE, 'utf8'))
const lines = readFileSync(file, 'utf8').replace(/^\uFEFF/, '').trim().split(/\r?\n/)
const head = lines[0].split(',').map(h => h.trim())
const col = h => { const i = head.indexOf(h); if (i < 0) { console.error(`CSV 缺少欄位：${h}`); process.exit(1) } return i }
const [iP, iT, iK, iM, iC] = ['paper', 'topic', 'keyword', 'month', 'count'].map(col)
const raw = data.sources.papers.raw ?? {} // raw[topic][paper][keyword] = 月陣列
let n = 0, bad = 0
for (const l of lines.slice(1)) {
  const c = l.split(',').map(x => x.trim())
  const [paper, k, kw, m, v] = [c[iP], c[iT], c[iK], +c[iM], c[iC]]
  if (v === '' || v === undefined) continue
  const num = +String(v).replace(/,/g, '')
  if (!TOPICS[k] || !TOPICS[k].includes(kw) || !(m >= 1 && m <= MONTHS) || !Number.isFinite(num)) { bad++; console.warn('略過無效列：', l.slice(0, 60)); continue }
  ;(((raw[k] ??= {})[paper] ??= {})[kw] ??= Array(MONTHS).fill(0))[m - 1] = num; n++
}
const detail = {}, series = {}
for (const k of Object.keys(TOPICS)) {
  series[k] = Array(MONTHS).fill(0); detail[k] = {}
  for (const [paper, byKw] of Object.entries(raw[k] ?? {})) {
    detail[k][paper] = Array.from({ length: MONTHS }, (_, m) => r1(sum(TOPICS[k].map(kw => byKw[kw]?.[m] ?? 0))))
    detail[k][paper].forEach((v, m) => (series[k][m] = r1(series[k][m] + v)))
  }
}
const papers = [...new Set(Object.values(detail).flatMap(d => Object.keys(d)))]
data.sources.papers = { series, detail, raw, updated: new Date().toISOString(),
  note: `報紙：${papers.join('、')}；各報站內搜尋結果篇數加總（議題有多個關鍵字者合計，同時含多個關鍵字的文章會重複計算；未填以 0 計）` }
writeFileSync(FILE, JSON.stringify(data, null, 1))
console.log(`已匯入 ${n} 筆（略過無效 ${bad} 筆）；涵蓋報紙：${papers.join('、')}`)
