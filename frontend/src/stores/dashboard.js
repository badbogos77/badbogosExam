import { defineStore } from "pinia";
import { ref } from "vue";
import api from "@/services/api";

export const useDashboardStore = defineStore("dashboard", () => {
  const stats = ref({
    total_study_time: 0,
    quiz_attempts: 0,
    correct_rate: 0,
    streak_days: 0,
    weak_subjects: [],
  });
  const progress = ref([]);

  async function fetchAll() {
    const [s, p] = await Promise.all([
      api.dashboard.getStats(),
      api.dashboard.getProgress(),
    ]);
    stats.value = s.data;
    progress.value = p.data;
  }

  return { stats, progress, fetchAll };
});
