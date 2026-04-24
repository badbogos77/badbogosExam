<template>
  <div :class="timerClass" class="font-mono font-bold text-lg">
    {{ formatTime(remaining) }}
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted, computed } from "vue";

const props = defineProps({
  duration: { type: Number, required: true },
});
const emit = defineEmits(["timeup"]);

const remaining = ref(props.duration);
let interval = null;

onMounted(() => {
  interval = setInterval(() => {
    remaining.value--;
    if (remaining.value <= 0) {
      clearInterval(interval);
      emit("timeup");
    }
  }, 1000);
});

onUnmounted(() => clearInterval(interval));

const timerClass = computed(() =>
  remaining.value < 60 ? "text-red-500" : "text-gray-700",
);

function formatTime(s) {
  const m = Math.floor(s / 60);
  const sec = s % 60;
  return `${String(m).padStart(2, "0")}:${String(sec).padStart(2, "0")}`;
}
</script>
