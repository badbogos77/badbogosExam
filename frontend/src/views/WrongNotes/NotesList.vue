<template>
  <div class="max-w-screen-xl mx-auto px-6 py-8">
    <!-- 헤더 -->
    <div class="flex items-center justify-between mb-6">
      <div>
        <h1 class="text-2xl font-bold text-gray-900">📌 오답노트</h1>
        <p class="text-sm text-gray-400 mt-1">틀린 문제를 AI로 완전히 이해하세요</p>
      </div>
      <div class="flex gap-3">
        <!-- 선택 모드 토글 -->
        <button
          @click="toggleSelectMode"
          class="btn-outline text-sm flex items-center gap-1.5"
          :class="selectMode ? 'border-velog-400 text-velog-600 bg-velog-50' : ''"
        >
          <span>{{ selectMode ? '✕ 선택 취소' : '☑ 선택 다운로드' }}</span>
        </button>
        <RouterLink to="/notes/analysis" class="btn-outline text-sm">📊 패턴 분석</RouterLink>
      </div>
    </div>

    <!-- 선택 모드 툴바 -->
    <Transition name="slide-down">
      <div v-if="selectMode" class="mb-4 bg-velog-50 border border-velog-200 rounded-2xl px-5 py-3.5 flex items-center gap-4">
        <!-- 전체 선택 체크박스 -->
        <label class="flex items-center gap-2 cursor-pointer select-none">
          <input
            type="checkbox"
            :checked="allSelected"
            :indeterminate="someSelected && !allSelected"
            @change="toggleSelectAll"
            class="w-4 h-4 rounded accent-velog-500 cursor-pointer"
          />
          <span class="text-sm font-medium text-velog-700">전체 선택</span>
        </label>
        <span class="text-sm text-gray-500">
          {{ filteredNotes.length }}개 중 <strong class="text-velog-600">{{ selectedIds.size }}개</strong> 선택됨
        </span>
        <div class="ml-auto flex gap-2">
          <!-- 브라우저 직접 다운로드 -->
          <button
            @click="downloadSelected"
            :disabled="selectedIds.size === 0"
            class="flex items-center gap-1.5 px-4 py-2 rounded-xl text-sm font-medium bg-white border border-gray-200 text-gray-700 hover:border-velog-400 hover:text-velog-600 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
          >
            ⬇️ 다운로드
          </button>
          <!-- 서버 저장 (파일명 지정) -->
          <button
            @click="openSaveDialog"
            :disabled="selectedIds.size === 0"
            class="flex items-center gap-1.5 px-4 py-2 rounded-xl text-sm font-medium bg-velog-500 text-white hover:bg-velog-600 disabled:opacity-40 disabled:cursor-not-allowed transition-colors shadow-sm"
          >
            💾 파일로 저장
          </button>
        </div>
      </div>
    </Transition>

    <!-- 과목 탭 -->
    <div class="flex gap-2 mb-3 flex-wrap">
      <button
        v-for="tab in subjectTabs"
        :key="tab.value"
        @click="activeSubject = tab.value"
        class="px-3 py-1.5 rounded-xl text-xs font-medium transition-colors whitespace-nowrap"
        :class="activeSubject === tab.value
          ? 'bg-velog-500 text-white shadow-sm'
          : 'bg-white text-gray-600 border border-gray-200 hover:border-velog-300'"
      >
        {{ tab.icon }} {{ tab.label }}
        <span v-if="tab.value" class="ml-1 font-normal opacity-60">{{ subjectCount(tab.value) }}</span>
      </button>
    </div>

    <!-- 검색 + 중요 필터 -->
    <div class="flex gap-3 mb-5">
      <div class="relative flex-1">
        <span class="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400 pointer-events-none">🔍</span>
        <input
          v-model="searchQuery"
          type="text"
          placeholder="문제 내용, 챕터명으로 검색..."
          class="w-full pl-9 pr-9 py-2.5 rounded-xl border border-gray-200 text-sm focus:outline-none focus:border-velog-400 focus:ring-2 focus:ring-velog-100 transition"
        />
        <button
          v-if="searchQuery"
          @click="searchQuery = ''"
          class="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-600 text-xs leading-none"
        >✕</button>
      </div>
      <button
        @click="showImportantOnly = !showImportantOnly"
        class="px-4 py-2.5 rounded-xl border text-sm font-medium transition-colors shrink-0 flex items-center gap-1.5"
        :class="showImportantOnly
          ? 'bg-yellow-400 border-yellow-400 text-white shadow-sm'
          : 'bg-white border-gray-200 text-gray-500 hover:border-yellow-300 hover:text-yellow-500'"
      >
        <span>★</span> 중요만
      </button>
    </div>

    <!-- 결과 카운트 -->
    <p v-if="!loading && store.items.length" class="text-xs text-gray-400 mb-3">
      전체 {{ store.items.length }}개 중 {{ filteredNotes.length }}개 표시
    </p>

    <!-- 로딩 -->
    <div v-if="loading" class="space-y-4">
      <div v-for="i in 3" :key="i" class="bg-white rounded-2xl border border-gray-100 p-6 animate-pulse">
        <div class="h-4 bg-gray-200 rounded w-1/4 mb-3" />
        <div class="h-5 bg-gray-200 rounded w-full mb-4" />
        <div class="space-y-2">
          <div v-for="j in 4" :key="j" class="h-9 bg-gray-100 rounded-xl" />
        </div>
        <div class="h-3 bg-gray-100 rounded w-3/4 mt-4" />
      </div>
    </div>

    <!-- 전체 오답 없음 -->
    <EmptyState
      v-else-if="!store.items.length"
      icon="🎉"
      title="오답이 없습니다!"
      description="꾸준히 문제를 풀어보세요."
    />

    <!-- 검색/필터 결과 없음 -->
    <div v-else-if="!filteredNotes.length" class="text-center py-16">
      <p class="text-4xl mb-4">🔍</p>
      <p class="text-gray-500 font-medium">검색 결과가 없습니다</p>
      <p class="text-sm text-gray-400 mt-2">다른 검색어나 필터를 사용해보세요.</p>
      <button @click="resetFilters" class="mt-4 text-sm text-velog-500 hover:underline">필터 초기화</button>
    </div>

    <!-- 노트 목록 -->
    <div v-else class="space-y-5">
      <div
        v-for="note in filteredNotes"
        :key="note.id"
        class="bg-white rounded-2xl border overflow-hidden transition-all"
        :class="[
          note.is_important
            ? 'border-yellow-300 shadow-[0_0_0_1px_#fde68a]'
            : 'border-gray-100 shadow-card',
          selectMode && selectedIds.has(note.id)
            ? 'ring-2 ring-velog-400 ring-offset-1'
            : ''
        ]"
      >
        <!-- ── 카드 헤더 ── -->
        <div class="p-5">
          <div class="flex items-start gap-3">

            <!-- 선택 체크박스 (선택 모드일 때만 표시) -->
            <div v-if="selectMode" class="pt-0.5 shrink-0">
              <input
                type="checkbox"
                :checked="selectedIds.has(note.id)"
                @change="toggleSelect(note.id)"
                class="w-4.5 h-4.5 rounded accent-velog-500 cursor-pointer"
                style="width:18px;height:18px;"
              />
            </div>

            <div class="flex-1 min-w-0">
              <!-- 태그 행 -->
              <div class="flex gap-2 mb-3 flex-wrap items-center">
                <span class="tag-green text-xs">{{ note.subject }}</span>
                <span class="tag-gray text-xs">{{ note.chapter }}</span>
                <span v-if="note.source_label" class="text-xs px-2.5 py-1 bg-blue-50 text-blue-600 rounded-full">
                  📚 {{ note.source_label }}
                </span>
                <span v-if="note.is_important" class="text-xs px-2.5 py-1 bg-yellow-50 text-yellow-600 rounded-full font-medium">
                  ★ 중요
                </span>
              </div>

              <!-- 문제 텍스트 (선택 모드에서는 클릭으로 체크 가능) -->
              <p
                class="text-sm font-semibold text-gray-900 leading-relaxed mb-4"
                :class="selectMode ? 'cursor-pointer select-none' : ''"
                @click="selectMode && toggleSelect(note.id)"
              >
                {{ note.question_text }}
              </p>

              <!-- 보기 (4지선다) -->
              <div v-if="note.options && note.options.length" class="space-y-2 mb-4">
                <div
                  v-for="(opt, i) in note.options"
                  :key="i"
                  class="flex items-start gap-2 px-3.5 py-2.5 rounded-xl border text-sm transition-colors"
                  :class="optionClass(note, i)"
                >
                  <span class="font-bold shrink-0 w-5 text-center">{{ LABELS[i] }}</span>
                  <span class="flex-1 leading-snug">{{ opt }}</span>
                  <span v-if="i === note.correct_answer" class="shrink-0 text-xs font-semibold text-green-600 whitespace-nowrap">✓ 정답</span>
                  <span v-else-if="i === note.selected_answer" class="shrink-0 text-xs font-semibold text-red-500 whitespace-nowrap">✗ 선택</span>
                </div>
              </div>

              <!-- 보기 없는 기존 데이터 폴백 -->
              <div v-else class="flex items-center gap-2 text-xs mb-3">
                <span class="px-2.5 py-1 bg-red-50 text-red-500 rounded-full">
                  선택 {{ note.selected_answer !== -1 ? note.selected_answer + 1 : '?' }}번 → 정답 {{ note.correct_answer + 1 }}번
                </span>
              </div>

              <!-- 해설 -->
              <div class="bg-gray-50 rounded-xl p-3.5">
                <p class="text-xs font-semibold text-gray-500 mb-1.5">💡 해설</p>
                <p class="text-sm text-gray-700 leading-relaxed">{{ note.explanation }}</p>
              </div>

              <!-- 핵심요약 -->
              <div v-if="note.key_summary" class="mt-2.5 bg-velog-50 rounded-xl p-3.5">
                <p class="text-xs font-semibold text-velog-500 mb-1">📌 핵심요약</p>
                <p class="text-sm text-velog-800 leading-relaxed">{{ note.key_summary }}</p>
              </div>

            </div>

            <!-- 액션 버튼 (선택 모드가 아닐 때만) -->
            <div v-if="!selectMode" class="flex flex-col gap-1.5 shrink-0 items-end">
              <button
                @click="toggleImportant(note)"
                class="text-xl leading-none transition-all hover:scale-125 focus:outline-none"
                :class="note.is_important ? 'text-yellow-400' : 'text-gray-200 hover:text-yellow-300'"
                :title="note.is_important ? '중요 해제' : '중요 표시'"
              >★</button>
              <button
                @click="resolveNote(note.id)"
                class="text-xs px-3 py-1.5 bg-velog-50 text-velog-600 rounded-lg hover:bg-velog-100 transition-colors font-medium"
              >완료</button>
              <button
                @click="deleteNote(note.id)"
                class="text-xs px-3 py-1.5 bg-red-50 text-red-500 rounded-lg hover:bg-red-100 transition-colors font-medium"
              >삭제</button>
            </div>
          </div>

          <!-- AI 상세 설명 버튼 (선택 모드가 아닐 때만) -->
          <div v-if="!selectMode" class="mt-4 pt-3 border-t border-gray-100 flex items-center gap-3">
            <button
              @click="toggleDetail(note)"
              :disabled="!isConfigured || loadingDetail === note.id"
              class="flex items-center gap-2 text-sm font-medium text-velog-600 hover:text-velog-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
            >
              <span>{{ loadingDetail === note.id ? "⏳" : (expandedNote === note.id ? "▲" : "🔍") }}</span>
              <span>{{ loadingDetail === note.id ? "AI 분석 중..." : (expandedNote === note.id ? "접기" : "AI 상세 설명 보기") }}</span>
            </button>
            <button
              v-if="noteDetails[note.id]"
              @click="saveNoteDetail(note)"
              class="flex items-center gap-1.5 text-xs text-gray-400 hover:text-velog-500 transition-colors"
            >
              <span>💾</span> MD 저장
            </button>
            <span v-if="!isConfigured" class="text-xs text-amber-500">API Key 필요</span>
          </div>
        </div>

        <!-- AI 상세 설명 패널 -->
        <div v-if="!selectMode && expandedNote === note.id && noteDetails[note.id]" class="border-t border-velog-100 bg-velog-50/30">
          <div class="p-6">
            <div class="flex items-center justify-between mb-4">
              <h3 class="font-bold text-velog-800 flex items-center gap-2">
                <span class="w-6 h-6 rounded bg-velog-500 text-white text-xs flex items-center justify-center">🤖</span>
                AI 상세 분석
              </h3>
              <button @click="downloadNoteDetail(note)" class="text-xs text-gray-400 hover:text-velog-500 flex items-center gap-1">
                <span>⬇️</span> 다운로드
              </button>
            </div>
            <div class="bg-white rounded-xl border border-velog-100 p-5">
              <MarkdownRenderer :content="noteDetails[note.id]" />
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- 저장 완료 토스트 -->
    <div v-if="savedFilename" class="fixed bottom-6 right-6 bg-white rounded-xl shadow-lg border border-velog-100 p-4 flex items-center gap-3 z-50">
      <span class="text-velog-500">✅</span>
      <div>
        <p class="text-sm font-semibold text-gray-900">저장 완료</p>
        <RouterLink :to="`/saved-files/${savedFilename}`" class="text-xs text-velog-600 hover:underline">파일 열기 →</RouterLink>
      </div>
      <button @click="savedFilename = null" class="text-gray-400 hover:text-gray-600 ml-2">✕</button>
    </div>

    <!-- 파일명 지정 저장 다이얼로그 -->
    <Teleport to="body">
      <Transition name="fade">
        <div v-if="showSaveDialog" class="fixed inset-0 z-50 flex items-center justify-center">
          <!-- 배경 오버레이 -->
          <div class="absolute inset-0 bg-black/40 backdrop-blur-sm" @click="showSaveDialog = false" />
          <!-- 다이얼로그 패널 -->
          <div class="relative bg-white rounded-2xl shadow-2xl p-6 w-full max-w-md mx-4 z-10">
            <h3 class="text-base font-bold text-gray-900 mb-1">📁 파일로 저장</h3>
            <p class="text-xs text-gray-400 mb-4">선택된 오답 {{ selectedIds.size }}개를 하나의 마크다운 파일로 저장합니다.</p>
            <label class="block text-xs font-semibold text-gray-600 mb-1.5">파일명</label>
            <div class="flex gap-2">
              <input
                ref="saveDialogInputRef"
                v-model="saveDialogFilename"
                type="text"
                class="flex-1 px-3 py-2 rounded-xl border border-gray-200 text-sm focus:outline-none focus:border-velog-400 focus:ring-2 focus:ring-velog-100"
                @keydown.enter="confirmSave"
                @keydown.escape="showSaveDialog = false"
              />
              <span class="py-2 text-sm text-gray-400 shrink-0">.md</span>
            </div>
            <div class="flex gap-2 mt-4 justify-end">
              <button @click="showSaveDialog = false" class="px-4 py-2 rounded-xl border border-gray-200 text-sm text-gray-600 hover:bg-gray-50 transition-colors">
                취소
              </button>
              <button
                @click="confirmSave"
                :disabled="!saveDialogFilename.trim() || saving"
                class="px-4 py-2 rounded-xl bg-velog-500 text-white text-sm font-medium hover:bg-velog-600 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
              >
                {{ saving ? '저장 중...' : '저장' }}
              </button>
            </div>
          </div>
        </div>
      </Transition>
    </Teleport>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, nextTick } from "vue";
