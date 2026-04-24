<template>
  <div class="max-w-screen-xl mx-auto px-6 py-8">
    <!-- 브레드크럼 -->
    <div class="flex items-center gap-2 text-sm text-gray-400 mb-6">
      <RouterLink to="/study" class="hover:text-velog-500">학습자료</RouterLink>
      <span>›</span>
      <RouterLink :to="`/study/${$route.params.subjectId}`" class="hover:text-velog-500">{{ material?.subject }}</RouterLink>
      <span>›</span>
      <span class="text-gray-700 font-medium">{{ material?.chapter }}</span>
    </div>

    <!-- 로딩 -->
    <div v-if="loading">
      <div class="bg-white rounded-2xl border border-gray-100 p-8 animate-pulse">
        <div class="h-6 bg-gray-200 rounded w-1/3 mb-4" />
        <div class="h-4 bg-gray-100 rounded w-full mb-2" v-for="i in 8" :key="i" />
      </div>
    </div>

    <div v-else-if="material" class="flex items-start gap-8">
      <!-- 사이드바 -->
      <aside class="hidden xl:block w-52 shrink-0">
        <div class="bg-white rounded-2xl border border-gray-100 shadow-card p-4 sticky top-28 space-y-2">
          <p class="text-xs font-semibold text-gray-400 uppercase tracking-wider mb-3">이 문서</p>
          <button @click="toggleBookmark" class="flex items-center gap-2 w-full px-3 py-2 rounded-lg text-sm hover:bg-gray-50 transition-colors text-gray-600">
            <span>{{ material.bookmarked ? "🔖" : "📎" }}</span>
            <span>{{ material.bookmarked ? "북마크됨" : "북마크" }}</span>
          </button>
          <button @click="saveMdFile" :disabled="saving" class="flex items-center gap-2 w-full px-3 py-2 rounded-lg text-sm hover:bg-velog-50 hover:text-velog-600 transition-colors text-gray-600 disabled:opacity-50">
            <span>💾</span>
            <span>{{ saving ? "저장 중..." : "MD 저장" }}</span>
          </button>
          <button @click="downloadMd" class="flex items-center gap-2 w-full px-3 py-2 rounded-lg text-sm hover:bg-gray-50 transition-colors text-gray-600">
            <span>⬇️</span>
            <span>파일 다운로드</span>
          </button>
          <RouterLink to="/saved-files" class="flex items-center gap-2 w-full px-3 py-2 rounded-lg text-sm hover:bg-gray-50 transition-colors text-gray-600">
            <span>📂</span>
            <span>저장파일 목록</span>
          </RouterLink>
        </div>
      </aside>

      <!-- 메인 콘텐츠 -->
      <div class="flex-1 min-w-0 space-y-5">
        <!-- 헤더 카드 -->
        <div class="bg-white rounded-2xl border border-gray-100 shadow-card p-6">
          <div class="flex items-start justify-between mb-3">
            <div>
              <div class="flex gap-2 mb-2">
                <span class="tag-green">{{ material.subject }}</span>
                <span class="tag-gray">{{ material.chapter }}</span>
              </div>
              <h1 class="text-2xl font-bold text-gray-900">{{ material.chapter }}</h1>
            </div>
            <!-- 모바일 버튼들 -->
            <div class="flex gap-2 xl:hidden">
              <button @click="toggleBookmark" class="text-xl" :title="material.bookmarked ? '북마크 해제' : '북마크'">
                {{ material.bookmarked ? "🔖" : "📎" }}
              </button>
              <button @click="saveMdFile" :disabled="saving" class="text-xl" title="MD 저장">💾</button>
              <button @click="downloadMd" class="text-xl" title="파일 다운로드">⬇️</button>
            </div>
          </div>
          <p class="text-gray-600 leading-relaxed text-sm">{{ material.content?.summary }}</p>

          <!-- 신뢰도 + 출처 -->
          <div v-if="material.content?.confidence?.score !== undefined" class="mt-4 pt-4 border-t border-gray-50">
            <div class="flex items-center gap-3 flex-wrap mb-2">
              <ConfidenceBadge :confidence="material.content.confidence" />
              <span class="text-xs text-gray-400">Tavily 웹 검색 기반 AI 정리</span>
            </div>
            <div v-if="material.content.search_sources?.length" class="space-y-1">
              <p class="text-xs font-semibold text-gray-400 mb-1">검색 출처</p>
              <div v-for="(src, i) in material.content.search_sources" :key="i" class="flex items-start gap-1.5">
                <span class="text-xs text-gray-300 shrink-0">{{ i + 1 }}.</span>
                <a
                  v-if="src.url"
                  :href="src.url"
                  target="_blank"
                  rel="noopener"
                  class="text-xs text-velog-500 hover:underline truncate"
                >{{ src.title || src.url }}</a>
              </div>
            </div>
          </div>

          <!-- AI 품질 평가 (할루시네이션·관련성) -->
          <div v-if="material.content?.evaluation?.overall" class="mt-3 pt-3 border-t border-gray-50">
            <EvaluationPanel :evaluation="material.content.evaluation" />
          </div>
        </div>

        <!-- 마크다운 본문 -->
        <div v-if="material.content?.organized_content" class="bg-white rounded-2xl border border-gray-100 shadow-card p-6 lg:p-8">
          <MarkdownRenderer :content="material.content.organized_content" />
        </div>

        <!-- 핵심 개념 (organized_content 없을 때 폴백) -->
        <div v-else-if="material.content?.key_concepts?.length" class="bg-white rounded-2xl border border-gray-100 shadow-card p-6">
          <h2 class="font-bold text-gray-800 mb-4 flex items-center gap-2">
            <span class="w-6 h-6 rounded bg-velog-500 text-white text-xs flex items-center justify-center">🔑</span>
            핵심 개념
          </h2>
          <ul class="space-y-2">
            <li v-for="(c, i) in material.content.key_concepts" :key="i" class="flex gap-3 text-sm text-gray-700 p-3 rounded-xl bg-gray-50 hover:bg-velog-50 transition-colors">
              <span class="text-velog-500 font-bold shrink-0 mt-0.5">{{ i + 1 }}.</span>
              <span>{{ c }}</span>
            </li>
          </ul>
        </div>

        <!-- 예시 문제 -->
        <div v-if="material.content?.examples?.length" class="bg-white rounded-2xl border border-gray-100 shadow-card p-6">
          <h2 class="font-bold text-gray-800 mb-4 flex items-center gap-2">
            <span class="w-6 h-6 rounded bg-velog-500 text-white text-xs flex items-center justify-center">📝</span>
            예시 문제
          </h2>
          <div v-for="(ex, i) in material.content.examples" :key="i" class="mb-4 rounded-xl overflow-hidden border border-gray-100">
            <div class="bg-gray-50 px-4 py-3 border-b border-gray-100">
              <p class="text-sm font-semibold text-gray-800">Q{{ i + 1 }}. {{ ex.question }}</p>
            </div>
            <div class="px-4 py-3">
              <p class="text-sm text-velog-700"><span class="font-semibold">A.</span> {{ ex.answer }}</p>
            </div>
          </div>
        </div>

        <!-- 하단 액션 -->
        <div class="bg-white rounded-2xl border border-gray-100 shadow-card p-5 flex flex-wrap gap-3">
          <button @click="saveMdFile" :disabled="saving" class="btn-primary flex items-center gap-2">
            <span>💾</span>
            <span>{{ saving ? "저장 중..." : "MD 파일로 저장" }}</span>
          </button>
          <button @click="downloadMd" class="btn-secondary flex items-center gap-2">
            <span>⬇️</span>
            <span>로컬 다운로드</span>
          </button>
          <RouterLink to="/saved-files" class="btn-outline flex items-center gap-2">
            <span>📂</span>
            <span>저장파일 보기</span>
          </RouterLink>
        </div>
      </div>
    </div>

    <!-- 저장 완료 모달 -->
    <div v-if="savedFilename" class="fixed inset-0 bg-black/30 flex items-center justify-center z-50 p-4" @click.self="savedFilename = null">
      <div class="bg-white rounded-2xl shadow-xl p-6 max-w-sm w-full">
        <p class="text-xl mb-2">✅</p>
        <h3 class="font-bold text-gray-900 mb-2">저장 완료!</h3>
        <p class="text-sm text-gray-500 mb-4">
          <span class="font-mono text-velog-700 text-xs">{{ savedFilename }}</span> 으로 저장되었습니다.
        </p>
        <div class="flex gap-3">
          <RouterLink :to="`/saved-files/${savedFilename}`" class="btn-primary text-sm flex-1 text-center">
            파일 열기
          </RouterLink>
          <button @click="savedFilename = null" class="btn-secondary text-sm flex-1">닫기</button>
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
import LoadingSkeleton from "@/components/Common/LoadingSkeleton.vue";
import MarkdownRenderer from "@/components/Common/MarkdownRenderer.vue";
import ConfidenceBadge from "@/components/Common/ConfidenceBadge.vue";
import EvaluationPanel from "@/components/Common/EvaluationPanel.vue";

