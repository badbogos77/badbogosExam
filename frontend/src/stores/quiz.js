import { defineStore } from "pinia";
import { ref } from "vue";
import api from "@/services/api";

export const useQuizStore = defineStore("quiz", () => {
  const currentQuiz = ref(null);
  const answers = ref([]);
  const result = ref(null);
  const loading = ref(false);

  // AI 생성. 오래 걸리므로 결과를 바로 불러오지 않고 돌려주며,
  // 화면이 load() 할지 정합니다. loading 은 화면을 벗어나도 유지됩니다.
  async function generateQuiz(subject, chapter, numQuestions, difficulty) {
    loading.value = true;
    try {
      const res = await api.quiz.generate({ subject, chapter, num_questions: numQuestions, difficulty });
      return res.data;
    } finally {
      loading.value = false;
    }
  }

  // 풀 퀴즈를 설정하고 이전 답안과 결과를 비웁니다
  function load(quiz) {
    currentQuiz.value = quiz;
    answers.value = new Array(quiz.questions.length).fill(undefined);
    result.value = null;
  }

  async function submitQuiz() {
    if (!currentQuiz.value) return;
    const ans = answers.value.map((selected, i) => ({ question_index: i, selected }));
    const res = await api.quiz.submit(currentQuiz.value.quiz_id, ans);
    result.value = res.data;
    return res.data;
  }

  function setAnswer(index, value) {
    answers.value[index] = value;
  }

  function reset() {
    currentQuiz.value = null;
    answers.value = [];
    result.value = null;
  }

  return { currentQuiz, answers, result, loading, generateQuiz, load, submitQuiz, setAnswer, reset };
});
