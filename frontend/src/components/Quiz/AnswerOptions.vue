<template>
  <div class="space-y-3">
    <button
      v-for="(option, i) in options"
      :key="i"
      @click="$emit('select', i)"
      :class="optionClass(i)"
      class="w-full text-left px-4 py-3 rounded-xl border text-sm transition-all"
    >
      <span class="font-semibold mr-2">{{ labels[i] }}.</span>{{ option }}
    </button>
  </div>
</template>

<script setup>
const props = defineProps({
  options: { type: Array, required: true },
  selected: { type: Number, default: undefined },
  correct: { type: Number, default: undefined },
  showResult: Boolean,
});
defineEmits(["select"]);

const labels = ["①", "②", "③", "④"];

function optionClass(i) {
  if (props.showResult) {
    if (i === props.correct) return "border-emerald-400 bg-emerald-50 text-emerald-700";
    if (i === props.selected && i !== props.correct)
      return "border-red-400 bg-red-50 text-red-700";
    return "border-gray-200 text-gray-500";
  }
  return props.selected === i
    ? "border-indigo-400 bg-indigo-50 text-indigo-700"
    : "border-gray-200 bg-white text-gray-700 hover:border-indigo-300";
}
</script>
