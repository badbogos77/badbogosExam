<template>
  <div class="animate-pulse space-y-3">
    <div v-for="i in lines" :key="i" class="h-4 bg-gray-200 rounded" :style="{ width: widths[i % widths.length] }" />
  </div>
</template>

<script setup>
defineProps({
  lines: { type: Number, default: 3 },
});
const widths = ["100%", "80%", "90%", "70%", "85%"];
</script>
