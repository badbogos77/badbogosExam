<template>
  <div class="max-w-2xl mx-auto px-6 py-8">
    <h1 class="text-2xl font-bold text-gray-800 mb-6">📝 문제 풀기 설정</h1>

    <div class="bg-white rounded-2xl border border-gray-100 shadow-sm p-6 space-y-5">

      <!-- 출제 방식 -->
      <div>
        <span class="text-sm font-medium text-gray-700 mb-1 block">출제 방식</span>
        <div class="grid grid-cols-1 sm:grid-cols-3 gap-2">
          <button
            v-for="m in modes"
            :key="m.value"
            @click="mode = m.value"
            :aria-pressed="mode === m.value"
            :class="mode === m.value
              ? 'border-velog-500 bg-velog-50 text-velog-700'
              : 'border-gray-200 text-gray-600 hover:bg-gray-50'"
            class="border rounded-xl px-3 py-2.5 text-left transition-colors"
          >
            <span class="block text-sm font-semibold">{{ m.icon }} {{ m.label }}</span>
            <span class="block text-xs text-gray-400 mt-0.5">{{ m.hint }}</span>
          </button>
        </div>
      </div>

      <div v-if="quizStore.loading" class="bg-velog-50 border border-velog-100 rounded-xl p-3 text-sm text-velog-700">
        ⏳ AI가 문제를 만들고 있습니다. 몇 분 걸리며, 끝날 때까지 새로 생성할 수 없습니다.
      </div>

      <!-- 과목 선택 -->
      <div>
        <label class="text-sm font-medium text-gray-700 mb-1 block">과목 선택</label>
        <select v-model="form.subject" @change="onSubjectChange" class="input">
          <option v-for="s in subjects" :key="s.id" :value="s.id">{{ s.icon }} {{ s.name }}</option>
        </select>
      </div>

      <!-- 새 시험 설정 (AI 생성, 저장된 문제) -->
      <template v-if="mode !== 'retake'">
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
          <span class="text-sm font-medium text-gray-700 mb-1 block">난이도</span>
          <div class="flex gap-2">
            <button
              v-for="d in difficultyOptions"
              :key="d.value"
              @click="selectedDifficulty = d.value"
              :class="selectedDifficulty === d.value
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
            <span class="font-medium text-gray-800">{{ difficultyLabel(selectedDifficulty) }}</span>
          </div>
          <div v-if="mode === 'saved'" class="pt-2 mt-2 border-t border-gray-200">
            <p v-if="countError" class="text-amber-700">⚠️ 저장된 문제 수를 확인하지 못했습니다. 새로고침해 주세요.</p>
            <p v-else-if="savedCount === null" class="text-gray-400">저장된 문제 확인 중...</p>
            <p v-else-if="savedCount === 0" class="text-amber-700">
              조건에 맞는 저장된 문제가 없습니다. 조건을 바꾸거나 AI로 먼저 만들어 주세요.
            </p>
            <p v-else>조건에 맞는 저장된 문제: <b class="text-velog-600">{{ savedCount }}개</b></p>
          </div>
        </div>

        <!-- 시작 버튼 -->
        <button
          @click="mode === 'ai' ? startGenerated() : startSaved()"
          :disabled="startDisabled"
          class="btn-primary w-full py-3 text-base disabled:opacity-50 disabled:cursor-not-allowed"
        >
          <span v-if="mode === 'ai' && quizStore.loading" class="flex items-center justify-center gap-2">
            <span class="animate-spin">⏳</span> 문제 생성 중...
          </span>
          <span v-else>🚀 시험 시작</span>
        </button>
      </template>

      <!-- 이전 퀴즈 다시 풀기 -->
      <div v-else>
        <p v-if="listError" class="text-sm text-amber-700">⚠️ 퀴즈 목록을 불러오지 못했습니다. 새로고침해 주세요.</p>
        <p v-else-if="sessions === null" class="text-sm text-gray-400">불러오는 중...</p>
        <p v-else-if="sessions.length === 0" class="text-sm text-gray-400 text-center py-6">
          이 과목에 저장된 퀴즈가 없습니다. AI로 먼저 만들어 주세요.
        </p>
        <ul v-else class="space-y-2 max-h-96 overflow-y-auto">
          <li v-for="s in sessions" :key="s.quiz_id">
            <button
              @click="retake(s)"
              :disabled="starting"
              class="w-full text-left border border-gray-100 rounded-xl p-3.5 hover:border-velog-300 hover:bg-velog-50 transition-colors disabled:opacity-50"
            >
              <span class="flex items-center justify-between gap-2">
                <span class="text-sm font-medium text-gray-800">{{ s.chapter || '전체 챕터' }}</span>
                <span class="text-xs text-velog-500 shrink-0">풀기 ›</span>
              </span>
              <span class="block text-xs text-gray-500 mt-1">
                {{ formatTime(s.created_at) }} · {{ difficultyLabel(s.difficulty) }} · {{ s.count }}문제 ·
                {{ s.attempt_count ? `${s.attempt_count}회 응시, 최근 ${s.last_score}점` : '응시 기록 없음' }}
              </span>
              <span class="block text-xs text-gray-400 mt-1 truncate">{{ s.preview }}</span>
            </button>
          </li>
        </ul>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, onBeforeUnmount } from "vue";
