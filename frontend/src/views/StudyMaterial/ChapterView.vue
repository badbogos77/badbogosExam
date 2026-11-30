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
        <div class="bg-white rounded-2xl border border-gray-100 shadow-card p-4 sticky top-20">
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
            <p class="text-sm text-gray-400 mt-1">
              총 {{ filteredChapters.length }}개 챕터 · 저장된 자료 {{ materials.length }}건
            </p>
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

        <div v-if="listError" class="mb-4 bg-amber-50 border border-amber-100 rounded-xl p-3 text-sm text-amber-700">
          ⚠️ 저장된 자료 목록을 불러오지 못했습니다. 새로고침해 주세요.
        </div>

        <div v-if="organizing" class="mb-4 bg-velog-50 border border-velog-100 rounded-xl p-3 text-sm text-velog-700">
          ⏳ '{{ organizing }}' 자료를 만들고 있습니다. 몇 분 걸리며, 끝날 때까지 다른 AI 정리는 할 수 없습니다.
        </div>

        <!-- 챕터 목록 -->
        <div class="grid grid-cols-1 md:grid-cols-2 gap-3 items-start">
          <div
            v-for="ch in filteredChapters"
            :key="ch.id"
            class="bg-white rounded-xl border p-4"
            :class="organizing === ch.name ? 'border-velog-300' : 'border-gray-100'"
          >
            <div class="flex items-center justify-between gap-3">
              <div class="flex items-center gap-3 min-w-0">
                <span class="w-7 h-7 rounded-lg bg-velog-50 text-velog-600 text-xs font-bold flex items-center justify-center shrink-0">
                  {{ Number(ch.id) + 1 }}
                </span>
                <span class="text-sm font-medium text-gray-800 leading-tight">{{ ch.name }}</span>
              </div>
              <button
                @click="organize(ch)"
                :disabled="organizing !== null"
                class="shrink-0 text-xs font-medium px-3 py-1.5 rounded-lg border border-velog-300 text-velog-600 hover:bg-velog-50 transition-colors disabled:opacity-40 disabled:cursor-not-allowed"
              >
                <span v-if="organizing === ch.name" class="animate-pulse">생성 중...</span>
                <span v-else>{{ savedOf(ch).length ? "새로 AI 정리" : "AI 정리" }}</span>
              </button>
            </div>

            <!-- 저장된 자료 -->
            <div v-if="savedOf(ch).length" class="mt-3 pt-3 border-t border-gray-50">
              <p class="text-xs font-semibold text-gray-400 mb-1">저장된 자료 {{ savedOf(ch).length }}건</p>
              <ul class="space-y-1">
                <li v-for="m in visibleOf(ch)" :key="m.id" class="flex items-center gap-2">
                  <RouterLink
                    :to="`/study/${subjectId}/${m.id}`"
                    class="flex-1 min-w-0 flex items-center gap-2 px-2 py-1.5 rounded-lg hover:bg-velog-50 transition-colors"
                  >
                    <span class="text-xs text-gray-500 shrink-0">{{ m.bookmarked ? "🔖 " : "" }}{{ formatTime(m.created_at) }}</span>
                    <span class="text-xs text-gray-400 truncate">{{ preview(m.summary) }}</span>
                    <span class="ml-auto text-xs text-velog-500 shrink-0">열기 ›</span>
                  </RouterLink>
                  <button
                    @click="remove(m)"
                    :disabled="deleting === m.id"
                    class="shrink-0 text-xs text-gray-300 hover:text-red-500 transition-colors disabled:opacity-40"
                    :aria-label="`${formatTime(m.created_at)} 자료 삭제`"
                  >삭제</button>
                </li>
              </ul>
              <button
                v-if="savedOf(ch).length > PREVIEW_COUNT"
                @click="toggleMore(ch)"
                class="mt-1 px-2 text-xs text-gray-400 hover:text-velog-500"
              >
                {{ expanded.has(ch.name) ? "접기" : `더보기 (${savedOf(ch).length - PREVIEW_COUNT}건)` }}
              </button>
            </div>
          </div>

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
import { ref, computed, watch, onBeforeUnmount } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useToast } from "@/composables/useToast";
import api from "@/services/api";
import { formatTime } from "@/utils/formatTime";

