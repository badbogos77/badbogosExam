import { defineStore } from "pinia";
import { ref } from "vue";
import api from "@/services/api";

export const useQuizStore = defineStore("quiz", () => {
  const currentQuiz = ref(null);
  const answers = ref([]);
  const result = ref(null);
  const loading = ref(false);

  async function generateQuiz(subject, chapter, numQuestions, difficulty) {
    loading.value = true;
    try {
      const res = await api.quiz.generate({ subject, chapter, num_questions: numQuestions, difficulty });
      currentQuiz.value = res.data;
      answers.value = new Array(res.data.questions.length).fill(undefined);
      return res.data;
    } finally {
      loading.value = false;
    }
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

  return { currentQuiz, answers, result, loading, generateQuiz, submitQuiz, setAnswer, reset };
});
