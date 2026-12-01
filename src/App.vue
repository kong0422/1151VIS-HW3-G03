<script setup>
import { ref } from 'vue'
import { defaultSource } from './data/news'
import AppHeader from './components/AppHeader.vue'
import AppFooter from './components/AppFooter.vue'
import KpiCards from './components/KpiCards.vue'
import NewsTrendChart from './components/NewsTrendChart.vue'
import ScatterChart from './components/ScatterChart.vue'
import RankChart from './components/RankChart.vue'
import InsightPanel from './components/InsightPanel.vue'
const selected = ref('南投縣')
const source = ref(defaultSource)
</script>
<template>
  <div class="d-flex flex-column min-vh-100">
    <AppHeader />
    <main class="container flex-grow-1 py-4">
      <KpiCards :source-id="source" />
      <NewsTrendChart v-model="source" />
      <ScatterChart v-model="selected" />
      <!-- <RankChart v-model="selected" /> -->
      <!-- <InsightPanel /> -->
    </main>
    <AppFooter />
    <div id="tip"></div>
  </div>
</template>
