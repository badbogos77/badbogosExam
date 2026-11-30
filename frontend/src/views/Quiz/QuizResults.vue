<template>
  <div class="max-w-2xl mx-auto px-6 py-8">
    <div v-if="result" class="space-y-6">

      <!-- 점수 카드 -->
      <div class="bg-white rounded-2xl border border-gray-100 shadow-sm p-8 text-center">
        <div class="text-6xl mb-4">{{ scoreEmoji }}</div>
        <h1 class="text-3xl font-bold text-gray-800 mb-2">{{ result.score }}점</h1>
        <p class="text-gray-500">{{ result.correct }} / {{ result.total }} 문제 정답</p>
        <div class="flex justify-center gap-6 mt-4 text-sm">
          <span class="text-green-600 font-medium">✓ 정답 {{ result.correct }}개</span>
          <span class="text-red-500 font-medium">✗ 오답 {{ result.total - result.correct }}개</span>
        </div>
      </div>

      <!-- 문제 별 결과 -->
      <div v-if="quizStore.currentQuiz?.questions?.length" class="bg-white rounded-2xl border border-gray-100 shadow-sm p-5">
        <h2 class="font-bold text-gray-800 mb-4 text-sm">📋 문제별 결과</h2>
        <div class="space-y-3">
          <div
            v-for="(q, i) in quizStore.currentQuiz.questions"
            :key="i"
            class="rounded-xl border p-3.5"
            :class="isCorrect(i) ? 'border-green-200 bg-green-50' : 'border-red-200 bg-red-50'"
          >
            <div class="flex items-start gap-3">
              <span
                class="shrink-0 w-7 h-7 rounded-full flex items-center justify-center text-xs font-bold"
                :class="isCorrect(i) ? 'bg-green-500 text-white' : 'bg-red-500 text-white'"
              >{{ isCorrect(i) ? '✓' : '✗' }}</span>
              <div class="flex-1 min-w-0">
                <p class="text-sm font-medium text-gray-800 leading-snug mb-1">{{ q.question }}</p>
                <div class="flex flex-wrap gap-2 text-xs">
                  <span class="text-gray-500">챕터: {{ q.chapter }}</span>
                  <span v-if="q.source_label" class="text-blue-500">📚 {{ q.source_label }}</span>
                </div>
                <div v-if="!isCorrect(i)" class="mt-2 space-y-1">
                  <p v-if="q.options?.length" class="text-xs text-red-600">
                    내 선택: {{ q.options[quizStore.answers[i]] ?? '미선택' }}
                  </p>
                  <p v-if="q.options?.length" class="text-xs text-green-700">
                    정답: {{ q.options[q.correct_answer] }}
                  </p>
                  <p v-if="q.key_summary" class="text-xs text-gray-600 italic mt-1">{{ q.key_summary }}</p>
                </div>
                <div class="mt-2 text-right">
                  <span v-if="q.deleted" class="text-xs text-gray-400">삭제한 문제입니다</span>
                  <button
                    v-else
                    @click="removeQuestion(q)"
                    :disabled="deleting !== null"
                    class="text-xs text-gray-400 hover:text-red-500 transition-colors disabled:opacity-40"
                  >{{ deleting === q ? "삭제 중..." : "이 문제 삭제" }}</button>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- 액션 버튼 -->
      <div class="flex gap-3">
        <RouterLink to="/quiz" class="btn-primary flex-1 text-center">🔄 다시 풀기</RouterLink>
        <RouterLink to="/notes" class="btn-secondary flex-1 text-center">📌 오답 확인</RouterLink>
        <RouterLink to="/" class="btn-secondary flex-1 text-center">🏠 홈으로</RouterLink>
      </div>
    </div>

    <div v-else class="text-center py-16">
      <p class="text-gray-400">결과 데이터가 없습니다.</p>
      <RouterLink to="/quiz" class="btn-primary mt-4 inline-block">돌아가기</RouterLink>
    </div>
  </div>
</template>

<script setup>
import { computed, shallowRef } from "vue";
import { useQuizStore } from "@/stores/quiz";
import { useToast } from "@/composables/useToast";
import api from "@/services/api";

const quizStore = useQuizStore();
const { showToast } = useToast();
const deleting = shallowRef(null); // 삭제 요청 중인 문제
const result = computed(() => quizStore.result);

const scoreEmoji = computed(() => {
  const s = result.value?.score ?? 0;
  if (s >= 90) return "🏆";
  if (s >= 70) return "🎉";
  if (s >= 50) return "📚";
  return "💪";
});

// 목록에서 빼지 않고 표시만 합니다 (답안 번호가 어긋나지 않게)
async function removeQuestion(q) {
  const title = q.question.length > 80 ? `${q.question.slice(0, 80)}…` : q.question;
  if (!window.confirm(
    `이 문제를 저장된 문제에서 삭제할까요?\n\n${title}\n\n다시 출제되지 않으며 되돌릴 수 없습니다.\n점수 기록과 오답노트는 남습니다.`)) return;
  deleting.value = q;
  try {
    await api.quiz.deleteQuestion(q.question);
    q.deleted = true;
    showToast("문제를 삭제했습니다.", "info");
  } catch (e) {
    if (e.response?.status === 404) q.deleted = true;
    showToast(typeof e.response?.data?.detail === "string" ? e.response.data.detail : "삭제 실패", "error");
  } finally {
    deleting.value = null;
  }
}

function isCorrect(i) {
  const q = quizStore.currentQuiz?.questions?.[i];
  return q && quizStore.answers[i] === q.correct_answer;
}
</script>
