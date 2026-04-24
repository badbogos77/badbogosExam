<template>
  <div class="flex flex-col items-center justify-center py-16 text-center">
    <div class="text-5xl mb-4">{{ icon }}</div>
    <h3 class="text-lg font-semibold text-gray-700 mb-1">{{ title }}</h3>
    <p v-if="description" class="text-sm text-gray-400 mb-6">{{ description }}</p>
    <div v-if="hints?.length" class="flex flex-wrap gap-2 justify-center">
      <button
        v-for="hint in hints"
        :key="hint"
        @click="$emit('hint', hint)"
        class="text-xs px-3 py-1.5 bg-indigo-50 text-indigo-600 rounded-full hover:bg-indigo-100 transition-colors"
      >
        {{ hint }}
      </button>
    </div>
  </div>
</template>

<script setup>
defineProps({
  icon: { type: String, default: "📭" },
  title: { type: String, required: true },
  description: { type: String, default: "" },
  hints: { type: Array, default: () => [] },
});
defineEmits(["hint"]);
</script>