const PREVIEW_COUNT = 3; // 챕터마다 처음에 보여줄 저장 자료 수

const route = useRoute();
const router = useRouter();
const { showToast } = useToast();

const subjectId = computed(() => route.params.subjectId);
const chapters = ref([]);
const subjectName = ref("");
const allSubjects = ref([]);
const materials = ref([]);
const listError = ref(false);
const organizing = ref(null); // 생성 중인 챕터명
const deleting = ref(null);
const expanded = ref(new Set());
const searchQuery = ref("");
let alive = true;
onBeforeUnmount(() => { alive = false; });

const filteredChapters = computed(() =>
  chapters.value.filter(ch =>
    ch.name.toLowerCase().includes(searchQuery.value.toLowerCase())
  )
);

// 챕터명별 저장 자료 (API가 최신순으로 돌려줍니다)
const materialsByChapter = computed(() => {
  const grouped = {};
  for (const m of materials.value) (grouped[m.chapter] ??= []).push(m);
  return grouped;
});
const savedOf = (ch) => materialsByChapter.value[ch.name] ?? [];
const visibleOf = (ch) =>
  expanded.value.has(ch.name) ? savedOf(ch) : savedOf(ch).slice(0, PREVIEW_COUNT);

function toggleMore(ch) {
  const next = new Set(expanded.value);
  if (next.has(ch.name)) next.delete(ch.name);
  else next.add(ch.name);
  expanded.value = next;
}

const preview = (summary) => (summary || "").replace(/[#*>`]/g, "").replace(/\s+/g, " ").trim();

async function loadMaterials(subject) {
  try {
    const res = await api.study.getMaterials({ subject });
    if (subject !== subjectId.value) return; // 그사이 다른 과목으로 이동
    materials.value = res.data;
    listError.value = false;
  } catch {
    listError.value = true;
  }
}

// 사이드바에서 과목을 바꾸면 같은 화면이 재사용되므로 과목이 바뀔 때마다 다시 불러옵니다
watch(subjectId, async (subject) => {
  if (!subject) return;
  chapters.value = [];
  materials.value = [];
  expanded.value = new Set();
  searchQuery.value = "";
  const [subs, chs] = await Promise.all([
    api.study.getSubjects().catch(() => ({ data: [] })),
    api.study.getChapters(subject).catch(() => ({ data: [] })),
    loadMaterials(subject),
  ]);
  if (subject !== subjectId.value) return;
  allSubjects.value = subs.data;
  subjectName.value = subs.data.find((s) => s.id === subject)?.name ?? subject;
  chapters.value = chs.data;
}, { immediate: true });

async function organize(ch) {
  if (organizing.value !== null) return;
  const count = savedOf(ch).length;
  if (count && !window.confirm(
    `'${ch.name}'에는 저장된 자료가 ${count}건 있습니다.\n새로 만들까요? 몇 분 걸리며 기존 자료는 그대로 남습니다.`)) return;
  const subject = subjectId.value;
  organizing.value = ch.name;
  try {
    const res = await api.study.organizeContent({
      subject,
      chapter: ch.name,
      past_exams: [],
    });
    showToast("학습자료가 생성되었습니다!", "success");
    // 다른 화면으로 이동했다면 강제로 끌어오지 않습니다
    if (alive && subject === subjectId.value) router.push(`/study/${subject}/${res.data.id}`);
  } catch (e) {
    showToast(e.response?.data?.detail ?? "생성 실패", "error");
  } finally {
    organizing.value = null;
  }
}

async function remove(m) {
  if (!window.confirm(
    `'${m.chapter}' ${formatTime(m.created_at)} 자료를 삭제할까요?\n삭제하면 되돌릴 수 없습니다.`)) return;
  deleting.value = m.id;
  try {
    await api.study.deleteMaterial(m.id);
    materials.value = materials.value.filter((x) => x.id !== m.id);
    showToast("삭제했습니다.", "info");
  } catch (e) {
    showToast(e.response?.data?.detail ?? "삭제 실패", "error");
  } finally {
    deleting.value = null;
  }
}
</script>
