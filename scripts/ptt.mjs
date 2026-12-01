// PTT 設定：要統計的看板與請求間隔
// 看板英文名稱請到 pttweb.cc 的「看板名稱查詢」確認；增減看板直接改這裡。
export const BOARDS = ['Gossiping', 'HatePolitics', 'home-sale', 'tax']
export const DELAY_MS = +process.env.DELAY_MS || 1500 // 請求間隔，請勿調太低
