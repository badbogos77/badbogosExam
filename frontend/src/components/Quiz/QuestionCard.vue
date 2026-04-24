<template>
  <div class="bg-white rounded-2xl border border-gray-100 shadow-sm p-6">
    <p class="text-gray-800 font-medium leading-relaxed mb-6">{{ question.question }}</p>
    <div class="space-y-3">
      <button
        v-for="(option, i) in question.options"
        :key="i"
        @click="$emit('select', i)"
        :class="optionClass(i)"
        class="w-full text-left px-4 py-3 rounded-xl border text-sm transition-all"
      >
        <span class="font-semibold mr-2">{{ labels[i] }}.</span>{{ option }}
      </button>
    </div>
  </div>
</template>

<script setup>
const props = defineProps({
  question: { type: Object, required: true },
  selectedAnswer: { type: Number, default: undefined },
});
defineEmits(["select"]);

const labels = ["①", "②", "③", "④"];

function optionClass(i) {
  if (props.selectedAnswer === i)
    return "border-indigo-400 bg-indigo-50 text-indigo-700";
  return "border-gray-200 bg-white text-gray-700 hover:border-indigo-300 hover:bg-indigo-50/50";
}
</script>
