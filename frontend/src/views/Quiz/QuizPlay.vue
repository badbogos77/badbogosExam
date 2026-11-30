<template>
  <div class="min-h-screen bg-gradient-to-br from-slate-50 to-indigo-50">
    <div v-if="!quiz" class="flex items-center justify-center h-64">
      <p class="text-gray-400">퀴즈 데이터가 없습니다. <RouterLink to="/quiz" class="text-indigo-500">돌아가기</RouterLink></p>
    </div>

    <div v-else class="max-w-3xl mx-auto px-6 py-8">
      <div class="bg-white rounded-2xl border border-gray-100 shadow-sm p-4 mb-6 flex items-center gap-4">
        <div>
          <p class="text-xs text-gray-400 font-medium uppercase tracking-wide">진도</p>
          <h2 class="text-lg font-bold text-gray-800">문제 {{ currentIndex + 1 }} / {{ totalQuestions }}</h2>
        </div>
        <ProgressBar class="flex-1" :current="currentIndex + 1" :total="totalQuestions" />
        <Timer :duration="quiz.time_limit" @timeup="handleTimeUp" class="shrink-0" />
      </div>

      <div class="flex gap-2 mb-4">
        <span :class="difficultyClass" class="text-xs px-3 py-1 rounded-full font-semibold">
          {{ difficultyLabel }}
        </span>
        <span class="text-xs px-3 py-1 rounded-full bg-indigo-50 text-indigo-600 font-medium">
          {{ currentQuestion?.chapter }}
        </span>
      </div>

      <QuestionCard
        v-if="currentQuestion"
        :question="currentQuestion"
        :selected-answer="answers[currentIndex]"
        @select="handleSelect"
        class="mb-6"
      />

      <div class="flex items-center justify-between">
        <button @click="prev" :disabled="currentIndex === 0" class="btn-secondary">← 이전</button>

        <div class="flex gap-1 flex-wrap justify-center max-w-xs">
          <button
            v-for="i in totalQuestions"
            :key="i"
            @click="goTo(i - 1)"
            :class="[
              'w-8 h-8 rounded-lg text-xs font-semibold transition-colors',
              currentIndex === i - 1 ? 'bg-indigo-500 text-white'
              : answers[i - 1] !== undefined ? 'bg-emerald-100 text-emerald-700'
              : 'bg-gray-100 text-gray-600 hover:bg-gray-200',
            ]"
          >{{ i }}</button>
        </div>

        <button v-if="currentIndex < totalQuestions - 1" @click="next" class="btn-primary">다음 →</button>
        <button v-else @click="submit" class="btn-success">제출하기 ✓</button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed } from "vue";
import { useRouter } from "vue-router";
import { useQuizStore } from "@/stores/quiz";
import { useToast } from "@/composables/useToast";
import QuestionCard from "@/components/Quiz/QuestionCard.vue";
import ProgressBar from "@/components/Quiz/ProgressBar.vue";
import Timer from "@/components/Quiz/Timer.vue";

const router = useRouter();
const quizStore = useQuizStore();
const { showToast } = useToast();

const quiz = computed(() => quizStore.currentQuiz);
const answers = computed(() => quizStore.answers);
const currentIndex = ref(0);
const totalQuestions = computed(() => quiz.value?.questions?.length ?? 0);
const currentQuestion = computed(() => quiz.value?.questions[currentIndex.value]);

const difficultyMap = { easy: { label: "쉬움", class: "bg-emerald-100 text-emerald-600" }, medium: { label: "보통", class: "bg-amber-100 text-amber-600" }, hard: { label: "어려움", class: "bg-red-100 text-red-600" } };
const difficultyLabel = computed(() => difficultyMap[currentQuestion.value?.difficulty]?.label ?? "보통");
const difficultyClass = computed(() => difficultyMap[currentQuestion.value?.difficulty]?.class ?? "");

function handleSelect(i) { quizStore.setAnswer(currentIndex.value, i); }
function prev() { if (currentIndex.value > 0) currentIndex.value--; }
function next() { if (currentIndex.value < totalQuestions.value - 1) currentIndex.value++; }
function goTo(i) { currentIndex.value = i; }
function handleTimeUp() { showToast("시간이 종료되었습니다!", "warning"); submit(); }

async function submit() {
  try {
    await quizStore.submitQuiz();
    router.push("/quiz/results");
  } catch (e) {
    showToast(e.response?.data?.detail ?? "제출 실패", "error");
  }
}
</script>
