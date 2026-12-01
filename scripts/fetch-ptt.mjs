// 統計 PTT 各看板 2026/1–11 月「標題含關鍵字」的每月發文篇數，寫入 src/data/news.json 的 sources.ptt
// 用法：npm run fetch:ptt
// 說明：pttweb.cc 的搜尋由前端 JS 產生、僅能搜標題且無日期條件，不適合抓取；
//       pttweb.cc 與 PTT 官方網址路徑對應，這裡改用 PTT 官方 www.ptt.cc 看板搜尋（靜態 HTML，結果由新到舊），
//       並用文章網址 M.<時間戳>.A.XXX 的時間戳判定月份（台灣時區）。
// 注意：請先確認 PTT 的使用規範，並維持低頻率請求。計數為「標題含關鍵字的發文」（含 Re: 回文），不含推文。
import { readFileSync, writeFileSync } from 'node:fs'
import { TOPICS, LABELS, YEAR, MONTHS, sum, r1 } from './topics.mjs'
import { BOARDS, DELAY_MS } from './ptt.mjs'

const FILE = new URL('../src/data/news.json', import.meta.url)
const START = Date.UTC(YEAR, 0, 1) / 1000 - 8 * 3600        // 台灣 1/1 00:00
const END = Date.UTC(YEAR, MONTHS, 1) / 1000 - 8 * 3600     // 12/1 00:00（不含）
const MAX_PAGES = 300
const sleep = ms => new Promise(r => setTimeout(r, ms))

const parsePage = html => [...html.matchAll(/href="\/bbs\/[^"\/]+\/M\.(\d+)\.A\.[0-9A-F]+\.html"/g)].map(m => +m[1])

async function getPage(board, kw, page) {
  const url = `https://www.ptt.cc/bbs/${board}/search?page=${page}&q=${encodeURIComponent(kw)}`
  for (let n = 1; n <= 4; n++) {
    try {
      const res = await fetch(url, { headers: { Cookie: 'over18=1', 'User-Agent': 'Mozilla/5.0 (aging-dashboard research; low-rate)' } })
      if (res.status === 404) return null // 沒有更多頁或看板不存在
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      return await res.text()
    } catch (e) {
      if (n === 4) throw new Error(`${board}「${kw}」第 ${page} 頁失敗：${e.message}`)
      await sleep(5000 * n)
    }
  }
}

async function countBoardKeyword(board, kw) {
  const counts = Array(MONTHS).fill(0)
  for (let page = 1; page <= MAX_PAGES; page++) {
    const html = await getPage(board, kw, page)
    const ts = html ? parsePage(html) : []
    if (!ts.length) break
    for (const t of ts) if (t >= START && t < END) counts[new Date((t + 8 * 3600) * 1000).getUTCMonth()]++
    if (Math.min(...ts) < START) break // 結果由新到舊，已翻到去年
    await sleep(DELAY_MS)
  }
  return counts
}

const raw = {}   // raw[topic][board][keyword] = 月陣列
const failed = []
for (const board of BOARDS) {
  for (const [k, kws] of Object.entries(TOPICS)) for (const kw of kws) {
    try {
      const c = await countBoardKeyword(board, kw)
      ;((raw[k] ??= {})[board] ??= {})[kw] = c
      console.log(`${board} / ${kw}：`, c.join(' '))
    } catch (e) { console.error(e.message); if (!failed.includes(board)) failed.push(board) }
    await sleep(DELAY_MS)
  }
}
const detail = {}, series = {}
for (const k of Object.keys(TOPICS)) {
  series[k] = Array(MONTHS).fill(0); detail[k] = {}
  for (const [board, byKw] of Object.entries(raw[k] ?? {})) {
    detail[k][board] = Array.from({ length: MONTHS }, (_, m) => r1(sum(TOPICS[k].map(kw => byKw[kw]?.[m] ?? 0))))
    detail[k][board].forEach((v, m) => (series[k][m] = r1(series[k][m] + v)))
  }
}
const ok = BOARDS.filter(b => !failed.includes(b))
if (!ok.length) { console.error('所有看板都失敗，未寫入'); process.exit(1) }
const data = JSON.parse(readFileSync(FILE, 'utf8'))
data.sources.ptt = { series, detail, raw, updated: new Date().toISOString(),
  note: `PTT 看板：${ok.join('、')}；標題含關鍵字的發文篇數（含 Re: 回文，不含推文；議題有多個關鍵字者合計，標題同時含多個關鍵字會重複計算）${failed.length ? `；失敗看板未計入：${failed.join('、')}` : ''}` }
writeFileSync(FILE, JSON.stringify(data, null, 1))
console.log('已寫入 sources.ptt')
