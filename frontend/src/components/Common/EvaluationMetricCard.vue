<template>
  <div class="rounded-xl border border-gray-100 bg-white p-3 space-y-2">
    <div class="flex items-center justify-between">
      <span class="text-xs font-semibold text-gray-500">{{ title }}</span>
      <span class="text-xs">{{ label }}</span>
    </div>

    <!-- 점수 바 -->
    <div class="flex items-center gap-2">
      <div class="flex-1 h-1.5 rounded-full bg-gray-100 overflow-hidden">
        <div
          class="h-full rounded-full transition-all duration-700"
          :class="barClass"
          :style="{ width: barWidth }"
        />
      </div>
      <span class="text-xs font-mono text-gray-400 shrink-0 w-8 text-right">{{ scoreText }}</span>
    </div>

    <!-- 평가 요약 -->
    <p v-if="assessment" class="text-xs text-gray-400 leading-relaxed line-clamp-2">{{ assessment }}</p>

    <!-- 세부 항목 (있을 때만) -->
    <div v-if="goodItems?.length" class="space-y-0.5">
      <p class="text-xs font-medium text-gray-400">{{ goodLabel }}</p>
      <ul class="space-y-0.5">
        <li v-for="(item, i) in goodItems.slice(0, 2)" :key="i" class="text-xs text-gray-500 flex gap-1">
          <span class="text-velog-400 shrink-0">✓</span>
          <span class="line-clamp-1">{{ item }}</span>
        </li>
      </ul>
    </div>
    <div v-if="badItems?.length" class="space-y-0.5">
      <p class="text-xs font-medium text-gray-400">{{ badLabel }}</p>
      <ul class="space-y-0.5">
        <li v-for="(item, i) in badItems.slice(0, 2)" :key="i" class="text-xs text-gray-500 flex gap-1">
          <span class="text-red-400 shrink-0">✗</span>
          <span class="line-clamp-1">{{ item }}</span>
        </li>
      </ul>
    </div>
  </div>
</template>

<script setup>
import { computed } from "vue";

const props = defineProps({
  title: String,
  score: { type: Number, default: null },
  label: { type: String, default: "⚪ N/A" },
  assessment: { type: String, default: "" },
  goodItems: { type: Array, default: () => [] },
  badItems: { type: Array, default: () => [] },
  goodLabel: { type: String, default: "긍정" },
  badLabel: { type: String, default: "부정" },
  invert: { type: Boolean, default: false },
});

const scoreText = computed(() => {
  if (props.score === null || props.score === undefined) return "N/A";
  return `${Math.round(props.score * 100)}%`;
});

const barWidth = computed(() => {
  if (props.score === null || props.score === undefined) return "0%";
  return `${Math.round(props.score * 100)}%`;
});

const barClass = computed(() => {
  const s = props.score;
  if (s === null || s === undefined) return "bg-gray-300";
  const good = props.invert ? s <= 0.20 : s >= 0.70;
  const mid  = props.invert ? s <= 0.50 : s >= 0.40;
  if (good) return "bg-velog-500";
  if (mid)  return "bg-yellow-400";
  return "bg-red-400";
});
</script>
