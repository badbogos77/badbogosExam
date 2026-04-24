import { defineStore } from "pinia";
import { ref } from "vue";
import api from "@/services/api";

export const useStudyStore = defineStore("study", () => {
  const subjects = ref([]);
  const materials = ref([]);
  const loading = ref(false);

  async function fetchSubjects() {
    const res = await api.study.getSubjects();
    subjects.value = res.data;
  }

  async function fetchMaterials(params = {}) {
    loading.value = true;
    try {
      const res = await api.study.getMaterials(params);
      materials.value = res.data;
    } finally {
      loading.value = false;
    }
  }

  return { subjects, materials, loading, fetchSubjects, fetchMaterials };
});
