import { defineStore } from "pinia";
import { ref } from "vue";
import api from "@/services/api";

export const useNotesStore = defineStore("notes", () => {
  const items = ref([]);
  const loading = ref(false);

  async function fetchNotes(params = {}) {
    loading.value = true;
    try {
      const res = await api.notes.list(params);
      items.value = res.data;
    } finally {
      loading.value = false;
    }
  }

  async function deleteNote(id) {
    await api.notes.delete(id);
    items.value = items.value.filter((n) => n.id !== id);
  }

  async function resolveNote(id) {
    await api.notes.resolve(id);
    items.value = items.value.filter((n) => n.id !== id);
  }

  async function toggleImportant(id) {
    const res = await api.notes.toggleImportant(id);
    const note = items.value.find((n) => n.id === id);
    if (note) note.is_important = res.data.is_important;
  }

  return { items, loading, fetchNotes, deleteNote, resolveNote, toggleImportant };
});
