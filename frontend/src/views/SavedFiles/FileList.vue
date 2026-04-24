<template>
  <div class="max-w-screen-xl mx-auto px-6 py-8">
    <!-- 헤더 -->
    <div class="flex items-center justify-between mb-6">
      <div>
        <h1 class="text-2xl font-bold text-gray-900">💾 저장된 파일</h1>
        <p class="text-sm text-gray-400 mt-1">학습자료 · 챗봇 대화 저장 파일 목록</p>
      </div>
      <span class="text-sm text-gray-400">{{ filteredFiles.length }}개</span>
    </div>

    <!-- 파일 유형 탭 -->
    <div class="flex gap-2 mb-3 flex-wrap">
      <button
        v-for="tab in typeTabs"
        :key="tab.value"
        @click="activeType = tab.value; fetchFiles()"
        class="px-4 py-2 rounded-xl text-sm font-medium transition-colors"
        :class="activeType === tab.value
          ? 'bg-velog-500 text-white shadow-sm'
          : 'bg-white text-gray-600 border border-gray-200 hover:border-velog-300'"
      >
        {{ tab.icon }} {{ tab.label }}
      </button>
    </div>

    <!-- 과목 필터 -->
    <div class="flex gap-2 mb-4 flex-wrap">
      <button
        v-for="sub in subjectTabs"
        :key="sub.value"
        @click="activeSubject = sub.value; fetchFiles()"
        class="px-3 py-1.5 rounded-lg text-xs font-medium transition-colors"
        :class="activeSubject === sub.value
          ? 'bg-gray-800 text-white'
          : 'bg-white text-gray-500 border border-gray-200 hover:border-gray-400'"
      >
        {{ sub.icon }} {{ sub.label }}
      </button>
    </div>

    <!-- 검색 + 중요 필터 -->
    <div class="flex gap-3 mb-6">
      <div class="relative flex-1">
        <span class="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400 pointer-events-none">🔍</span>
        <input
          v-model="searchQuery"
          type="text"
          placeholder="파일명으로 검색..."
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

    <!-- 로딩 -->
    <div v-if="loading" class="space-y-3">
      <div v-for="i in 5" :key="i" class="bg-white rounded-2xl border border-gray-100 p-5 animate-pulse flex gap-4">
        <div class="w-10 h-10 bg-gray-200 rounded-xl shrink-0" />
        <div class="flex-1">
          <div class="h-4 bg-gray-200 rounded w-1/2 mb-2" />
          <div class="h-3 bg-gray-100 rounded w-1/3" />
        </div>
      </div>
    </div>

    <!-- 빈 상태 (파일 없음) -->
    <div v-else-if="!files.length" class="text-center py-20">
      <p class="text-4xl mb-4">📭</p>
      <p class="text-gray-500 font-medium">저장된 파일이 없습니다</p>
      <p class="text-sm text-gray-400 mt-2">학습자료나 챗봇 대화를 MD로 저장해보세요</p>
      <div class="flex gap-3 justify-center mt-6">
        <RouterLink to="/study" class="btn-primary text-sm">📖 학습자료 가기</RouterLink>
        <RouterLink to="/chat" class="btn-secondary text-sm">💬 챗봇 가기</RouterLink>
      </div>
    </div>

    <!-- 검색/필터 결과 없음 -->
    <div v-else-if="!filteredFiles.length" class="text-center py-16">
      <p class="text-4xl mb-4">🔍</p>
      <p class="text-gray-500 font-medium">검색 결과가 없습니다</p>
      <p class="text-sm text-gray-400 mt-2">다른 검색어나 필터를 사용해보세요.</p>
      <button @click="resetFilters" class="mt-4 text-sm text-velog-500 hover:underline">
        필터 초기화
      </button>
    </div>

    <!-- 파일 목록 -->
    <div v-else class="space-y-3">
      <div
        v-for="file in filteredFiles"
        :key="file.filename"
        class="bg-white rounded-2xl border transition-all"
        :class="file.is_important
          ? 'border-yellow-300 shadow-[0_0_0_1px_#fde68a]'
          : 'border-gray-100 shadow-card hover:shadow-velog hover:border-velog-200'"
      >
        <div class="p-5 flex items-center gap-4">
          <div
            class="w-10 h-10 rounded-xl flex items-center justify-center shrink-0 text-xl"
            :class="file.file_type === 'chat' ? 'bg-blue-50' : 'bg-velog-50'"
          >
            {{ file.file_type === 'chat' ? '💬' : '📚' }}
          </div>
          <div class="flex-1 min-w-0">
            <p class="font-semibold text-gray-900 text-sm truncate">{{ file.filename }}</p>
            <div class="flex items-center gap-2 mt-1 flex-wrap">
              <span class="text-xs" :class="file.file_type === 'chat' ? 'text-blue-500' : 'text-velog-500'">
                {{ file.file_type === 'chat' ? '챗봇 대화' : '학습자료' }}
              </span>
              <span v-if="file.subject" class="text-xs px-2 py-0.5 bg-gray-100 text-gray-600 rounded-full">
                {{ subjectName(file.subject) }}
              </span>
              <span v-if="file.is_important" class="text-xs px-2 py-0.5 bg-yellow-50 text-yellow-600 rounded-full font-medium">
                ★ 중요
              </span>
              <span class="text-xs text-gray-400">{{ formatDate(file.created_at) }}</span>
              <span class="text-xs text-gray-400">{{ formatSize(file.size) }}</span>
            </div>
          </div>
          <div class="flex items-center gap-1.5 shrink-0">
            <!-- 중요 토글 -->
            <button
              @click="toggleImportant(file)"
              class="text-xl leading-none px-2 py-1.5 rounded-lg transition-all hover:bg-yellow-50 hover:scale-110 focus:outline-none"
              :class="file.is_important ? 'text-yellow-400' : 'text-gray-200 hover:text-yellow-300'"
              :title="file.is_important ? '중요 해제' : '중요 표시'"
            >★</button>
            <RouterLink
              :to="`/saved-files/${encodeURIComponent(file.filename)}`"
              class="px-3 py-1.5 text-sm font-medium bg-velog-50 text-velog-600 rounded-lg hover:bg-velog-100 transition-colors"
            >
              열기
            </RouterLink>
            <button @click="downloadFile(file)" class="px-2 py-1.5 text-sm text-gray-400 hover:text-gray-600 rounded-lg hover:bg-gray-50 transition-colors">
              ⬇️
            </button>
            <button @click="confirmDelete(file)" class="px-2 py-1.5 text-sm text-red-400 hover:text-red-600 rounded-lg hover:bg-red-50 transition-colors">
              🗑️
            </button>
          </div>
        </div>
      </div>
    </div>

    <!-- 삭제 확인 모달 -->
    <div v-if="deleteTarget" class="fixed inset-0 bg-black/30 flex items-center justify-center z-50 p-4" @click.self="deleteTarget = null">
      <div class="bg-white rounded-2xl shadow-xl p-6 max-w-sm w-full">
        <p class="text-xl mb-2">🗑️</p>
        <h3 class="font-bold text-gray-900 mb-2">파일 삭제</h3>
        <p class="text-sm text-gray-500 mb-4">
          <span class="font-mono text-xs bg-gray-100 px-2 py-1 rounded">{{ deleteTarget.filename }}</span><br>
          파일을 삭제하면 복구할 수 없습니다.
        </p>
        <div class="flex gap-3">
          <button @click="doDelete()" class="flex-1 px-4 py-2 bg-red-500 hover:bg-red-600 text-white text-sm font-semibold rounded-xl transition-colors">삭제</button>
          <button @click="deleteTarget = null" class="flex-1 btn-secondary text-sm">취소</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from "vue";
