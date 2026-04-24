<template>
  <div class="min-h-screen" style="background-color: #F8F9FA;">
    <ApiKeyBar />
    <AppHeader />
    <main class="pt-24">
      <RouterView />
    </main>
    <ToastNotification />
  </div>
</template>

<script setup>
import ApiKeyBar from "@/components/Layout/ApiKeyBar.vue";
import AppHeader from "@/components/Layout/AppHeader.vue";
import ToastNotification from "@/components/Common/ToastNotification.vue";
</script>
