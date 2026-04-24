import { defineStore } from "pinia";
import { ref } from "vue";

export const useChatStore = defineStore("chat", () => {
  const messages = ref([]);

  function addMessage(role, content) {
    messages.value.push({ id: Date.now(), role, content, timestamp: new Date() });
  }

  function clearMessages() {
    messages.value = [];
  }

  return { messages, addMessage, clearMessages };
});
