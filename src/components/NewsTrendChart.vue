<script setup>
import { ref, reactive, computed, onMounted, watch } from 'vue'
import * as d3 from 'd3'
import { topics, sources, defaultSource, events } from '../data/news'
import { tip } from '../utils/tooltip'
import ChartLegend from './ChartLegend.vue'
const props = defineProps({ modelValue: { type: String, default: defaultSource } })
const emit = defineEmits(['update:modelValue'])
const el = ref(null)
const srcId = computed({ get: () => props.modelValue, set: v => emit('update:modelValue', v) })
const show = reactive({ a: true, b: true, c: true })
const src = computed(() => sources.find(s => s.id === srcId.value))
const legend = computed(() => [...topics.map(t => ({ k: t.k, c: t.c, t: t.n, off: !show[t.k] })), { c: 'var(--bs-secondary)', t: '虛線＝關鍵事件' }])
const fmt = v => Number.isInteger(v) ? v : v.toFixed(1)
function draw() {
  const svg = d3.select(el.value).html(''), S = src.value
  if (!S.series) return
  const W = 960, H = 330, m = { t: 30, r: 20, b: 30, l: 44 }
  const all = topics.map(t => ({ ...t, v: S.series[t.k] })), act = all.filter(s => show[s.k]), list = act.length ? act : all
  const x = d3.scalePoint().domain(d3.range(11)).range([m.l, W - m.r]).padding(.3)
  const y = d3.scaleLinear([0, (d3.max(list, s => d3.max(s.v)) || 1) * 1.1], [H - m.b, m.t])
  svg.append('g').attr('class', 'axis').attr('transform', `translate(0,${H - m.b})`).call(d3.axisBottom(x).tickFormat(i => (i + 1) + '月'))
  svg.append('g').attr('class', 'axis').attr('transform', `translate(${m.l},0)`).call(d3.axisLeft(y).ticks(5).tickSize(-(W - m.l - m.r))).selectAll('line').attr('stroke-opacity', .4)
  svg.append('text').attr('x', m.l).attr('y', 16).text(S.unit)
  events.forEach(([i, l]) => {
    svg.append('line').attr('x1', x(i)).attr('x2', x(i)).attr('y1', m.t).attr('y2', H - m.b).attr('stroke', 'var(--bs-secondary)').attr('stroke-dasharray', '3 3')
    svg.append('text').attr('x', x(i)).attr('y', m.t - 6).attr('text-anchor', i === 10 ? 'end' : 'middle').style('font-size', '10px').text(l)
  })
  act.forEach(s => {
    const p = svg.append('path').attr('d', d3.line().x((v, i) => x(i)).y(v => y(v)).curve(d3.curveMonotoneX)(s.v)).attr('fill', 'none').attr('stroke', s.c).attr('stroke-width', 2.5)
    const L = p.node().getTotalLength()
    p.attr('stroke-dasharray', L).attr('stroke-dashoffset', L).transition().duration(900).attr('stroke-dashoffset', 0)
    svg.selectAll('.d' + s.k).data(s.v).join('circle').attr('cx', (v, i) => x(i)).attr('cy', v => y(v)).attr('r', 4).attr('fill', s.c)
  })
  const evm = Object.fromEntries(events.map(e => [e[0], e[1]]))
  const guide = svg.append('line').attr('y1', m.t).attr('y2', H - m.b).attr('stroke', 'var(--bs-body-color)').attr('stroke-opacity', .35).style('display', 'none')
  const st = x.step()
  // Tooltip 色點：僅用於三個議題，與折線同色
  const dot = c => `<i style="display:inline-block;width:10px;height:10px;border-radius:50%;background:${c};margin-right:5px;box-shadow:0 0 0 1px var(--bs-body-bg);"></i>`
  // 各來源統一格式：議題一行（前有色點），底下縮排逐行列出分項（關鍵字／報紙／看板，無色點）；只有單一分項時不重複顯示
  const detail = (s, i) => {
    const es = Object.entries(S.detail?.[s.k] ?? {})
    return es.length > 1 ? es.map(([p, v]) => `<br>　　${p}：${fmt(v[i])}${S.suffix}`).join('') : ''
  }
  svg.selectAll('.ov').data(d3.range(11)).join('rect').attr('x', i => x(i) - st / 2).attr('y', m.t).attr('width', st).attr('height', H - m.t - m.b).attr('fill', 'transparent')
    .on('mousemove', (e, i) => {
      guide.attr('x1', x(i)).attr('x2', x(i)).style('display', null)
      let h = `<b>${i + 1}月・${S.label}</b>` + act.map(s => `<br>${dot(s.c)}<b>${s.n}</b>：${fmt(s.v[i])}${S.suffix}${detail(s, i)}`).join('')
      if (S.sumable) {
        const sum = d3.sum(act, s => s.v[i]), diff = i > 0 ? sum - d3.sum(act, s => s.v[i - 1]) : null
        h += `<br>合計：${fmt(sum)}${S.suffix}` + (diff === null ? '' : `（較上月 ${diff >= 0 ? '+' : ''}${fmt(diff)}）`)
      }
      tip(e, h + (evm[i] ? `<br>📌 ${evm[i]}` : ''))
    })
    .on('mouseleave', e => { guide.style('display', 'none'); tip(e, null) })
  // 事件標籤（虛線上方文字）的 Tooltip：新聞大綱
  const evTip = (e, ev) => tip(e, `<b>📌 ${ev[1]}</b><br>` + ev[2].map(t => `• ${t}`).join('<br>') + `<br><span style="opacity:.7">來源：${ev[3]}</span>`)
  events.forEach(ev => {
    const i = ev[0], z = i === 10 ? [x(i) - st, 0, st, m.t] : [x(i) - st / 2, 0, st, m.t]
    svg.append('rect').attr('x', z[0]).attr('y', z[1]).attr('width', z[2]).attr('height', z[3]).attr('fill', 'transparent').style('cursor', 'help')
      .on('mousemove', e => { guide.style('display', 'none'); evTip(e, ev) }).on('mouseleave', e => tip(e, null))
  })
}
onMounted(draw); watch(srcId, draw); watch(show, draw)
</script>
<template>
  <section id="news" class="card mb-3"><div class="card-body">
    <h2 class="h5">① 社福新聞報導量：選戰升溫，補助議題聲量攀升</h2>
    <div class="d-flex flex-wrap align-items-center gap-2 mb-2">
      <span class="small text-secondary">資料來源</span>
      <div class="btn-group btn-group-sm">
        <button v-for="s in sources" :key="s.id" class="btn" :class="srcId === s.id ? 'btn-dark' : 'btn-outline-secondary'" @click="srcId = s.id">
          {{ s.label }}<span v-if="!s.series" class="ms-1 opacity-50">（尚無資料）</span>
        </button>
      </div>
    </div>
    <div v-if="!src.series" class="alert alert-info small">此資料來源尚未匯入資料。{{ src.hint }}</div>
    <div v-else-if="src.id === 'sample'" class="alert alert-warning py-1 px-2 small">⚠️ 這是示意資料，並非實際統計；請改用其他資料來源。</div>
    <div v-show="src.series">
      <ChartLegend :items="legend" @toggle="k => (show[k] = !show[k])" />
      <svg ref="el" viewBox="0 0 960 330"></svg>
      <p class="small text-secondary mb-0">
        <template v-if="src.note">{{ src.note }}。</template>
      </p>
    </div>
  </div></section>
</template>
