<script setup>
// items: [{ t, c, border?, k?, off? }]；有 k 的項目可點擊切換（發出 toggle 事件）
defineProps({ items: Array })
const emit = defineEmits(['toggle'])
</script>
<template>
  <div class="d-flex flex-wrap gap-3 small text-secondary mb-2">
    <span v-for="i in items" :key="i.t" class="d-inline-flex align-items-center gap-1"
      :class="{ 'user-select-none': i.k }" :style="{ cursor: i.k ? 'pointer' : 'default', opacity: i.off ? .4 : 1, textDecoration: i.off ? 'line-through' : 'none' }"
      :role="i.k ? 'button' : null" :tabindex="i.k ? 0 : null" :title="i.k ? '點擊切換顯示／隱藏' : null"
      @click="i.k && emit('toggle', i.k)" @keydown.enter="i.k && emit('toggle', i.k)" @keydown.space.prevent="i.k && emit('toggle', i.k)">
      <i class="d-inline-block rounded-circle" :style="{ width: '10px', height: '10px', background: i.c, border: i.border }"></i>{{ i.t }}
    </span>
  </div>
</template>
