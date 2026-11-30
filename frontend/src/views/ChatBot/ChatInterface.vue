<template>
  <div class="max-w-screen-xl mx-auto w-full flex flex-col h-[calc(100vh-56px)]">
    <!-- 채팅 헤더 -->
    <div class="bg-white border-b border-gray-100 px-6 py-3 flex items-center gap-3 shadow-sm">
      <div class="w-9 h-9 rounded-full bg-velog-100 grid place-items-center text-lg shrink-0">🤖</div>
      <div class="flex-1 min-w-0">
        <p class="font-bold text-gray-900 text-sm">정보처리감리사 학습 도우미</p>
        <p class="text-xs text-gray-400">로컬 AI (Ollama)</p>
      </div>
      <select
        v-model="selectedSubject"
        class="text-sm border border-gray-200 rounded-lg px-3 py-1.5 bg-white focus:ring-2 focus:ring-velog-300 focus:border-velog-400 outline-none"
      >
        <option value="">전체 과목</option>
        <option v-for="s in subjects" :key="s.id" :value="s.id">{{ s.name }}</option>
      </select>
      <button
        v-if="messages.length > 0"
        @click="openSaveChatMdDialog"
        :disabled="saving"
        class="flex items-center gap-1.5 px-3 py-1.5 text-sm font-medium border border-velog-300 text-velog-600 hover:bg-velog-50 rounded-lg transition-colors disabled:opacity-50"
        title="대화 내용 MD 저장"
      >
        <span>💾</span>
        <span class="hidden sm:inline">{{ saving ? "저장 중..." : "MD 저장" }}</span>
      </button>
      <button
        v-if="messages.length > 0"
        @click="downloadChatMd"
        class="flex items-center gap-1.5 px-3 py-1.5 text-sm font-medium border border-gray-200 text-gray-600 hover:bg-gray-50 rounded-lg transition-colors"
        title="대화 내용 다운로드"
      >
        <span>⬇️</span>
        <span class="hidden sm:inline">다운로드</span>
      </button>
    </div>

    <!-- 메시지 영역 -->
    <div ref="scrollEl" class="flex-1 overflow-y-auto p-6 space-y-4 bg-gray-50">
      <EmptyState
        v-if="!messages.length"
        icon="💭"
        title="무엇이든 물어보세요!"
        :hints="hints"
        @hint="sendMessage"
      />
      <template v-for="msg in messages" :key="msg.id">
        <!-- 사용자 메시지 -->
        <div v-if="msg.role === 'user'" class="flex justify-end">
          <div class="bg-velog-500 text-white rounded-2xl rounded-tr-none px-4 py-3 shadow-sm max-w-2xl">
            <p class="text-sm leading-relaxed whitespace-pre-wrap">{{ msg.content }}</p>
          </div>
        </div>
        <!-- AI 메시지 -->
        <div v-else class="flex gap-3">
          <div class="w-8 h-8 rounded-full bg-velog-100 grid place-items-center text-sm shrink-0 mt-1">🤖</div>
          <div class="bg-white rounded-2xl rounded-tl-none px-4 py-3 shadow-sm border border-gray-100 max-w-3xl flex-1">
            <MarkdownRenderer :content="msg.content" />

            <!-- 답변 근거 -->
            <div v-if="msg.evidence" class="mt-3 pt-3 border-t border-gray-50 space-y-2">
              <span
                v-if="msg.evidence.type === 'exam'"
                class="inline-block text-xs font-semibold px-2.5 py-1 rounded-full border bg-velog-50 border-velog-200 text-velog-700"
              >🟢 관련 기출 {{ msg.evidence.sources.length }}개 회차 참고</span>
              <span
                v-else-if="msg.evidence.type === 'web'"
                class="inline-block text-xs font-semibold px-2.5 py-1 rounded-full border bg-blue-50 border-blue-200 text-blue-700"
              >🔵 웹 검색 {{ msg.evidence.sources.length }}건 참고</span>
              <span
                v-else
                class="inline-block text-xs font-semibold px-2.5 py-1 rounded-full border bg-red-50 border-red-200 text-red-600"
              >🔴 근거 자료 없음</span>
              <template v-if="msg.evidence.type === 'exam'">
                <details v-for="(src, i) in msg.evidence.sources" :key="src.label">
                  <summary class="text-xs text-gray-500 cursor-pointer hover:text-velog-500 select-none">
                    [{{ i + 1 }}] {{ src.label }} · 일치: {{ src.keywords.join(", ") }}
                  </summary>
                  <div class="mt-1 p-2.5 bg-gray-50 rounded-lg text-xs text-gray-500 leading-relaxed border-l-2 border-velog-200 whitespace-pre-wrap">{{ src.excerpt }}</div>
                </details>
                <p class="text-xs text-gray-400">※ 발췌는 관련 문제일 뿐이며 답변의 정확성을 보증하지 않습니다.</p>
              </template>
              <template v-else-if="msg.evidence.type === 'web'">
                <p v-for="(src, i) in msg.evidence.sources" :key="src.url" class="text-xs truncate">
                  <span class="text-gray-400">[{{ i + 1 }}] </span>
                  <a :href="src.url" target="_blank" rel="noopener noreferrer" class="text-blue-600 hover:underline">{{ src.title || src.url }}</a>
                </p>
                <p class="text-xs text-gray-400">※ 웹 자료의 정확성은 확인되지 않았습니다.</p>
              </template>
            </div>

            <!-- 할루시네이션·관련성 평가 -->
            <div v-if="msg.evaluation" class="mt-3 pt-3 border-t border-gray-50">
              <EvaluationPanel :evaluation="msg.evaluation" />
            </div>

            <div class="flex items-center gap-2 mt-2 pt-2 border-t border-gray-50">
              <button @click="copyMessage(msg.content)" class="text-xs text-gray-400 hover:text-velog-500 transition-colors flex items-center gap-1">
                <span>📋</span> 복사
              </button>
              <button @click="openSaveSingleMessageDialog(msg)" class="text-xs text-gray-400 hover:text-velog-500 transition-colors flex items-center gap-1">
                <span>💾</span> MD 저장
              </button>
            </div>
          </div>
        </div>
      </template>

      <!-- 스트리밍 메시지 -->
      <div v-if="isStreaming" class="flex gap-3">
        <div class="w-8 h-8 rounded-full bg-velog-100 grid place-items-center text-sm shrink-0 mt-1">🤖</div>
        <div class="bg-white rounded-2xl rounded-tl-none px-4 py-3 shadow-sm border border-gray-100 max-w-3xl flex-1">
          <MarkdownRenderer :content="streamingText" />
          <span class="animate-pulse text-velog-400">▌</span>
        </div>
      </div>
      <ThinkingIndicator v-if="thinking && !isStreaming" />
    </div>

    <!-- 입력 영역 -->
    <div class="bg-white border-t border-gray-100 px-4 py-3">
      <label class="flex items-center justify-center gap-2 text-xs text-gray-500 mb-2 cursor-pointer">
        <input v-model="webSearch" type="checkbox" class="accent-velog-500" />
        <span>웹 검색 허용 — 기출에서 못 찾은 시험 관련 질문이 외부 검색 서비스(Tavily)로 전송됩니다. 개인정보를 넣지 마세요.</span>
      </label>
      <InputArea
        @send="sendMessage"
        :disabled="isStreaming || thinking"
        placeholder="질문을 입력하세요 (Enter 전송)"
      />
    </div>

    <!-- 파일명 입력 모달 -->
    <div v-if="showSaveDialog" class="fixed inset-0 bg-black/30 flex items-center justify-center z-50 p-4" @click.self="showSaveDialog = false">
      <div class="bg-white rounded-2xl shadow-xl p-6 max-w-sm w-full">
        <h3 class="font-bold text-gray-900 mb-1">파일명 입력</h3>
        <p class="text-xs text-gray-400 mb-3">* .md 확장자는 자동으로 추가됩니다</p>
        <input
          v-model="saveDialogFilename"
          ref="saveDialogInput"
          type="text"
          class="w-full border border-gray-200 rounded-lg px-3 py-2 text-sm font-mono focus:ring-2 focus:ring-velog-300 focus:border-velog-400 outline-none mb-4"
          placeholder="파일명 입력 (.md 제외)"
          @keydown.enter="confirmSave"
        />
        <div class="flex gap-3">
          <button @click="confirmSave" :disabled="!saveDialogFilename.trim() || saving" class="btn-primary text-sm flex-1 disabled:opacity-50">
            {{ saving ? "저장 중..." : "저장" }}
          </button>
          <button @click="showSaveDialog = false" class="btn-secondary text-sm flex-1">취소</button>
        </div>
      </div>
    </div>

    <!-- 저장 완료 모달 -->
    <div v-if="savedFilename" class="fixed inset-0 bg-black/30 flex items-center justify-center z-50 p-4" @click.self="savedFilename = null">
      <div class="bg-white rounded-2xl shadow-xl p-6 max-w-sm w-full">
        <p class="text-xl mb-2">✅</p>
        <h3 class="font-bold text-gray-900 mb-2">저장 완료!</h3>
        <p class="text-sm text-gray-500 mb-4">
          <span class="font-mono text-velog-700 text-xs">{{ savedFilename }}</span>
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
import { ref, reactive, nextTick, onMounted } from "vue";
import { useStreamChat } from "@/composables/useStreamChat";
import { useToast } from "@/composables/useToast";
import api from "@/services/api";
import MessageBubble from "@/components/Chat/MessageBubble.vue";
import ThinkingIndicator from "@/components/Chat/ThinkingIndicator.vue";
import InputArea from "@/components/Chat/InputArea.vue";
import EmptyState from "@/components/Common/EmptyState.vue";
import MarkdownRenderer from "@/components/Common/MarkdownRenderer.vue";
import EvaluationPanel from "@/components/Common/EvaluationPanel.vue";

