<template>
  <div class="min-h-screen" style="background-color: #F8F9FA;">
    <AppHeader />
    <main class="pt-14">
      <RouterView />
    </main>
    <ToastNotification />
  </div>
</template>

<script setup>
import AppHeader from "@/components/Layout/AppHeader.vue";
import ToastNotification from "@/components/Common/ToastNotification.vue";
</script>
