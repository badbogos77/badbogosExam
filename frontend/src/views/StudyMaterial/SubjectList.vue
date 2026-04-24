<template>
  <div class="max-w-screen-xl mx-auto px-6 py-8">
    <!-- 헤더 -->
    <div class="mb-8">
      <h1 class="text-3xl font-bold text-gray-900 mb-2">📖 학습 과목</h1>
      <p class="text-gray-500 text-sm">정보처리감리사 시험 과목별 AI 학습자료 · 과목당 30개 챕터</p>
    </div>

    <!-- 로딩 -->
    <div v-if="loading" class="grid grid-cols-2 lg:grid-cols-3 gap-5">
      <div v-for="i in 6" :key="i" class="bg-white rounded-2xl border border-gray-100 p-6 animate-pulse">
        <div class="h-10 w-10 bg-gray-200 rounded-xl mb-4" />
        <div class="h-5 bg-gray-200 rounded w-3/4 mb-2" />
        <div class="h-3 bg-gray-100 rounded w-1/2" />
      </div>
    </div>

    <!-- 과목 카드 그리드 -->
    <div v-else class="grid grid-cols-2 lg:grid-cols-3 gap-5">
      <RouterLink
        v-for="s in subjects"
        :key="s.id"
        :to="`/study/${s.id}`"
        class="group bg-white rounded-2xl border border-gray-100 shadow-card p-6 hover:shadow-velog hover:border-velog-300 hover:-translate-y-1 transition-all duration-200 flex flex-col gap-3 cursor-pointer"
      >
        <div class="flex items-center justify-between">
          <span class="text-3xl">{{ s.icon }}</span>
          <span class="text-xs px-2.5 py-1 rounded-full font-semibold"
            :class="colorMap[s.color]">30 챕터</span>
        </div>
        <div>
          <span class="font-bold text-gray-900 text-base block mb-1">{{ s.name }}</span>
          <span class="text-xs text-gray-400">2000~2025 기출 기반 AI 정리</span>
        </div>
        <div class="flex items-center text-velog-500 text-xs font-semibold opacity-0 group-hover:opacity-100 transition-opacity">
          학습 시작 →
        </div>
      </RouterLink>
    </div>

    <!-- 안내 배너 -->
    <div class="mt-8 bg-velog-50 border border-velog-100 rounded-2xl p-5 flex gap-4 items-start">
      <span class="text-2xl">💡</span>
      <div>
        <p class="font-semibold text-velog-800 mb-1">AI 학습자료 이용 방법</p>
        <p class="text-sm text-velog-700">
          과목 → 챕터 선택 후 <strong>AI 정리</strong> 버튼을 누르면 2000~2025년 기출문제 기반의 핵심 개념을 자동 생성합니다.
          생성된 내용은 <strong>.md 파일</strong>로 저장하고, 언제든지 마크다운 형식으로 열람할 수 있습니다.
        </p>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from "vue";
import api from "@/services/api";

const subjects = ref([]);
const loading = ref(true);

const colorMap = {
  blue:   "bg-blue-50 text-blue-600",
  green:  "bg-velog-50 text-velog-600",
  purple: "bg-purple-50 text-purple-600",
  orange: "bg-orange-50 text-orange-600",
  red:    "bg-red-50 text-red-500",
  teal:   "bg-teal-50 text-teal-600",
};

onMounted(async () => {
  const res = await api.study.getSubjects().catch(() => ({ data: [] }));
  subjects.value = res.data;
  loading.value = false;
});
</script>