const { isStreaming, streamingText, streamMessage } = useStreamChat();
const { showToast } = useToast();

const messages = ref([]);
const thinking = ref(false);
const selectedSubject = ref("");
const webSearch = ref(false); // 기본 꺼짐: 허용한 경우에만 외부 검색
const scrollEl = ref(null);
const subjects = ref([]);
const saving = ref(false);
const savedFilename = ref(null);
const showSaveDialog = ref(false);
const saveDialogFilename = ref("");
const saveDialogInput = ref(null);
const pendingSaveContent = ref("");

const hints = [
  "정보시스템 감리의 목적과 범위는?",
  "감리 계획서에 포함되어야 할 항목은?",
  "CBD 방법론의 특징을 설명해주세요",
  "정보보안 3요소(CIA)란 무엇인가요?",
  "트랜잭션의 ACID 속성이란?",
  "OSI 7계층 각 계층의 역할은?",
];

onMounted(async () => {
  const res = await api.study.getSubjects().catch(() => ({ data: [] }));
  subjects.value = res.data;
});

async function sendMessage(text) {
  messages.value.push({ id: Date.now(), role: "user", content: text, timestamp: new Date() });
  thinking.value = true;
  await nextTick();
  scrollToBottom();

  let answer = null;
  try {
    await streamMessage(text, selectedSubject.value, null, {
      webSearch: webSearch.value,
      onToken: () => scrollToBottom(),
      // 답변이 끝나면 바로 목록에 남기고 입력창을 풀어 줍니다
      onDone: (content) => {
        answer = reactive({
          id: Date.now() + 1,
          role: "assistant",
          content,
          timestamp: new Date(),
          evidence: null,
          evaluation: null,
        });
        messages.value.push(answer);
        thinking.value = false;
        nextTick(scrollToBottom);
      },
      onMetadata: (meta) => {
        if (!answer) return;
        answer.evidence = meta.evidence ?? null;
        answer.evaluation = meta.evaluation ?? null;
      },
    });
  } catch (e) {
    showToast(e.message, "error");
  } finally {
    // 답변을 이미 확정했다면 다음 질문의 상태일 수 있으므로 바꾸지 않습니다
    if (!answer) thinking.value = false;
    await nextTick();
    scrollToBottom();
  }
}