const route = useRoute();
const { showToast } = useToast();

const material = ref(null);
const loading = ref(true);
const saving = ref(false);
const savedFilename = ref(null);

onMounted(async () => {
  const res = await api.study.getMaterialDetail(route.params.chapterId).catch(() => null);
  material.value = res?.data ?? null;
  loading.value = false;
});

async function toggleBookmark() {
  if (!material.value) return;
  const res = await api.study.toggleBookmark(material.value.id);
  material.value.bookmarked = res.data.bookmarked;
}

function buildMarkdown() {
  if (!material.value) return "";
  const m = material.value;
  const c = m.content || {};
  let md = `# ${m.chapter}\n\n`;
  md += `> 과목: ${m.subject} | 생성일: ${m.created_at?.slice(0, 10) ?? ""}\n\n`;
  if (c.summary) md += `## 요약\n\n${c.summary}\n\n`;
  if (c.organized_content) md += `${c.organized_content}\n\n`;
  if (c.key_concepts?.length) {
    md += `## 핵심 개념\n\n`;
    c.key_concepts.forEach((k, i) => { md += `${i + 1}. ${k}\n`; });
    md += "\n";
  }
  if (c.examples?.length) {
    md += `## 예시 문제\n\n`;
    c.examples.forEach((ex, i) => {
      md += `### Q${i + 1}. ${ex.question}\n\n**정답:** ${ex.answer}\n\n`;
    });
  }
  return md;
}

async function saveMdFile() {
  saving.value = true;
  try {
    const content = buildMarkdown();
    const filename = `${material.value.subject}_${material.value.chapter}_${Date.now()}`;
    const res = await api.files.save({ filename, content, file_type: "study", subject: material.value.subject_id ?? material.value.subject });
    savedFilename.value = res.data.filename;
  } catch (e) {
    showToast("저장 실패: " + (e.response?.data?.detail ?? e.message), "error");
  } finally {
    saving.value = false;
  }
}

function downloadMd() {
  const content = buildMarkdown();
  const blob = new Blob([content], { type: "text/markdown;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `${material.value?.subject}_${material.value?.chapter}.md`;
  a.click();
  URL.revokeObjectURL(url);
}
</script>
