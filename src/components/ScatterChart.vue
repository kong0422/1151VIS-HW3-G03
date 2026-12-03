<script setup>
import { ref, computed, onMounted, onBeforeUnmount, watch } from 'vue'
import * as d3 from 'd3'
import { counties as D, HI_PREMIUM } from '../data/counties'
import { col, groupLegend } from '../data/metrics'
import { tip } from '../utils/tooltip'
import ChartLegend from './ChartLegend.vue'
import RankChart from './RankChart.vue'
const props = defineProps({ modelValue: String })
const emit = defineEmits(['update:modelValue'])
const el = ref(null), grp = ref('all')
const legend = [...groupLegend, { c: 'transparent', border: '2px solid var(--bs-body-color)', t: '已選取縣市' }, { c: 'transparent', t: '圓大小＝總人口' }]
const cur = computed(() => D.find(d => d.n === props.modelValue))
const fmt = n => Math.round(n).toLocaleString()
const cards = computed(() => {
  const c = cur.value
  if (!c) return []
  const n65 = c.pop * c.r65 / 100, n14 = c.pop * c.r14 / 100
  const parts = []
  if (c.card) parts.push(`敬老卡：每月 ${c.card / 12} 點 × 12 個月 = ${fmt(c.card)} 元`)
  if (c.hi) parts.push(`健保全額補助：每月 ${HI_PREMIUM} 元 × 12 個月 = ${fmt(HI_PREMIUM * 12)} 元`)
  if (!parts.length) parts.push('本專案沒有可計入的定額補助，故為 0 元')
  return [
    [c.n, c.hi ? '健保全額補助縣市' : '未全額補助', `<b>${c.n}</b><br>是否為「長者健保費全額補助」縣市：由縣市政府替 65 歲以上長者代繳健保自付保費。${c.memo ? '<br>※ ' + c.memo : ''}`],
    [c.r65 + '%', '65+ 人口占比', `<b>65 歲以上人口</b><br>約 ${fmt(n65 * 1e4)} 人（${n65.toFixed(1)} 萬人）<br>計算：總人口 ${c.pop} 萬 × ${c.r65}% ≈ ${n65.toFixed(1)} 萬人`],
    [c.r14 + '%', '0–14 歲占比', `<b>0–14 歲人口</b><br>約 ${fmt(n14 * 1e4)} 人（${n14.toFixed(1)} 萬人）<br>計算：總人口 ${c.pop} 萬 × ${c.r14}% ≈ ${n14.toFixed(1)} 萬人`],
    [c.idx.toFixed(0), '老化指數', `<b>老化指數</b><br>＝ 65 歲以上人口占比 ÷ 0–14 歲人口占比 × 100<br>＝ ${c.r65} ÷ ${c.r14} × 100 ≈ ${c.idx.toFixed(1)}<br>數字越大，代表每 100 位幼年人口對應的長者越多。`],
    [c.per.toLocaleString() + ' 元', '每位長者年補助', `<b>每位長者年補助</b><br>＝ 敬老卡年額度 ＋ 健保全額補助<br>${parts.join('<br>')}<br>合計 ${fmt(c.per)} 元`],
    [c.tot.toFixed(1) + ' 億', '估算年補助總額', `<b>估算年補助總額</b><br>＝ 65+ 人口 × 每位長者年補助<br>＝ ${n65.toFixed(1)} 萬人 × ${fmt(c.per)} 元 ≈ ${c.tot.toFixed(1)} 億元<br>為粗估值，假設所有長者都符合資格並領取`]
  ]
})
// 框選（brush）：選到的縣市會彈出排行圖
const brushed = ref([]), showModal = ref(false)
const brushedData = computed(() => D.filter(d => brushed.value.includes(d.n)))
let brushFn = null
function clearBrush() {
  brushed.value = []; showModal.value = false
  if (brushFn && el.value) d3.select(el.value).select('g.brush').call(brushFn.move, null)
}
const onKey = e => { if (e.key === 'Escape') showModal.value = false }
function draw() {
  const W = 960, H = 400, m = { t: 20, r: 30, b: 44, l: 56 }, svg = d3.select(el.value).html('')
  const data = D.filter(d => grp.value === 'all' || (grp.value === 'six' && d.six) || (grp.value === 'hi' && d.hi))
  const x = d3.scaleLinear([14, 26], [m.l, W - m.r]), y = d3.scaleLinear([-300, 13000], [H - m.b, m.t]), r = d3.scaleSqrt([0, 400], [3, 30])
  svg.append('g').attr('class', 'axis').attr('transform', `translate(0,${H - m.b})`).call(d3.axisBottom(x).ticks(7).tickFormat(d => d + '%'))
  svg.append('g').attr('class', 'axis').attr('transform', `translate(${m.l},0)`).call(d3.axisLeft(y).ticks(6).tickSize(-(W - m.l - m.r))).selectAll('line').attr('stroke-opacity', .4)
  svg.append('text').attr('x', W / 2).attr('y', H - 6).attr('text-anchor', 'middle').text('65 歲以上人口占比')
  svg.append('text').attr('transform', `translate(14,${H / 2}) rotate(-90)`).attr('text-anchor', 'middle').text('每位長者年補助（元）')
  // 框選層放在圓點下方，圓點的點擊與 Tooltip 不受影響
  brushed.value = []; showModal.value = false
  brushFn = d3.brush().extent([[m.l, m.t], [W - m.r, H - m.b]]).on('end', ev => {
    if (!ev.selection) { brushed.value = []; return }
    const [[x0, y0], [x1, y1]] = ev.selection
    brushed.value = data.filter(d => x(d.r65) >= x0 && x(d.r65) <= x1 && y(d.per) >= y0 && y(d.per) <= y1).map(d => d.n)
    if (ev.sourceEvent && brushed.value.length) showModal.value = true // 只在使用者親手框選時彈出
  })
  svg.append('g').attr('class', 'brush').call(brushFn)
  const g = svg.selectAll('g.p').data(data, d => d.n).join('g').attr('class', 'p').attr('transform', d => `translate(${x(d.r65)},${y(d.per)})`).style('cursor', 'pointer')
    .on('click', (e, d) => emit('update:modelValue', d.n))
    .on('mousemove', (e, d) => tip(e, `<i style="display:inline-block;width:10px;height:10px;border-radius:50%;background:${col(d)};margin-right:5px;box-shadow:0 0 0 1px var(--bs-body-bg);"></i><b>${d.n}</b>（${d.hi ? '健保全額補助縣市' : d.six ? '六都' : '其他縣市'}）<br>65+：${d.r65}%　0–14：${d.r14}%<br>人口 ${d.pop} 萬<br>每位長者年補助 ${d.per.toLocaleString()} 元${d.memo ? '<br>※ ' + d.memo : ''}`))
    .on('mouseleave', e => tip(e, null))
  g.append('circle').attr('r', 0).attr('fill', col).attr('class', 'dot').attr('fill-opacity', .65).attr('stroke-width', 2).transition().duration(600).attr('r', d => r(d.pop))
  g.append('text').attr('class', 'lbl').attr('x', d => r(d.pop) + 3).attr('y', 4).text(d => d.n)
}
// 只更新被選取縣市的外框與標籤，不重畫整張圖
function highlight() {
  const svg = d3.select(el.value)
  svg.selectAll('circle.dot').attr('stroke', d => d.n === props.modelValue ? 'var(--bs-body-color)' : 'none')
  const has = brushed.value.length > 0
  svg.selectAll('circle.dot').attr('fill-opacity', d => !has || brushed.value.includes(d.n) ? .65 : .15)
  svg.selectAll('text.lbl').style('display', d => (d.six || d.hi || d.n === props.modelValue) ? null : 'none')
}
const drawAll = () => { draw(); highlight() }
onMounted(() => { drawAll(); window.addEventListener('keydown', onKey) })
onBeforeUnmount(() => window.removeEventListener('keydown', onKey))
watch(grp, drawAll); watch(() => props.modelValue, highlight); watch(brushed, highlight)
</script>
<template>
  <section id="structure" class="card mb-3"><div class="card-body">
    <h2 class="h5">② 人口結構 × 補助力度：老化越嚴重，補助就越大方嗎？</h2>
    <select v-model="grp" class="form-select form-select-sm w-auto mb-2">
      <option value="all">全部縣市</option><option value="six">只看六都</option><option value="hi">只看健保全額補助</option>
    </select>
    <ChartLegend :items="legend" />
    <div v-if="brushed.length" class="d-flex flex-wrap align-items-center gap-2 mb-2 small">
      <span>已框選 <b>{{ brushed.length }}</b> 個縣市</span>
      <button class="btn btn-sm btn-outline-primary" @click="showModal = true">查看框選縣市排行</button>
      <button class="btn btn-sm btn-outline-secondary" @click="clearBrush">清除框選</button>
    </div>
    <div class="row g-3 align-items-start">
      <div class="col-12 col-lg-8">
        <svg ref="el" viewBox="0 0 960 400"></svg>
        <p class="small text-secondary mb-0">X：65 歲以上人口占比；Y：每位長者年補助（敬老卡額度＋健保全額補助 826×12）。點擊圓點可查看縣市明細；在空白處拖曳可框選縣市，框選後會彈出排行圖。</p>
      </div>
      <div v-if="cur" class="col-12 col-lg-4">
        <h3 class="h6 text-secondary mb-2">縣市明細</h3>
        <div class="row row-cols-2 g-2">
          <div class="col" v-for="c in cards" :key="c[1]">
            <div class="bg-body-tertiary rounded p-2 h-100" style="cursor:help" @mousemove="tip($event, c[2])" @mouseleave="tip($event, null)"><b class="d-block">{{ c[0] }}</b><small class="text-secondary">{{ c[1] }}</small></div>
          </div>
        </div>
        <p v-if="cur.memo" class="small text-warning-emphasis mt-2 mb-0">※ {{ cur.n }}：{{ cur.memo }}</p>
      </div>
    </div>
  </div></section>
  <Teleport to="body">
    <template v-if="showModal && brushedData.length">
      <div class="modal d-block" tabindex="-1" role="dialog" aria-modal="true" @click.self="showModal = false">
        <div class="modal-dialog modal-lg modal-dialog-centered modal-dialog-scrollable">
          <div class="modal-content">
            <div class="modal-header">
              <h2 class="modal-title h6 mb-0">③ 框選縣市排行（{{ brushedData.length }} 個縣市）</h2>
              <button type="button" class="btn-close" aria-label="關閉" @click="showModal = false"></button>
            </div>
            <div class="modal-body">
              <RankChart :model-value="modelValue" @update:model-value="v => emit('update:modelValue', v)" :data="brushedData" embedded />
            </div>
          </div>
        </div>
      </div>
      <div class="modal-backdrop show"></div>
    </template>
  </Teleport>
</template>
