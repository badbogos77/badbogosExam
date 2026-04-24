<template>
  <div :class="['flex gap-3', isUser ? 'flex-row-reverse' : '']">
    <div
      :class="[
        'w-8 h-8 rounded-full grid place-items-center text-sm shrink-0',
        isUser ? 'bg-indigo-100' : 'bg-gray-100',
      ]"
    >
      {{ isUser ? "🙋" : "🤖" }}
    </div>
    <div
      :class="[
        'rounded-2xl px-4 py-3 max-w-2xl text-sm leading-relaxed whitespace-pre-wrap',
        isUser
          ? 'bg-indigo-500 text-white rounded-tr-none'
          : 'bg-white border border-gray-100 shadow-sm text-gray-700 rounded-tl-none',
      ]"
    >
      {{ message.content }}
      <span class="block text-xs opacity-60 mt-1">
        {{ formatTime(message.timestamp) }}
      </span>
    </div>
  </div>
</template>

<script setup>
import { computed } from "vue";

const props = defineProps({
  message: { type: Object, required: true },
});

const isUser = computed(() => props.message.role === "user");

function formatTime(ts) {
  return new Date(ts).toLocaleTimeString("ko-KR", { hour: "2-digit", minute: "2-digit" });
}
</script>
