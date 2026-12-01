<script setup>
import { ref, onMounted, watch } from 'vue'
import * as d3 from 'd3'
import { counties as D } from '../data/counties'
import { metrics as M, col, groupLegend } from '../data/metrics'
import { tip } from '../utils/tooltip'
import ChartLegend from './ChartLegend.vue'
// data：要顯示的縣市（預設全部）；embedded：嵌入彈窗時不包卡片、不顯示標題
const props = defineProps({ modelValue: String, data: Array, embedded: Boolean })
const emit = defineEmits(['update:modelValue'])
const el = ref(null), metric = ref('r65')
function draw() {
  const f = M[metric.value].f
  const data = [...(props.data ?? D)].sort((a, b) => f(b) - f(a))
  const W = 960, H = Math.max(90, data.length * 21 + 12), m = { t: 6, r: 60, b: 6, l: 60 } // 每列約 21px，縣市少時圖自動變矮
  const svg = d3.select(el.value).html('').attr('viewBox', `0 0 ${W} ${H}`)
  const y = d3.scaleBand(data.map(d => d.n), [m.t, H - m.b]).padding(.2), x = d3.scaleLinear([0, d3.max(data, f) || 1], [0, W - m.l - m.r])
  const g = svg.selectAll('g').data(data, d => d.n).join('g').attr('transform', d => `translate(${m.l},${y(d.n)})`).style('cursor', 'pointer')
    .on('click', (e, d) => emit('update:modelValue', d.n))
    .on('mousemove', (e, d) => tip(e, `<b>${d.n}</b>（${d.hi ? '健保全額補助縣市' : d.six ? '六都' : '其他縣市'}）<br>${M[metric.value].n}：${f(d).toLocaleString(undefined, { maximumFractionDigits: 1 })}<br>排名：第 ${data.indexOf(d) + 1} / ${data.length}<br>65+：${d.r65}%　0–14：${d.r14}%<br>每位長者年補助：${d.per.toLocaleString()} 元`))
    .on('mouseleave', e => tip(e, null))
  g.append('text').attr('x', -6).attr('y', y.bandwidth() / 2 + 4).attr('text-anchor', 'end').text(d => d.n)
  g.append('rect').attr('height', y.bandwidth()).attr('fill', col).attr('class', 'bar').attr('rx', 3).attr('width', 0).transition().duration(600).attr('width', d => x(f(d)))
  g.append('text').attr('x', d => x(f(d)) + 5).attr('y', y.bandwidth() / 2 + 4).text(d => { const v = f(d); return v >= 100 ? Math.round(v).toLocaleString() : v.toFixed(1) })
}
// 只更新被選取縣市的高亮，不重畫整張圖（避免重播動畫）
function highlight() {
  d3.select(el.value).selectAll('rect.bar')
    .attr('fill-opacity', d => d.n === props.modelValue ? 1 : .75)
    .attr('stroke', d => d.n === props.modelValue ? 'var(--bs-body-color)' : 'none').attr('stroke-width', 1.5)
}
const drawAll = () => { draw(); highlight() }
onMounted(drawAll); watch(metric, drawAll); watch(() => props.data, drawAll); watch(() => props.modelValue, highlight)
</script>
<template>
  <section :id="embedded ? null : 'rank'" :class="embedded ? '' : 'card mb-3'"><div :class="embedded ? '' : 'card-body'">
    <h2 v-if="!embedded" class="h5">③ 各縣市排行</h2>
    <select v-model="metric" class="form-select form-select-sm w-auto mb-2"><option v-for="(m, k) in M" :key="k" :value="k">{{ m.n }}</option></select>
    <ChartLegend :items="groupLegend" />
    <svg class="svgRankChart" ref="el" viewBox="0 0 960 470"></svg>
  </div></section>
</template>
