<script setup>
import { computed } from 'vue'
import * as d3 from 'd3'
import { counties as D } from '../data/counties'
import { topics, sources, defaultSource } from '../data/news'
import { tip } from '../utils/tooltip'
const props = defineProps({ sourceId: String })
// 第一張卡隨圖①選取的資料來源連動
const news1 = computed(() => {
  const src = sources.find(s => s.id === props.sourceId) ?? sources.find(s => s.id === defaultSource)
  if (!src.series) return { v: '—', l: `${src.short}：尚無資料`, tip: `<b>${src.label}</b><br>此資料來源尚未匯入資料。${src.hint ?? ''}` }
  const monthSum = i => d3.sum(topics, t => src.series[t.k][i])
  if (src.sumable) return {
    v: d3.sum(d3.range(11), monthSum).toLocaleString(), l: `1–11 月三大議題累計報導${src.id === 'sample' ? '則數（示意）' : '篇數（' + src.short + '）'}`,
    tip: `<b>累計報導量</b><br>把「住＋育＋補」「敬老卡」「健保補助」三大議題 1–11 月的每月數值全部加總。<br>目前資料來源：${src.label}，會隨圖①的資料來源切換。` }
  const peak = d3.maxIndex(d3.range(11), monthSum) + 1
  return { v: peak + ' 月', l: `三大議題搜尋熱度高峰月（${src.short}）`,
    tip: `<b>搜尋熱度高峰月</b><br>Google Trends 是相對熱度指數，不能直接相加成「則數」，所以改顯示三大議題合計熱度最高的月份。<br>目前資料來源：${src.label}，會隨圖①的資料來源切換。` }
})
const hiNames = D.filter(d => d.hi).map(d => d.n)
const mx = d3.mean(D, d => d.r65), my = d3.mean(D, d => d.per)
const r = d3.sum(D, d => (d.r65 - mx) * (d.per - my)) / Math.sqrt(d3.sum(D, d => (d.r65 - mx) ** 2) * d3.sum(D, d => (d.per - my) ** 2))
const corr = r.toFixed(2)
const strength = Math.abs(r) < 0.2 ? '非常接近 0，代表這些縣市裡老化程度和補助金額看不出直線關係' : Math.abs(r) < 0.5 ? '屬於弱相關' : '屬於明顯相關'
const fixed = [
  { v: hiNames.length + ' 縣市', l: '已推行長者健保費全額補助',
    tip: `<b>健保全額補助縣市數</b><br>由縣市政府替 65 歲以上長者代繳健保自付保費的縣市。<br>目前為：${hiNames.join('、')}。<br>資料依新聞整理，嘉義市預計 10 月起試辦、雲林預計 2027 年上路，請以各縣市公告為準。` },
  { v: '826 元', l: '2026 第六類保險對象每月自付保費',
    tip: '<b>每月 826 元</b><br>2026 年第六類保險對象每月自付的健保保費，也就是上述縣市替長者代繳的金額。<br>換算成每位長者每年約 9,912 元，用於計算圖②③的「每位長者年補助」。' },
  { v: 'r = ' + corr, l: '老年人口比 vs 每位長者年補助',
    tip: `<b>皮爾森相關係數 r</b><br>衡量兩個數字是否一起升降，範圍 -1 到 +1：<br>• 接近 +1：老化越嚴重，補助越高<br>• 接近 0：沒有直線關係<br>• 接近 -1：老化越嚴重，補助反而越低<br>比較對象：X＝65+ 人口占比，Y＝每位長者年補助（對應圖②）。<br>目前 r = ${corr}，${strength}。` }
]
const items = computed(() => [news1.value, ...fixed])
</script>
<template>
  <div class="row g-3 mb-3">
    <div v-for="i in items" :key="i.l" class="col-6 col-lg-3">
      <div class="card h-100 kpi" style="cursor:help" @mousemove="tip($event, i.tip)" @mouseleave="tip($event, null)">
        <div class="card-body"><b class="d-block">{{ i.v }}</b><span class="small text-secondary">{{ i.l }}</span></div>
      </div>
    </div>
  </div>
</template>
