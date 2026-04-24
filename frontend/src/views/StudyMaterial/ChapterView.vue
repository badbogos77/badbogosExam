<template>
  <div class="max-w-screen-xl mx-auto px-6 py-8">
    <!-- 브레드크럼 -->
    <div class="flex items-center gap-2 text-sm text-gray-400 mb-6">
      <RouterLink to="/study" class="hover:text-velog-500 transition-colors">학습자료</RouterLink>
      <span>›</span>
      <span class="text-gray-700 font-medium">{{ subjectName }}</span>
    </div>

    <div class="flex items-start gap-8">
      <!-- 사이드바 -->
      <aside class="hidden lg:block w-60 shrink-0">
        <div class="bg-white rounded-2xl border border-gray-100 shadow-card p-4 sticky top-28">
          <p class="text-xs font-semibold text-gray-400 uppercase tracking-wider mb-3">과목 목록</p>
          <RouterLink
            v-for="s in allSubjects"
            :key="s.id"
            :to="`/study/${s.id}`"
            class="flex items-center gap-2 px-3 py-2 rounded-lg text-sm transition-colors mb-1"
            :class="s.id === subjectId
              ? 'bg-velog-50 text-velog-600 font-semibold'
              : 'text-gray-600 hover:bg-gray-50'"
          >
            <span>{{ s.icon }}</span>
            <span>{{ s.name }}</span>
          </RouterLink>
        </div>
      </aside>

      <!-- 메인 콘텐츠 -->
      <div class="flex-1 min-w-0">
        <div class="flex items-center justify-between mb-5">
          <div>
            <h1 class="text-2xl font-bold text-gray-900">{{ subjectName }}</h1>
            <p class="text-sm text-gray-400 mt-1">총 {{ filteredChapters.length }}개 챕터</p>
          </div>
        </div>

        <!-- 검색 -->
        <div class="relative mb-5">
          <span class="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400 text-sm">🔍</span>
          <input
            v-model="searchQuery"
            type="text"
            placeholder="챕터 검색..."
            class="w-full pl-9 pr-4 py-2.5 border border-gray-200 rounded-xl text-sm focus:ring-2 focus:ring-velog-300 focus:border-velog-400 outline-none bg-white"
          />
        </div>

        <!-- API 키 경고 -->
        <div v-if="!apiConfigured" class="mb-5 bg-amber-50 border border-amber-100 rounded-xl p-4 text-sm text-amber-700 flex items-start gap-2">
          <span>⚠️</span>
          <span>상단에서 API Key를 입력하면 AI 학습자료를 생성할 수 있습니다.</span>
        </div>

        <!-- 챕터 그리드 -->
        <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
          <button
            v-for="ch in filteredChapters"
            :key="ch.id"
            @click="organize(ch)"
            :disabled="organizing === ch.id || !apiConfigured"
            class="chapter-item text-left group disabled:opacity-50 disabled:cursor-not-allowed"
            :class="{ 'chapter-item-active': organizing === ch.id }"
          >
            <div class="flex items-center justify-between">
              <div class="flex items-center gap-3">
                <span class="w-7 h-7 rounded-lg bg-velog-50 text-velog-600 text-xs font-bold flex items-center justify-center shrink-0">
                  {{ Number(ch.id) + 1 }}
                </span>
                <span class="text-sm font-medium text-gray-800 leading-tight">{{ ch.name }}</span>
              </div>
              <div class="shrink-0 ml-2">
                <span v-if="organizing === ch.id" class="text-xs text-velog-500 animate-pulse font-medium">생성 중...</span>
                <span v-else class="text-xs text-gray-300 group-hover:text-velog-400 transition-colors font-medium">AI 정리 →</span>
              </div>
            </div>
          </button>

          <div v-if="filteredChapters.length === 0" class="col-span-2 text-center py-12 text-gray-400">
            <p class="text-2xl mb-2">🔍</p>
            <p class="text-sm">검색 결과가 없습니다.</p>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useApiKeyStore } from "@/stores/apiKey";
import { useToast } from "@/composables/useToast";
import api from "@/services/api";

const route = useRoute();
const router = useRouter();
const apiStore = useApiKeyStore();
const { showToast } = useToast();

const subjectId = route.params.subjectId;
const chapters = ref([]);
const subjectName = ref("");
const allSubjects = ref([]);
const organizing = ref(null);
const searchQuery = ref("");
const apiConfigured = computed(() => apiStore.isConfigured);

const filteredChapters = computed(() =>
  chapters.value.filter(ch =>
    ch.name.toLowerCase().includes(searchQuery.value.toLowerCase())
  )
);

onMounted(async () => {
  const [subs, chs] = await Promise.all([
    api.study.getSubjects().catch(() => ({ data: [] })),
    api.study.getChapters(subjectId).catch(() => ({ data: [] })),
  ]);
  allSubjects.value = subs.data;
  const subj = subs.data.find((s) => s.id === subjectId);
  subjectName.value = subj?.name ?? subjectId;
  chapters.value = chs.data;
});

async function organize(ch) {
  organizing.value = ch.id;
  try {
    const res = await api.study.organizeContent({
      subject: subjectId,
      chapter: ch.name,
      past_exams: [],
    });
    showToast("학습자료가 생성되었습니다!", "success");
    router.push(`/study/${subjectId}/${res.data.id}`);
  } catch (e) {
    showToast(e.response?.data?.detail ?? "생성 실패", "error");
  } finally {
    organizing.value = null;
  }
}
</script>
