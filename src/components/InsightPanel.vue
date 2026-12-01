<script setup>
import { counties as D } from '../data/counties'
const top5 = [...D].sort((a, b) => b.r65 - a.r65).slice(0, 5).map(d => d.n).join('、')
const low14 = [...D].sort((a, b) => a.r14 - b.r14).slice(0, 3).map(d => d.n).join('、')
const t = [...D].sort((a, b) => b.tot - a.tot)[0]
</script>
<template>
  <section class="card insight mb-3"><div class="card-body">
    <h2 class="h5">解讀與攻防觀察</h2>
    <ul class="mb-0">
      <li><b>補助集中在高齡縣市：</b>老年人口占比前五名為 {{ top5 }}，健保全額補助多出現在老化較快的非六都縣市。</li>
      <li><b>敬老卡 vs 健保：</b>六都以敬老卡點數競爭（台北、新北、高雄每月 600 點，桃園 800，台中 1000），縣市則以健保費全額代繳（每人每月 826 元）為主打。</li>
      <li><b>少子化缺口：</b>0–14 歲占比最低的是 {{ low14 }}；除台東加碼 6 歲以下幼兒健保全額代繳外，「育」的補助相對「老」更分散，也是「住＋育＋補」被拿來對照的焦點。</li>
      <li><b>財政壓力：</b>估算年補助總額最高為{{ t.n }}約 {{ t.tot.toFixed(1) }} 億元，不排富、全額補助的長期財源是主要爭點。</li>
    </ul>
  </div></section>
</template>