import { useNotesStore } from "@/stores/notes";
import { useApiKeyStore } from "@/stores/apiKey";
import { useToast } from "@/composables/useToast";
import api from "@/services/api";
import EmptyState from "@/components/Common/EmptyState.vue";
import MarkdownRenderer from "@/components/Common/MarkdownRenderer.vue";

const LABELS = ["①", "②", "③", "④"];

const store = useNotesStore();
const apiStore = useApiKeyStore();
const { showToast } = useToast();

const loading = computed(() => store.loading);
const isConfigured = computed(() => apiStore.isConfigured);

const activeSubject = ref("");
const searchQuery = ref("");
const showImportantOnly = ref(false);
const expandedNote = ref(null);
const loadingDetail = ref(null);
const noteDetails = ref({});
const savedFilename = ref(null);

// ── 선택 다운로드 상태 ──────────────────────────────────────
const selectMode = ref(false);
const selectedIds = ref(new Set());
const showSaveDialog = ref(false);
const saveDialogFilename = ref("");
const saveDialogInputRef = ref(null);
const saving = ref(false);

const SUBJECTS = [
  { id: "audit",       name: "정보시스템 감리", icon: "🏛️" },
  { id: "biz_plan",    name: "사업계획",         icon: "📊" },
  { id: "system_arch", name: "시스템구조",        icon: "🖥️" },
  { id: "sw_eng",      name: "소프트웨어 공학",  icon: "⚙️" },
  { id: "security",    name: "보안",              icon: "🔒" },
  { id: "db",          name: "데이터베이스",      icon: "🗄️" },
];

