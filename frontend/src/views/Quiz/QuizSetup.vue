<template>
  <div class="max-w-2xl mx-auto px-6 py-8">
    <h1 class="text-2xl font-bold text-gray-800 mb-6">📝 문제 풀기 설정</h1>

    <div class="bg-white rounded-2xl border border-gray-100 shadow-sm p-6 space-y-5">

      <!-- 과목 선택 -->
      <div>
        <label class="text-sm font-medium text-gray-700 mb-1 block">과목 선택</label>
        <select v-model="form.subject" @change="onSubjectChange" class="input">
          <option v-for="s in subjects" :key="s.id" :value="s.id">{{ s.icon }} {{ s.name }}</option>
        </select>
      </div>

      <!-- 챕터 선택 -->
      <div>
        <label class="text-sm font-medium text-gray-700 mb-1 flex items-center gap-2">
          챕터 선택
          <span v-if="chapters.length" class="text-xs text-gray-400 font-normal">
            ({{ chapters.length }}개 챕터)
          </span>
          <span v-if="loadingChapters" class="text-xs text-velog-400 font-normal animate-pulse">로딩 중...</span>
        </label>
        <select v-model="form.chapter" class="input">
          <option value="">📚 전체 챕터 (랜덤)</option>
          <option v-for="ch in chapters" :key="ch.id" :value="ch.name">{{ ch.name }}</option>
        </select>
      </div>

      <!-- 난이도 -->
      <div>
        <label class="text-sm font-medium text-gray-700 mb-1 block">난이도</label>
        <div class="flex gap-2">
          <button
            v-for="d in difficulties"
            :key="d.value"
            @click="form.difficulty = d.value"
            :class="form.difficulty === d.value
              ? 'bg-velog-500 text-white shadow-sm'
              : 'bg-gray-100 text-gray-600 hover:bg-gray-200'"
            class="flex-1 py-2.5 rounded-xl text-sm font-medium transition-colors"
          >
            {{ d.icon }} {{ d.label }}
          </button>
        </div>
      </div>

      <!-- 문제 수 -->
      <div>
        <label class="text-sm font-medium text-gray-700 mb-2 flex items-center justify-between">
          <span>문제 수</span>
          <span class="font-bold text-velog-600">{{ form.numQuestions }}문제</span>
        </label>
        <input
          v-model.number="form.numQuestions"
          type="range" min="5" max="30" step="5"
          class="w-full accent-velog-500"
        />
        <div class="flex justify-between text-xs text-gray-400 mt-1">
          <span>5</span><span>10</span><span>15</span><span>20</span><span>25</span><span>30</span>
        </div>
      </div>

      <!-- 선택 요약 -->
      <div class="bg-gray-50 rounded-xl p-4 text-sm text-gray-600 space-y-1">
        <div class="flex items-center gap-2">
          <span class="text-gray-400">과목</span>
          <span class="font-medium text-gray-800">{{ selectedSubjectName }}</span>
        </div>
        <div class="flex items-center gap-2">
          <span class="text-gray-400">챕터</span>
          <span class="font-medium text-gray-800">{{ form.chapter || '전체 챕터 (랜덤)' }}</span>
        </div>
        <div class="flex items-center gap-2">
          <span class="text-gray-400">난이도</span>
          <span class="font-medium text-gray-800">{{ selectedDifficultyLabel }}</span>
        </div>
      </div>

      <!-- 시작 버튼 -->
      <button
        @click="startQuiz"
        :disabled="loading || !apiConfigured"
        class="btn-primary w-full py-3 text-base"
      >
        <span v-if="loading" class="flex items-center justify-center gap-2">
          <span class="animate-spin">⏳</span> 문제 생성 중...
        </span>
        <span v-else-if="!apiConfigured">🔑 API Key 필요</span>
        <span v-else>🚀 시험 시작</span>
      </button>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, watch } from "vue";
import { useRouter } from "vue-router";
import { useApiKeyStore } from "@/stores/apiKey";
import { useQuizStore } from "@/stores/quiz";
import { useToast } from "@/composables/useToast";
import api from "@/services/api";

const router = useRouter();
const apiStore = useApiKeyStore();
const quizStore = useQuizStore();
const { showToast } = useToast();

const apiConfigured = computed(() => apiStore.isConfigured);
const loading = ref(false);
const loadingChapters = ref(false);
const subjects = ref([]);
const chapters = ref([]);

const form = ref({ subject: "audit", chapter: "", difficulty: "medium", numQuestions: 10 });

const difficulties = [
  { value: "easy",   label: "쉬움",   icon: "🟢" },
  { value: "medium", label: "보통",   icon: "🟡" },
  { value: "hard",   label: "어려움", icon: "🔴" },
];

const selectedSubjectName = computed(() =>
  subjects.value.find(s => s.id === form.value.subject)?.name ?? form.value.subject
);

const selectedDifficultyLabel = computed(() =>
  difficulties.find(d => d.value === form.value.difficulty)?.label ?? form.value.difficulty
);

async function loadChapters(subjectId) {
  if (!subjectId) { chapters.value = []; return; }
  loadingChapters.value = true;
  try {
    const res = await api.study.getChapters(subjectId).catch(() => ({ data: [] }));
    chapters.value = res.data;
  } finally {
    loadingChapters.value = false;
  }
}

function onSubjectChange() {
  form.value.chapter = "";
  loadChapters(form.value.subject);
}

onMounted(async () => {
  const res = await api.study.getSubjects().catch(() => ({ data: [] }));
  subjects.value = res.data;
  if (res.data.length) {
    form.value.subject = res.data[0].id;
    await loadChapters(res.data[0].id);
  }
});

async function startQuiz() {
  loading.value = true;
  try {
    await quizStore.generateQuiz(
      form.value.subject,
      form.value.chapter || null,
      form.value.numQuestions,
      form.value.difficulty,
    );
    router.push("/quiz/play");
  } catch (e) {
    showToast(e.response?.data?.detail ?? "문제 생성 실패", "error");
  } finally {
    loading.value = false;
  }
}
</script>
