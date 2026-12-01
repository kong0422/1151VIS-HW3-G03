export const metrics = {
  r65: { n: '老年人口比（%）', f: d => d.r65 },
  r14: { n: '幼年人口比 0–14 歲（%）', f: d => d.r14 },
  idx: { n: '老化指數（65+ ÷ 0–14 ×100）', f: d => d.idx },
  per: { n: '每位長者年補助（元）', f: d => d.per },
  tot: { n: '估算年補助總額（億元）', f: d => d.tot }
}
export const col = d => d.hi ? 'var(--bs-warning)' : d.six ? 'var(--bs-primary)' : 'var(--bs-secondary)'
export const groupLegend = [
  { c: 'var(--bs-primary)', t: '六都' }, { c: 'var(--bs-warning)', t: '健保全額補助縣市' }, { c: 'var(--bs-secondary)', t: '其他' }
]