const SUBJECT_ALIASES = Object.fromEntries(SUBJECTS.map(s => [s.id, s.name]));

const subjectTabs = computed(() => [
  { value: "", label: "전체", icon: "📋" },
  ...SUBJECTS.map(s => ({ value: s.id, label: s.name, icon: s.icon })),
]);

function matchesSubject(note) {
  if (!activeSubject.value) return true;
  return note.subject === activeSubject.value ||
    note.subject === SUBJECT_ALIASES[activeSubject.value];
}

function subjectCount(subjectId) {
  return store.items.filter(n =>
    n.subject === subjectId || n.subject === SUBJECT_ALIASES[subjectId]
  ).length;
}

function optionClass(note, i) {
  if (i === note.correct_answer) return "border-green-300 bg-green-50 text-green-800";
  if (i === note.selected_answer) return "border-red-300 bg-red-50 text-red-700";
  return "border-gray-100 bg-gray-50 text-gray-600";
}

const filteredNotes = computed(() => {
  let result = store.items;
  if (activeSubject.value) result = result.filter(n => matchesSubject(n));
  const q = searchQuery.value.trim().toLowerCase();
  if (q) result = result.filter(n =>
    (n.question_text || "").toLowerCase().includes(q) ||
    (n.chapter || "").toLowerCase().includes(q) ||
    (n.subject || "").toLowerCase().includes(q)
  );
  if (showImportantOnly.value) result = result.filter(n => n.is_important);
  return result;
});

