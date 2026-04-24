<template>
  <header class="fixed top-10 inset-x-0 z-40 bg-white border-b border-gray-100 shadow-sm">
    <div class="max-w-screen-xl mx-auto px-6 py-3 flex items-center gap-6">
      <RouterLink to="/" class="font-bold text-velog-600 text-lg flex items-center gap-1.5">
        <span class="text-xl">📋</span>
        <span>감리사 합격</span>
      </RouterLink>
      <nav class="flex items-center gap-0.5 ml-4 flex-wrap">
        <RouterLink
          v-for="item in navItems"
          :key="item.path"
          :to="item.path"
          class="px-3 py-1.5 text-sm font-medium rounded-lg text-gray-600 hover:text-velog-600 hover:bg-velog-50 transition-colors"
          active-class="text-velog-600 bg-velog-50 font-semibold"
        >
          {{ item.icon }} {{ item.label }}
        </RouterLink>
      </nav>
    </div>
  </header>
</template>

<script setup>
const navItems = [
  { path: "/",            icon: "🏠", label: "대시보드" },
  { path: "/study",       icon: "📖", label: "학습자료" },
  { path: "/chat",        icon: "💬", label: "AI 챗봇" },
  { path: "/quiz",        icon: "📝", label: "문제풀이" },
  { path: "/notes",       icon: "📌", label: "오답노트" },
  { path: "/saved-files", icon: "💾", label: "저장파일" },
];
</script>
