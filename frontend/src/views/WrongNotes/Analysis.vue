<template>
  <div class="max-w-2xl mx-auto px-6 py-8">
    <RouterLink to="/notes" class="text-sm text-indigo-500 mb-4 inline-block">← 오답노트</RouterLink>
    <h1 class="text-2xl font-bold text-gray-800 mb-2">🔍 AI 오답 패턴 분석</h1>
    <p class="text-sm text-gray-400 mb-6">LangGraph Analysis Agent가 오답을 분석하고 맞춤 학습 계획을 생성합니다.</p>

    <div v-if="!apiConfigured" class="p-4 bg-amber-50 border border-amber-200 rounded-2xl text-amber-700 text-sm">
      ⚠️ API Key를 먼저 설정해주세요.
    </div>

    <div v-else-if="loading" class="bg-white rounded-2xl border border-gray-100 shadow-sm p-8 text-center">
      <p class="text-gray-400 animate-pulse text-sm mb-1">AI가 오답을 분석 중입니다...</p>
      <p class="text-xs text-gray-300">패턴 분석 → 취약 주제 도출 → 학습 계획 생성</p>
    </div>

    <template v-else-if="result">
      <!-- 분석 개요 -->
      <div class="bg-velog-50 border border-velog-100 rounded-2xl p-4 mb-5 flex items-center gap-3">
        <span class="text-2xl">📊</span>
        <div>
          <p class="font-bold text-velog-700">총 {{ result.total_analyzed }}개 오답 분석 완료</p>
          <p class="text-xs text-velog-500">{{ result.weak_topics.length }}개 취약 주제 발견</p>
        </div>
      </div>

      <!-- 오답 패턴 -->
      <div v-if="result.patterns?.length" class="bg-white rounded-2xl border border-gray-100 shadow-sm p-6 mb-5">
        <h2 class="font-bold text-gray-700 mb-3">🔎 오답 패턴 분석</h2>
        <ul class="space-y-2">
          <li v-for="(p, i) in result.patterns" :key="i" class="text-sm text-gray-600 flex gap-2 leading-relaxed">
            <span class="text-velog-400 shrink-0">•</span>{{ p }}
          </li>
        </ul>
      </div>

      <!-- 취약 주제 -->
      <div class="bg-white rounded-2xl border border-gray-100 shadow-sm p-6 mb-5">
        <h2 class="font-bold text-gray-700 mb-3">⚠️ 취약 주제 (우선순위 순)</h2>
        <ul class="space-y-2">
          <li v-for="(t, i) in result.weak_topics" :key="i" class="flex gap-2 text-sm text-gray-700">
            <span class="text-red-400 font-bold shrink-0 w-5">{{ i + 1 }}.</span>{{ t }}
          </li>
        </ul>
      </div>

      <!-- 학습 계획 -->
      <div class="bg-white rounded-2xl border border-gray-100 shadow-sm p-6">
        <h2 class="font-bold text-gray-700 mb-3">📅 5일 집중 학습 계획</h2>
        <div class="text-sm text-gray-600 leading-relaxed whitespace-pre-wrap">{{ result.study_plan }}</div>
      </div>
    </template>

    <div v-else class="bg-white rounded-2xl border border-gray-100 shadow-sm p-8 text-center text-gray-400 text-sm">
      분석 시작 버튼을 눌러 오답 패턴을 분석하세요.
    </div>

    <button v-if="apiConfigured && !loading" @click="analyze" class="btn-primary mt-5 w-full">
      {{ result ? "다시 분석하기" : "분석 시작" }}
    </button>
  </div>
</template>

<script setup>
import { ref, computed } from "vue";
import { useApiKeyStore } from "@/stores/apiKey";
import { useToast } from "@/composables/useToast";
import api from "@/services/api";

const apiStore = useApiKeyStore();
const { showToast } = useToast();

const apiConfigured = computed(() => apiStore.isConfigured);
const loading = ref(false);
const result = ref(null);

async function analyze() {
  loading.value = true;
  try {
    const res = await api.notes.analyze();
    result.value = res.data;
  } catch (e) {
    showToast(e.response?.data?.detail ?? "분석 실패", "error");
  } finally {
    loading.value = false;
  }
}
</script>
