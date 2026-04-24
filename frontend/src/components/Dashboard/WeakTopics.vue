<template>
  <div>
    <p v-if="!topics?.length" class="text-sm text-gray-400">취약 단원 없음 🎉</p>
    <ul v-else class="space-y-2">
      <li
        v-for="(topic, i) in topics"
        :key="i"
        class="flex items-center gap-2 text-sm"
      >
        <span class="w-5 h-5 rounded-full bg-red-100 text-red-600 grid place-items-center text-xs font-bold">{{ i + 1 }}</span>
        <span class="text-gray-700">{{ topic }}</span>
      </li>
    </ul>
  </div>
</template>

<script setup>
defineProps({
  topics: { type: Array, default: () => [] },
});
</script>
