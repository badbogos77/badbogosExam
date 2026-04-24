<template>
  <div class="bg-white rounded-2xl border border-gray-100 shadow-card p-5">
    <div class="flex items-center gap-3 mb-2">
      <span class="text-2xl">{{ icon }}</span>
      <span class="text-xs font-medium text-gray-400 uppercase tracking-wide">{{ label }}</span>
    </div>
    <p :class="valueClass" class="text-2xl font-bold">{{ value }}</p>
  </div>
</template>

<script setup>
import { computed } from "vue";

const props = defineProps({
  icon: String,
  label: String,
  value: String,
  color: { type: String, default: "blue" },
});

const colorMap = {
  blue: "text-blue-600",
  green: "text-emerald-600",
  purple: "text-purple-600",
  orange: "text-orange-500",
};

const valueClass = computed(() => colorMap[props.color] ?? colorMap.blue);
</script>
