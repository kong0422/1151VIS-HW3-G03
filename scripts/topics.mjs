// 議題與關鍵字設定（Google Trends、各報站內搜尋、PTT 共用，口徑一致）
// 一個議題有多個關鍵字時：Google Trends 取各關鍵字「平均」（相對熱度指數，合計會超過 100 且與其他議題差距過大）；
// 各報站內搜尋、PTT 為篇數，取各關鍵字「合計」。「住育補」在 Google Trends 查無資料，故以下列 6 個詞代表。
export const LABELS = { a: '住＋育＋補', b: '敬老卡', c: '健保補助' }
export const TOPICS = {
  a: ['婚育宅', '租金補貼', '住宅補貼', '育兒補助', '生育補助', '育兒津貼'],
  b: ['敬老卡'],
  c: ['健保補助']
}
export const YEAR = 2026
export const MONTHS = 11 // 1–11 月
export const sum = arr => arr.reduce((s, v) => s + v, 0)
export const mean = arr => sum(arr) / arr.length
export const r1 = v => Math.round(v * 10) / 10
