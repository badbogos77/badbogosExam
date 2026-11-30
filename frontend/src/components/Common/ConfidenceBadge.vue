<template>
  <span
    v-if="confidence"
    class="inline-flex items-center gap-1.5 text-xs font-semibold px-2.5 py-1 rounded-full border cursor-help"
    :class="style.badge"
    title="일치한 기출 회차 수입니다. 내용의 정확도를 뜻하지 않습니다."
  >
    <span class="w-1.5 h-1.5 rounded-full" :class="style.dot" />
    <span>{{ count ? `기출 ${count}개 회차 참조` : "근거 자료 없음" }}</span>
  </span>
</template>

<script setup>
import { computed } from "vue";

const props = defineProps({
  confidence: { type: Object, default: null },
});

const count = computed(() => props.confidence?.sources_count ?? 0);

const style = computed(() => {
  if (count.value >= 5) return { badge: "bg-velog-50 border-velog-200 text-velog-700", dot: "bg-velog-500" };
  if (count.value >= 3) return { badge: "bg-yellow-50 border-yellow-200 text-yellow-700", dot: "bg-yellow-400" };
  return { badge: "bg-red-50 border-red-200 text-red-600", dot: "bg-red-400" };
});
</script>
