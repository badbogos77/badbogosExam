<template>
  <div class="max-w-screen-xl mx-auto px-6 py-8">
    <!-- 브레드크럼 -->
    <div class="flex items-center gap-2 text-sm text-gray-400 mb-6">
      <RouterLink to="/saved-files" class="hover:text-velog-500 transition-colors">저장파일</RouterLink>
      <span>›</span>
      <span class="text-gray-700 font-medium truncate max-w-xs">{{ filename }}</span>
    </div>

    <!-- 로딩 -->
    <div v-if="loading" class="space-y-4">
      <div class="bg-white rounded-2xl border border-gray-100 p-6 animate-pulse">
        <div class="h-6 bg-gray-200 rounded w-1/3 mb-4" />
        <div v-for="i in 12" :key="i" class="h-4 bg-gray-100 rounded mb-2" :style="{ width: `${60 + Math.random() * 40}%` }" />
      </div>
    </div>

    <!-- 에러 -->
    <div v-else-if="error" class="text-center py-20">
      <p class="text-4xl mb-4">❌</p>
      <p class="text-gray-500 font-medium">{{ error }}</p>
      <RouterLink to="/saved-files" class="mt-4 inline-block btn-secondary text-sm">← 목록으로</RouterLink>
    </div>

    <div v-else class="flex items-start gap-8">
      <!-- 사이드바 -->
      <aside class="hidden xl:block w-52 shrink-0">
        <div class="bg-white rounded-2xl border border-gray-100 shadow-card p-4 sticky top-20 space-y-2">
          <p class="text-xs font-semibold text-gray-400 uppercase tracking-wider mb-3">파일 정보</p>
          <div class="text-xs text-gray-500 space-y-2 mb-4">
            <div class="flex items-center gap-2">
              <span>📅</span>
              <span>{{ formatDate(meta.created_at) }}</span>
            </div>
            <div class="flex items-center gap-2">
              <span>📦</span>
              <span>{{ formatSize(meta.size) }}</span>
            </div>
            <div class="flex items-center gap-2">
              <span>{{ meta.file_type === 'chat' ? '💬' : '📚' }}</span>
              <span>{{ meta.file_type === 'chat' ? '챗봇 대화' : '학습자료' }}</span>
            </div>
          </div>
          <hr class="border-gray-100">
          <button @click="downloadFile" class="flex items-center gap-2 w-full px-3 py-2 rounded-lg text-sm hover:bg-gray-50 transition-colors text-gray-600">
            <span>⬇️</span> 다운로드
          </button>
          <button @click="toggleRaw" class="flex items-center gap-2 w-full px-3 py-2 rounded-lg text-sm hover:bg-gray-50 transition-colors text-gray-600">
            <span>{{ showRaw ? '👁️' : '📄' }}</span>
            {{ showRaw ? '미리보기' : '원본 보기' }}
          </button>
          <RouterLink to="/saved-files" class="flex items-center gap-2 w-full px-3 py-2 rounded-lg text-sm hover:bg-gray-50 transition-colors text-gray-600">
            <span>📂</span> 목록으로
          </RouterLink>
        </div>
      </aside>

      <!-- 메인 콘텐츠 -->
      <div class="flex-1 min-w-0 space-y-5">
        <!-- 액션 바 -->
        <div class="bg-white rounded-2xl border border-gray-100 shadow-card px-5 py-3 flex items-center gap-3 flex-wrap">
          <span class="text-lg">{{ meta.file_type === 'chat' ? '💬' : '📚' }}</span>
          <p class="text-sm font-semibold text-gray-900 flex-1 truncate">{{ filename }}</p>
          <div class="flex items-center gap-2 xl:hidden">
            <span class="text-xs text-gray-400">{{ formatDate(meta.created_at) }}</span>
          </div>
          <button @click="toggleRaw" class="btn-outline text-sm">
            {{ showRaw ? '👁️ 미리보기' : '📄 원본 보기' }}
          </button>
          <button @click="downloadFile" class="btn-secondary text-sm">
            ⬇️ 다운로드
          </button>
          <RouterLink to="/saved-files" class="btn-secondary text-sm">
            ← 목록
          </RouterLink>
        </div>

        <!-- 마크다운 렌더링 뷰 -->
        <div v-if="!showRaw" class="bg-white rounded-2xl border border-gray-100 shadow-card p-6 lg:p-10">
          <MarkdownRenderer :content="content" />
        </div>

        <!-- 원본(Raw) 뷰 -->
        <div v-else class="bg-gray-900 rounded-2xl overflow-hidden shadow-card">
          <div class="flex items-center justify-between px-5 py-3 border-b border-gray-700">
            <span class="text-sm font-mono text-gray-400">{{ filename }}</span>
            <button @click="copyContent" class="text-xs text-gray-400 hover:text-velog-400 transition-colors flex items-center gap-1">
              <span>📋</span> 복사
            </button>
          </div>
          <pre class="p-5 text-sm text-gray-200 font-mono leading-relaxed overflow-x-auto whitespace-pre-wrap">{{ content }}</pre>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from "vue";
import { useRoute } from "vue-router";
import { useToast } from "@/composables/useToast";
import api from "@/services/api";
import MarkdownRenderer from "@/components/Common/MarkdownRenderer.vue";

const route = useRoute();
const { showToast } = useToast();

const filename = decodeURIComponent(route.params.filename);
const content = ref("");
const meta = ref({ file_type: "study", created_at: "", size: 0 });
const loading = ref(true);
const error = ref(null);
const showRaw = ref(false);

onMounted(async () => {
  try {
    const res = await api.files.content(filename);
    content.value = res.data.content;
    meta.value = {
      file_type: res.data.file_type || "study",
      created_at: res.data.created_at || "",
      size: res.data.size || 0,
    };
  } catch (e) {
    error.value = e.response?.status === 404 ? "파일을 찾을 수 없습니다." : "파일을 불러오는데 실패했습니다.";
  } finally {
    loading.value = false;
  }
});

function toggleRaw() { showRaw.value = !showRaw.value; }

function downloadFile() {
  const blob = new Blob([content.value], { type: "text/markdown;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

function copyContent() {
  navigator.clipboard.writeText(content.value).then(() => showToast("복사되었습니다!", "success"));
}

function formatDate(iso) {
  if (!iso) return "";
  return new Date(iso).toLocaleString("ko-KR", { dateStyle: "medium", timeStyle: "short" });
}

function formatSize(bytes) {
  if (!bytes) return "";
  if (bytes < 1024) return `${bytes}B`;
  return `${(bytes / 1024).toFixed(1)}KB`;
}
</script>
