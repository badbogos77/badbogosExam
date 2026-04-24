<template>
  <div class="min-h-screen bg-gradient-to-br from-slate-50 via-blue-50 to-indigo-50">
    <div class="max-w-screen-xl mx-auto px-6 py-8">
      <div class="mb-8">
        <h1 class="text-3xl font-bold text-gray-800">
          안녕하세요 👋
          <span class="text-indigo-600">정보처리감리사</span> 합격을 향해!
        </h1>
        <p class="mt-1 text-gray-500">오늘도 꾸준히 학습하여 목표에 한 걸음 더 다가가세요.</p>
      </div>

      <div
        v-if="!isConfigured"
        class="mb-6 p-4 bg-amber-50 border border-amber-200 rounded-2xl flex items-center gap-3"
      >
        <span class="text-2xl">🔑</span>
        <div>
          <p class="font-semibold text-amber-800">API Key를 설정해야 AI 기능을 사용할 수 있습니다.</p>
          <p class="text-sm text-amber-600">화면 상단의 입력 바에서 API Key를 입력해주세요.</p>
        </div>
      </div>

      <div class="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
        <StatsCard icon="📚" label="총 학습 시간" :value="`${stats.total_study_time}분`" color="blue" />
        <StatsCard icon="✅" label="문제 풀이" :value="`${stats.quiz_attempts}문제`" color="green" />
        <StatsCard icon="🎯" label="전체 정답률" :value="`${stats.correct_rate}%`" color="purple" />
        <StatsCard icon="🔥" label="연속 학습일" :value="`${stats.streak_days}일`" color="orange" />
      </div>

      <div class="grid lg:grid-cols-3 gap-6 mb-8">
        <div class="lg:col-span-2 bg-white rounded-2xl border border-gray-100 shadow-sm p-6">
          <h2 class="text-lg font-bold text-gray-700 mb-4">📊 과목별 학습 진도</h2>
          <ProgressChart :data="progress" />
        </div>
        <div class="bg-white rounded-2xl border border-gray-100 shadow-sm p-6">
          <h2 class="text-lg font-bold text-gray-700 mb-4">⚠️ 취약 단원</h2>
          <WeakTopics :topics="stats.weak_subjects" />
        </div>
      </div>

      <div class="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <RouterLink
          v-for="item in quickLinks"
          :key="item.path"
          :to="item.path"
          class="bg-white rounded-2xl border border-gray-100 shadow-sm p-6 hover:shadow-md hover:-translate-y-1 transition-all duration-200 flex flex-col items-center gap-3 group cursor-pointer"
        >
          <span class="text-4xl group-hover:scale-110 transition-transform">{{ item.icon }}</span>
          <span class="font-semibold text-gray-700 text-sm">{{ item.label }}</span>
          <span class="text-xs text-gray-400 text-center">{{ item.desc }}</span>
        </RouterLink>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted } from "vue";
import { useApiKeyStore } from "@/stores/apiKey";
import { useDashboardStore } from "@/stores/dashboard";
import StatsCard from "@/components/Dashboard/StatsCard.vue";
import ProgressChart from "@/components/Dashboard/ProgressChart.vue";
import WeakTopics from "@/components/Dashboard/WeakTopics.vue";

const apiStore = useApiKeyStore();
const dashStore = useDashboardStore();

const isConfigured = computed(() => apiStore.isConfigured);
const stats = computed(() => dashStore.stats);
const progress = computed(() => dashStore.progress);

const quickLinks = [
  { path: "/study", icon: "📖", label: "학습자료", desc: "AI가 정리한 핵심 개념" },
  { path: "/chat", icon: "💬", label: "AI 챗봇", desc: "궁금한 내용 바로 질문" },
  { path: "/quiz", icon: "📝", label: "문제풀이", desc: "기출+변형 문제 풀기" },
  { path: "/notes", icon: "📌", label: "오답노트", desc: "틀린 문제 집중 복습" },
];

onMounted(() => dashStore.fetchAll().catch(() => {}));
</script>
