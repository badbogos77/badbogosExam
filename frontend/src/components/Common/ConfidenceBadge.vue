<template>
  <div v-if="confidence?.score !== undefined" class="relative group inline-flex items-center gap-1.5">
    <!-- 배지 -->
    <span
      class="inline-flex items-center gap-1.5 text-xs font-semibold px-2.5 py-1 rounded-full border cursor-help"
      :class="badgeClass"
    >
      <span class="w-1.5 h-1.5 rounded-full" :class="dotClass" />
      <span>신뢰도 {{ label }}</span>
      <span class="font-mono opacity-70">{{ (confidence.score * 100).toFixed(0) }}%</span>
    </span>

    <!-- 상세 툴팁 -->
    <div
      class="absolute bottom-full left-0 mb-2 w-72 bg-white border border-gray-100 rounded-xl shadow-lg p-4 z-50
             opacity-0 invisible group-hover:opacity-100 group-hover:visible transition-all duration-150 pointer-events-none"
    >
      <p class="text-xs font-bold text-gray-800 mb-2">🔍 신뢰도 분석</p>
      <p class="text-xs text-gray-500 mb-3">{{ confidence.reason }}</p>

      <!-- 점수 분해 바 -->
      <div v-if="hasBreakdown" class="space-y-1.5 mb-3">
        <div v-for="(val, key) in confidence.breakdown" :key="key" class="flex items-center gap-2">
          <span class="text-xs text-gray-400 w-16 shrink-0">{{ breakdownLabel[key] }}</span>
          <div class="flex-1 h-1.5 bg-gray-100 rounded-full overflow-hidden">
            <div
              class="h-full rounded-full transition-all"
              :class="barColor"
              :style="{ width: `${Math.min(val / maxBreakdown, 1) * 100}%` }"
            />
          </div>
          <span class="text-xs text-gray-500 w-8 text-right">{{ (val * 100).toFixed(0) }}%</span>
        </div>
      </div>

      <!-- 출처 수 -->
      <div class="flex items-center gap-3 text-xs text-gray-400 pt-2 border-t border-gray-50">
        <span>🌐 검색 결과 {{ confidence.sources_count ?? 0 }}건</span>
        <span v-if="confidence.keyword_matches">🔑 키워드 {{ confidence.keyword_matches }}개</span>
        <span v-if="confidence.trusted_sources">🏛️ 신뢰출처 {{ confidence.trusted_sources }}건</span>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from "vue";

const props = defineProps({
  confidence: { type: Object, default: null },
});

const label = computed(() => props.confidence?.label ?? "");

const badgeClass = computed(() => {
  const lvl = props.confidence?.level;
  if (lvl === "높음") return "bg-velog-50 border-velog-200 text-velog-700";
  if (lvl === "보통") return "bg-yellow-50 border-yellow-200 text-yellow-700";
  return "bg-red-50 border-red-200 text-red-600";
});

const dotClass = computed(() => {
  const lvl = props.confidence?.level;
  if (lvl === "높음") return "bg-velog-500";
  if (lvl === "보통") return "bg-yellow-400";
  return "bg-red-400";
});

const barColor = computed(() => {
  const lvl = props.confidence?.level;
  if (lvl === "높음") return "bg-velog-400";
  if (lvl === "보통") return "bg-yellow-400";
  return "bg-red-400";
});

const hasBreakdown = computed(() => {
  const b = props.confidence?.breakdown;
  return b && Object.keys(b).length > 0;
});

const maxBreakdown = computed(() => {
  const b = props.confidence?.breakdown ?? {};
  return Math.max(...Object.values(b), 0.01);
});

const breakdownLabel = {
  tavily:  "검색 관련도",
  keyword: "키워드 매칭",
  count:   "결과 수",
  domain:  "도메인 신뢰",
  answer:  "직접 답변",
};
</script>
