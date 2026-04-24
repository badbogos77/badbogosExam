<template>
  <div class="fixed bottom-6 right-6 z-50 flex flex-col gap-2">
    <TransitionGroup name="toast">
      <div
        v-for="toast in toasts"
        :key="toast.id"
        :class="toastClass(toast.type)"
        class="px-4 py-3 rounded-xl shadow-lg text-sm font-medium flex items-center gap-2 min-w-64"
        @click="removeToast(toast.id)"
      >
        <span>{{ iconMap[toast.type] }}</span>
        <span>{{ toast.message }}</span>
      </div>
    </TransitionGroup>
  </div>
</template>

<script setup>
import { useToast } from "@/composables/useToast";

const { toasts, removeToast } = useToast();

const iconMap = { success: "✅", error: "❌", warning: "⚠️", info: "ℹ️" };

function toastClass(type) {
  const map = {
    success: "bg-emerald-500 text-white",
    error: "bg-red-500 text-white",
    warning: "bg-amber-400 text-white",
    info: "bg-indigo-500 text-white",
  };
  return map[type] ?? map.info;
}
</script>

<style scoped>
.toast-enter-active, .toast-leave-active { transition: all 0.3s ease; }
.toast-enter-from { opacity: 0; transform: translateX(100%); }
.toast-leave-to { opacity: 0; transform: translateX(100%); }
</style>
