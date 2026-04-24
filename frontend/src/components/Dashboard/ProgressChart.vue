<template>
  <div>
    <Bar v-if="chartData" :data="chartData" :options="options" />
    <p v-else class="text-sm text-gray-400 text-center py-8">아직 학습 데이터가 없습니다.</p>
  </div>
</template>

<script setup>
import { computed } from "vue";
import { Bar } from "vue-chartjs";
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  BarElement,
  Title,
  Tooltip,
  Legend,
} from "chart.js";

ChartJS.register(CategoryScale, LinearScale, BarElement, Title, Tooltip, Legend);

const props = defineProps({
  data: { type: Array, default: () => [] },
});

const chartData = computed(() => {
  if (!props.data.length) return null;
  return {
    labels: props.data.map((d) => d.subject),
    datasets: [
      {
        label: "정답률 (%)",
        data: props.data.map((d) => d.progress),
        backgroundColor: "rgba(99, 102, 241, 0.7)",
        borderRadius: 6,
      },
    ],
  };
});

const options = {
  responsive: true,
  plugins: { legend: { display: false } },
  scales: { y: { min: 0, max: 100 } },
};
</script>