// 선택 관련 computed
const allSelected = computed(() =>
  filteredNotes.value.length > 0 && filteredNotes.value.every(n => selectedIds.value.has(n.id))
);
const someSelected = computed(() =>
  filteredNotes.value.some(n => selectedIds.value.has(n.id))
);
const selectedNotes = computed(() =>
  filteredNotes.value.filter(n => selectedIds.value.has(n.id))
);

function resetFilters() {
  activeSubject.value = "";
  searchQuery.value = "";
  showImportantOnly.value = false;
}

onMounted(() => store.fetchNotes());

async function toggleImportant(note) {
  await store.toggleImportant(note.id);
}

function resolveNote(id) { store.resolveNote(id); }
function deleteNote(id) { store.deleteNote(id); }

async function toggleDetail(note) {
  if (expandedNote.value === note.id) { expandedNote.value = null; return; }
  if (noteDetails.value[note.id]) { expandedNote.value = note.id; return; }
  loadingDetail.value = note.id;
  try {
    const res = await api.notes.detail(note.id);
    noteDetails.value[note.id] = res.data.detail_markdown;
    expandedNote.value = note.id;
  } catch (e) {
    showToast("AI 분석 실패: " + (e.response?.data?.detail ?? e.message), "error");
  } finally {
    loadingDetail.value = null;
  }
}