import api from "@/services/api";
import { useToast } from "@/composables/useToast";

const { showToast } = useToast();
const files = ref([]);
const loading = ref(true);
const activeType = ref("");
const activeSubject = ref("");
const searchQuery = ref("");
const showImportantOnly = ref(false);
const deleteTarget = ref(null);

const SUBJECTS = [
  { id: "audit",       name: "정보시스템 감리", icon: "🏛️" },
  { id: "biz_plan",    name: "사업계획",         icon: "📊" },
  { id: "system_arch", name: "시스템구조",        icon: "🖥️" },
  { id: "sw_eng",      name: "소프트웨어 공학",  icon: "⚙️" },
  { id: "security",    name: "보안",              icon: "🔒" },
  { id: "db",          name: "데이터베이스",      icon: "🗄️" },
];

const typeTabs = [
  { value: "",      label: "전체",      icon: "📂" },
  { value: "study", label: "학습자료",  icon: "📚" },
  { value: "chat",  label: "챗봇 대화", icon: "💬" },
];

const subjectTabs = computed(() => [
  { value: "", label: "전체 과목", icon: "🗂️" },
  ...SUBJECTS.map(s => ({ value: s.id, label: s.name, icon: s.icon })),
]);

function subjectName(id) {
  return SUBJECTS.find(s => s.id === id)?.name ?? id;
}

const filteredFiles = computed(() => {
  let result = files.value;

  const q = searchQuery.value.trim().toLowerCase();
  if (q) {
    result = result.filter(f => f.filename.toLowerCase().includes(q));
  }

  if (showImportantOnly.value) {
    result = result.filter(f => f.is_important);
  }

  return result;
});

function resetFilters() {
  searchQuery.value = "";
  showImportantOnly.value = false;
}

onMounted(() => fetchFiles());

async function fetchFiles() {
  loading.value = true;
  const res = await api.files.list(
    activeType.value || null,
    activeSubject.value || null,
  ).catch(() => ({ data: [] }));
  files.value = res.data;
  loading.value = false;
}

async function toggleImportant(file) {
  try {
    const res = await api.files.toggleImportant(file.filename);
    file.is_important = res.data.is_important;
  } catch (e) {
    showToast("처리 실패", "error");
  }
}

async function downloadFile(file) {
  const res = await api.files.content(file.filename).catch(() => null);
  if (!res) { showToast("파일을 불러올 수 없습니다.", "error"); return; }
  const blob = new Blob([res.data.content], { type: "text/markdown;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = file.filename;
  a.click();
  URL.revokeObjectURL(url);
}

function confirmDelete(file) {
  deleteTarget.value = file;
}

async function doDelete() {
  if (!deleteTarget.value) return;
  await api.files.delete(deleteTarget.value.filename).catch(() => {});
  files.value = files.value.filter(f => f.filename !== deleteTarget.value.filename);
  deleteTarget.value = null;
  showToast("삭제되었습니다.", "success");
}

function formatDate(iso) {
  if (!iso) return "";
  return new Date(iso).toLocaleString("ko-KR", { dateStyle: "short", timeStyle: "short" });
}

function formatSize(bytes) {
  if (!bytes) return "";
  if (bytes < 1024) return `${bytes}B`;
  return `${(bytes / 1024).toFixed(1)}KB`;
}
</script>