import { useRouter } from "vue-router";
import { useQuizStore } from "@/stores/quiz";
import { useToast } from "@/composables/useToast";
import { formatTime } from "@/utils/formatTime";
import api from "@/services/api";

const router = useRouter();
const quizStore = useQuizStore();
const { showToast } = useToast();

const modes = [
  { value: "ai",     icon: "🤖", label: "AI 새로 생성",     hint: "몇 분 걸립니다" },
  { value: "saved",  icon: "📚", label: "저장된 문제",      hint: "무작위로 바로 출제" },
  { value: "retake", icon: "🗂️", label: "이전 퀴즈 다시 풀기", hint: "목록에서 골라 풀기" },
];
const difficulties = [
  { value: "easy",   label: "쉬움",   icon: "🟢" },
  { value: "medium", label: "보통",   icon: "🟡" },
  { value: "hard",   label: "어려움", icon: "🔴" },
];
const ALL = { value: "all", label: "전체", icon: "⚪" }; // 저장된 문제에서만 선택 가능

const mode = ref("ai");
const loadingChapters = ref(false);
const subjects = ref([]);
const chapters = ref([]);
const form = ref({ subject: "audit", chapter: "", numQuestions: 10 });
const aiDifficulty = ref("medium");
const savedDifficulty = ref("all");
const savedCount = ref(null);
const countError = ref(false);
const sessions = ref(null);
const listError = ref(false);
const starting = ref(false); // 저장 문제를 불러오는 중
let alive = true;
let requestSeq = 0;          // 늦게 도착한 이전 조건의 응답을 버리기 위한 번호
onBeforeUnmount(() => { alive = false; });

const difficultyOptions = computed(() => mode.value === "saved" ? [ALL, ...difficulties] : difficulties);
const selectedDifficulty = computed({
  get: () => mode.value === "saved" ? savedDifficulty.value : aiDifficulty.value,
  set: (value) => {
    if (mode.value === "saved") savedDifficulty.value = value;
    else aiDifficulty.value = value;
  },
});
const difficultyLabel = (value) => [ALL, ...difficulties].find(d => d.value === value)?.label ?? value;

const selectedSubjectName = computed(() =>
  subjects.value.find(s => s.id === form.value.subject)?.name ?? form.value.subject
);

const startDisabled = computed(() =>
  starting.value || (mode.value === "ai" ? quizStore.loading : !savedCount.value)
);

const savedFilter = () => ({
  subject: form.value.subject,
  chapter: form.value.chapter || undefined,
  difficulty: savedDifficulty.value === "all" ? undefined : savedDifficulty.value,
});

// 방식이나 조건이 바뀌면 저장 문제 수 또는 퀴즈 목록을 다시 불러옵니다
watch(
  () => [mode.value, form.value.subject, form.value.chapter, savedDifficulty.value],
  async () => {
    const seq = ++requestSeq;
    savedCount.value = null;
    sessions.value = null;
    countError.value = false;
    listError.value = false;
    try {
      if (mode.value === "saved") {
        const res = await api.quiz.countSaved(savedFilter());
        if (seq === requestSeq) savedCount.value = res.data.count;
      } else if (mode.value === "retake") {
        const res = await api.quiz.getSessions(form.value.subject);
        if (seq === requestSeq) sessions.value = res.data;
      }
    } catch {
      if (seq !== requestSeq) return;
      if (mode.value === "saved") countError.value = true;
      else listError.value = true;
    }
  },
);

async function loadChapters(subjectId) {
  if (!subjectId) { chapters.value = []; return; }
  loadingChapters.value = true;
  try {
    const res = await api.study.getChapters(subjectId).catch(() => ({ data: [] }));
    if (subjectId === form.value.subject) chapters.value = res.data;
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

function play(quiz) {
  quizStore.load(quiz);
  if (quiz.warning) showToast(quiz.warning, "warning");
  router.push("/quiz/play");
}

const errorMessage = (e, fallback) =>
  typeof e.response?.data?.detail === "string" ? e.response.data.detail : fallback;

async function startGenerated() {
  if (quizStore.loading) return;
  try {
    const quiz = await quizStore.generateQuiz(
      form.value.subject,
      form.value.chapter || null,
      form.value.numQuestions,
      aiDifficulty.value,
    );
    // 그사이 다른 화면으로 갔다면 풀던 퀴즈를 덮어쓰거나 끌어오지 않습니다
    if (!alive) {
      showToast("문제를 만들었습니다. '이전 퀴즈 다시 풀기'에서 풀 수 있습니다.", "success");
      return;
    }
    play(quiz);
  } catch (e) {
    showToast(errorMessage(e, "문제 생성 실패"), "error");
  }
}

async function startFrom(request) {
  if (starting.value) return;
  starting.value = true;
  try {
    const res = await request();
    if (alive) play(res.data);
  } catch (e) {
    showToast(errorMessage(e, "문제를 불러오지 못했습니다."), "error");
  } finally {
    starting.value = false;
  }
}

const startSaved = () => startFrom(() => api.quiz.startSaved({
  ...savedFilter(),
  num_questions: form.value.numQuestions,
}));
const retake = (s) => startFrom(() => api.quiz.getSession(s.quiz_id));
</script>
