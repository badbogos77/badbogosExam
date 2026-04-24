<template>
  <div class="w-full bg-gray-100 rounded-full h-2">
    <div
      class="bg-indigo-500 h-2 rounded-full transition-all duration-300"
      :style="{ width: `${(current / total) * 100}%` }"
    />
  </div>
</template>

<script setup>
defineProps({
  current: { type: Number, required: true },
  total: { type: Number, required: true },
});
</script>
