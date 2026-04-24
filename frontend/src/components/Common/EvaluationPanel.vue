<template>
  <div v-if="evaluation && evaluation.overall" class="evaluation-panel">
    <!-- 헤더 (토글) -->
    <button
      @click="expanded = !expanded"
      class="w-full flex items-center justify-between px-3 py-2 rounded-xl bg-gray-50 hover:bg-gray-100 transition-colors text-left"
    >
      <div class="flex items-center gap-2">
        <span class="text-sm font-semibold text-gray-600">AI 품질 평가</span>
        <span class="text-sm">{{ evaluation.overall.label }}</span>
        <span v-if="evaluation.overall.score !== null" class="text-xs font-mono text-gray-400">
          {{ pct(evaluation.overall.score) }}
        </span>
      </div>
      <div class="flex items-center gap-2">
        <!-- 종합 미니 게이지 -->
        <div class="hidden sm:flex items-center gap-1.5">
          <div class="w-20 h-1.5 rounded-full bg-gray-200 overflow-hidden">
            <div
              class="h-full rounded-full transition-all duration-500"
              :class="overallBarClass"
              :style="{ width: pct(evaluation.overall.score) }"
            />
          </div>
        </div>
        <span class="text-gray-400 text-xs">{{ expanded ? "▲" : "▼" }}</span>
      </div>
    </button>

    <!-- 상세 패널 -->
    <div v-if="expanded" class="mt-2 space-y-3 px-1">
      <!-- 종합 추천 문구 -->
      <p class="text-xs text-gray-500 leading-relaxed pl-1">{{ evaluation.overall.recommendation }}</p>

      <!-- 3개 지표 행 -->
      <div class="grid grid-cols-1 sm:grid-cols-3 gap-2">
        <!-- 할루시네이션 -->
        <MetricCard
          title="할루시네이션"
          :score="evaluation.hallucination?.score"
          :label="evaluation.hallucination?.label"
          :assessment="evaluation.hallucination?.assessment"
          :bad-items="evaluation.hallucination?.unsupported_claims"
          :good-items="evaluation.hallucination?.supported_evidence"
          bad-label="근거 없는 주장"
          good-label="검증된 내용"
          invert
        />
        <!-- 문서 관련성 -->
        <MetricCard
          v-if="evaluation.has_context"
          title="문서 관련성"
          :score="evaluation.document_relevance?.score"
          :label="evaluation.document_relevance?.label"
          :assessment="evaluation.document_relevance?.assessment"
          :good-items="evaluation.document_relevance?.covered_aspects"
          :bad-items="evaluation.document_relevance?.missing_aspects"
          bad-label="미커버 항목"
          good-label="반영된 내용"
        />
        <!-- 답변 관련성 -->
        <MetricCard
          title="답변 관련성"
          :score="evaluation.answer_relevance?.score"
          :label="evaluation.answer_relevance?.label"
          :assessment="evaluation.answer_relevance?.assessment"
        />
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed } from "vue";
import MetricCard from "./EvaluationMetricCard.vue";

const props = defineProps({
  evaluation: { type: Object, default: null },
});

const expanded = ref(false);

function pct(score) {
  if (score === null || score === undefined) return "N/A";
  return `${Math.round(score * 100)}%`;
}

const overallBarClass = computed(() => {
  const s = props.evaluation?.overall?.score;
  if (s === null || s === undefined) return "bg-gray-300";
  if (s >= 0.75) return "bg-velog-500";
  if (s >= 0.50) return "bg-yellow-400";
  return "bg-red-400";
});
</script>
