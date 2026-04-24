<template>
  <div class="flex gap-2">
    <textarea
      v-model="text"
      :disabled="disabled"
      :placeholder="placeholder"
      rows="1"
      class="flex-1 input resize-none"
      @keydown.enter.exact.prevent="handleSend"
      @input="autoResize"
      ref="textareaRef"
    />
    <button
      @click="handleSend"
      :disabled="disabled || !text.trim()"
      class="btn-primary px-4 shrink-0"
    >
      전송
    </button>
  </div>
</template>

<script setup>
import { ref } from "vue";

const props = defineProps({
  disabled: Boolean,
  placeholder: { type: String, default: "질문을 입력하세요" },
});
const emit = defineEmits(["send"]);

const text = ref("");
const textareaRef = ref(null);

function handleSend() {
  if (!text.value.trim()) return;
  emit("send", text.value.trim());
  text.value = "";
  if (textareaRef.value) textareaRef.value.style.height = "auto";
}

function autoResize(e) {
  e.target.style.height = "auto";
  e.target.style.height = Math.min(e.target.scrollHeight, 120) + "px";
}
</script>