function buildNoteMarkdown(note) {
  const detail = noteDetails.value[note.id] ?? "";
  let md = `# 오답 분석: ${note.question_text}\n\n`;
  md += `> 과목: ${note.subject} | 챕터: ${note.chapter}\n`;
  if (note.source_label) md += `> 출처: ${note.source_label}\n`;
  md += `\n`;
  if (note.options?.length) {
    note.options.forEach((opt, i) => {
      const mark = i === note.correct_answer ? " ✓ 정답" : i === note.selected_answer ? " ✗ 선택" : "";
      md += `${LABELS[i]} ${opt}${mark}\n`;
    });
    md += "\n";
  }
  if (note.explanation) md += `**해설:** ${note.explanation}\n\n`;
  if (note.key_summary) md += `**핵심요약:** ${note.key_summary}\n\n`;
  if (detail) md += `---\n\n${detail}`;
  return md;
}

async function saveNoteDetail(note) {
  try {
    const content = buildNoteMarkdown(note);
    const filename = `오답_${note.subject}_${note.chapter}_${Date.now()}`;
    const res = await api.files.save({ filename, content, file_type: "study" });
    savedFilename.value = res.data.filename;
  } catch (e) {
    showToast("저장 실패", "error");
  }
}

function downloadNoteDetail(note) {
  const content = buildNoteMarkdown(note);
  const blob = new Blob([content], { type: "text/markdown;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `오답_${note.subject}_${note.chapter}.md`;
  a.click();
  URL.revokeObjectURL(url);
}

// ── 선택 다운로드 기능 ──────────────────────────────────────

function toggleSelectMode() {
  selectMode.value = !selectMode.value;
  if (!selectMode.value) {
    // 선택 모드 해제 시 선택 초기화
    selectedIds.value = new Set();
  }
}

function toggleSelect(id) {
  // Set은 반응성을 위해 새 Set으로 교체합니다
  const next = new Set(selectedIds.value);
  if (next.has(id)) next.delete(id);
  else next.add(id);
  selectedIds.value = next;
}

function toggleSelectAll() {
  if (allSelected.value) {
    // 전체 해제
    const next = new Set(selectedIds.value);
    filteredNotes.value.forEach(n => next.delete(n.id));
    selectedIds.value = next;
  } else {
    // 전체 선택
    const next = new Set(selectedIds.value);
    filteredNotes.value.forEach(n => next.add(n.id));
    selectedIds.value = next;
  }
}

/** 선택된 노트들을 하나의 마크다운 문서로 만듭니다 */
function buildSelectedMarkdown() {
  const notes = selectedNotes.value;
  const now = new Date().toLocaleDateString("ko-KR", { year: "numeric", month: "2-digit", day: "2-digit" });
  let md = `# 오답노트 모음\n\n`;
  md += `> 총 **${notes.length}개** 오답 | 작성일: ${now}\n\n`;

  // 과목별 그룹 요약
  const subjects = [...new Set(notes.map(n => n.subject))];
  if (subjects.length > 1) {
    md += `## 포함 과목\n`;
    subjects.forEach(s => {
      const cnt = notes.filter(n => n.subject === s).length;
      md += `- ${s}: ${cnt}개\n`;
    });
    md += `\n`;
  }

  md += `---\n\n`;

  notes.forEach((note, idx) => {
    md += `## ${idx + 1}. ${note.question_text}\n\n`;
    md += `> **과목:** ${note.subject} | **챕터:** ${note.chapter}`;
    if (note.source_label) md += ` | **출처:** ${note.source_label}`;
    if (note.is_important) md += ` | ★ 중요`;
    md += `\n\n`;

    if (note.options?.length) {
      note.options.forEach((opt, i) => {
        const isCorrect = i === note.correct_answer;
        const isSelected = i === note.selected_answer;
        const mark = isCorrect ? " **✓ 정답**" : isSelected ? " ~~✗ 선택~~" : "";
        md += `${LABELS[i]} ${opt}${mark}\n`;
      });
      md += `\n`;
    } else if (note.selected_answer !== undefined) {
      md += `- 선택: ${note.selected_answer + 1}번 → 정답: ${note.correct_answer + 1}번\n\n`;
    }

    if (note.explanation) md += `**💡 해설:** ${note.explanation}\n\n`;
    if (note.key_summary) md += `**📌 핵심요약:** ${note.key_summary}\n\n`;

    // AI 상세 설명이 미리 로드된 경우 포함
    if (noteDetails.value[note.id]) {
      md += `<details>\n<summary>🤖 AI 상세 분석 펼치기</summary>\n\n`;
      md += noteDetails.value[note.id];
      md += `\n\n</details>\n\n`;
    }

    md += `---\n\n`;
  });

  return md;
}

/** 브라우저 직접 다운로드 */
function downloadSelected() {
  if (selectedIds.value.size === 0) return;
  const content = buildSelectedMarkdown();
  const blob = new Blob([content], { type: "text/markdown;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  const dateStr = new Date().toISOString().slice(0, 10);
  a.download = `오답노트_${selectedIds.value.size}개_${dateStr}.md`;
  a.click();
  URL.revokeObjectURL(url);
  showToast(`${selectedIds.value.size}개 오답 다운로드 완료`, "success");
}

/** 파일명 다이얼로그 열기 */
function openSaveDialog() {
  if (selectedIds.value.size === 0) return;
  const subjectPart = activeSubject.value ? `_${activeSubject.value}` : "";
  saveDialogFilename.value = `오답노트${subjectPart}_${selectedIds.value.size}개_${new Date().toISOString().slice(0, 10)}`;
  showSaveDialog.value = true;
  nextTick(() => saveDialogInputRef.value?.select());
}

/** 서버 저장 확정 */
async function confirmSave() {
  const name = saveDialogFilename.value.trim();
  if (!name) return;
  saving.value = true;
  try {
    const content = buildSelectedMarkdown();
    const res = await api.files.save({
      filename: name,
      content,
      file_type: "study",
      subject: activeSubject.value || "",
    });
    showSaveDialog.value = false;
    savedFilename.value = res.data.filename;
    showToast(`${res.data.filename} 저장 완료`, "success");
    // 저장 후 선택 모드 해제
    selectMode.value = false;
    selectedIds.value = new Set();
  } catch (e) {
    showToast("저장 실패: " + (e.response?.data?.detail ?? e.message), "error");
  } finally {
    saving.value = false;
  }
}
</script>

<style scoped>
.slide-down-enter-active,
.slide-down-leave-active {
  transition: all 0.2s ease;
}
.slide-down-enter-from,
.slide-down-leave-to {
  opacity: 0;
  transform: translateY(-8px);
}

.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.15s ease;
}
.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}
</style>