function buildChatMarkdown(msgs = null) {
  const target = msgs ?? messages.value;
  const now = new Date().toLocaleString("ko-KR");
  let md = `# 정보처리감리사 학습 대화 기록\n\n`;
  md += `> 저장일시: ${now}`;
  if (selectedSubject.value) md += ` | 과목: ${selectedSubject.value}`;
  md += `\n\n---\n\n`;
  target.forEach(msg => {
    if (msg.role === "user") {
      md += `## 🙋 질문\n\n${msg.content}\n\n`;
    } else {
      md += `## 🤖 답변\n\n${msg.content}\n\n---\n\n`;
    }
  });
  return md;
}

function openSaveChatMdDialog() {
  pendingSaveContent.value = buildChatMarkdown();
  saveDialogFilename.value = `chat_${new Date().toISOString().slice(0, 19).replace(/[T:]/g, "-")}`;
  showSaveDialog.value = true;
  nextTick(() => saveDialogInput.value?.select());
}

function openSaveSingleMessageDialog(msg) {
  pendingSaveContent.value = buildChatMarkdown([msg]);
  saveDialogFilename.value = `chat_answer_${new Date().toISOString().slice(0, 19).replace(/[T:]/g, "-")}`;
  showSaveDialog.value = true;
  nextTick(() => saveDialogInput.value?.select());
}

async function confirmSave() {
  if (!saveDialogFilename.value.trim() || saving.value) return;
  saving.value = true;
  showSaveDialog.value = false;
  try {
    const res = await api.files.save({
      filename: saveDialogFilename.value.trim(),
      content: pendingSaveContent.value,
      file_type: "chat",
    });
    savedFilename.value = res.data.filename;
  } catch (e) {
    showToast("저장 실패: " + (e.response?.data?.detail ?? e.message), "error");
  } finally {
    saving.value = false;
  }
}

function downloadChatMd() {
  const content = buildChatMarkdown();
  const blob = new Blob([content], { type: "text/markdown;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `chat_${Date.now()}.md`;
  a.click();
  URL.revokeObjectURL(url);
}

function copyMessage(text) {
  navigator.clipboard.writeText(text).then(() => showToast("복사되었습니다!", "success"));
}

function scrollToBottom() {
  if (scrollEl.value) scrollEl.value.scrollTop = scrollEl.value.scrollHeight;
}
</script>
