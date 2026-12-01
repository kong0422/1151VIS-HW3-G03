// 以 Google Trends 取得 2026/1–11 月「搜尋熱度」，寫入 src/data/news.json 的 sources.trends
// 用法：npm run fetch:trends               預設：以錨點關鍵字（敬老卡）分批查詢並換算到同一尺度，再依議題取平均（議題內多個關鍵字）
//       npm run fetch:trends -- --separate 各關鍵字單獨查詢（各自 0–100，平均時各詞權重相同，不代表真實量級，僅供參考）
// 說明：Google Trends 單次最多 5 個關鍵字，而本專案有 8 個。每批都帶入同一個錨點詞，
//       用錨點在各批的總量比值換算，使所有關鍵字落在同一尺度。數值是相對熱度，不是新聞則數。
// 注意：使用非官方套件 google-trends-api；Google 可能限流（429），腳本會等待後重試。
import googleTrends from 'google-trends-api'
import { readFileSync, writeFileSync } from 'node:fs'
import { TOPICS, LABELS, YEAR, MONTHS, sum, mean, r1 } from './topics.mjs'

const FILE = new URL('../src/data/news.json', import.meta.url)
const MAX_TRY = 5
const sleep = ms => new Promise(r => setTimeout(r, ms))
const separate = process.argv.includes('--separate')
const keys = Object.keys(TOPICS)
const num = v => Number(String(v).replace('<', '')) || 0

async function query(keywords) {
  for (let n = 1; n <= MAX_TRY; n++) {
    try {
      const txt = await googleTrends.interestOverTime({
        keyword: keywords, startTime: new Date(`${YEAR}-01-01`), endTime: new Date(`${YEAR}-11-30`),
        geo: 'TW', hl: 'zh-TW', timezone: -480
      })
      if (String(txt).trim().startsWith('<')) throw new Error('被 Google 擋下（回傳 HTML，多半是 429 限流）')
      return JSON.parse(txt).default.timelineData
    } catch (e) {
      console.warn(`第 ${n}/${MAX_TRY} 次失敗：${e.message}`)
      if (n === MAX_TRY) throw new Error('仍然失敗。請等幾分鐘或換網路後再試；也可改在 trends.google.com.tw 手動下載 CSV 後整理成月資料')
      await sleep(20000 * n)
    }
  }
}
// 週資料 → 月平均（以週起始日在台灣時區所屬月份計）
function monthly(points, idx) {
  const s = Array(MONTHS).fill(0), c = Array(MONTHS).fill(0)
  for (const p of points) {
    const d = new Date(+p.time * 1000 + 8 * 3600e3), m = d.getUTCMonth()
    if (d.getUTCFullYear() !== YEAR || m >= MONTHS) continue
    s[m] += num(p.value[idx]); c[m]++
  }
  return s.map((v, i) => c[i] ? r1(v / c[i]) : 0)
}

const flat = keys.flatMap(k => TOPICS[k].map(kw => ({ k, kw })))
const kwSeries = new Map()
if (separate) {
  for (const [i, f] of flat.entries()) {
    kwSeries.set(f.kw, monthly(await query([f.kw]), 0)); console.log(f.kw, kwSeries.get(f.kw))
    if (i < flat.length - 1) await sleep(15000)
  }
} else {
  const ANCHOR = TOPICS.b[0]
  const others = flat.filter(f => f.kw !== ANCHOR)
  const batches = []
  for (let i = 0; i < others.length; i += 4) batches.push(others.slice(i, i + 4)) // 錨點 + 4 詞 = 5
  let base = 0
  for (const [bi, b] of batches.entries()) {
    const pts = await query([ANCHOR, ...b.map(f => f.kw)])
    const aTotal = sum(pts.map(p => num(p.value[0])))
    if (bi === 0) { base = aTotal; kwSeries.set(ANCHOR, monthly(pts, 0)) }
    let scale = 1
    if (bi > 0) {
      if (aTotal && base) scale = base / aTotal
      else console.warn(`⚠️ 第 ${bi + 1} 批的錨點「${ANCHOR}」總量為 0，無法換算，該批以原值計（尺度可能不一致）`)
    }
    b.forEach((f, i) => { kwSeries.set(f.kw, monthly(pts, i + 1).map(v => r1(v * scale))); console.log(f.kw, kwSeries.get(f.kw).join(' ')) })
    if (bi < batches.length - 1) await sleep(15000)
  }
}
const series = {}
for (const k of keys) {
  series[k] = Array.from({ length: MONTHS }, (_, m) => r1(mean(TOPICS[k].map(kw => kwSeries.get(kw)?.[m] ?? 0))))
  if (series[k].every(v => v === 0)) console.warn(`⚠️ 「${LABELS[k]}」（${TOPICS[k].join('、')}）全年皆為 0：搜尋量過低，請換更常被搜尋的關鍵字（scripts/topics.mjs）。`)
}
// 各議題底下每個關鍵字的月數值（已換算至同一尺度），供圖①的 Tooltip 顯示
const detail = {}
for (const k of keys) detail[k] = Object.fromEntries(TOPICS[k].map(kw => [kw, kwSeries.get(kw) ?? Array(MONTHS).fill(0)]))
const data = JSON.parse(readFileSync(FILE, 'utf8'))
data.sources.trends = { series, detail, updated: new Date().toISOString(),
  note: `${keys.map(k => `「${LABELS[k]}」＝${TOPICS[k].map(x => `「${x}」`).join('、')}${TOPICS[k].length > 1 ? '平均' : ''}`).join('；')}；地區：台灣；週資料取月平均；${separate ? '各關鍵字單獨正規化（0–100）後平均' : '以「' + TOPICS.b[0] + '」為錨點換算至同一尺度'}` }
writeFileSync(FILE, JSON.stringify(data, null, 1))
console.log('已寫入 sources.trends')
