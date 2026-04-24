<template>
  <div
    :class="barClass"
    class="fixed top-0 inset-x-0 z-50 transition-all duration-300"
  >
    <div class="max-w-screen-xl mx-auto px-4 py-2 flex items-center gap-3 flex-wrap">
      <span
        v-if="!store.isConfigured"
        class="text-amber-700 text-sm font-medium flex items-center gap-1"
      >
        ⚠️ AI 기능 사용을 위해 API Key를 입력하세요
      </span>
      <span v-else class="text-emerald-700 text-sm font-medium flex items-center gap-1">
        ✅ {{ providerLabel }} 연결됨
      </span>

      <!-- LangSmith 토글 배지 -->
      <div class="relative group" v-if="store.isConfigured">
        <button
          class="flex items-center gap-1.5 text-xs px-2.5 py-1 rounded-full border transition-colors"
          :class="langsmithStatus.enabled
            ? 'border-velog-200 bg-velog-50 text-velog-700 hover:bg-velog-100'
            : 'border-gray-200 bg-gray-50 text-gray-400 hover:bg-gray-100'"
          :disabled="toggling"
          @click="handleToggle"
        >
          <span v-if="toggling" class="w-3 h-3 border-2 border-current border-t-transparent rounded-full animate-spin" />
          <span v-else class="w-1.5 h-1.5 rounded-full"
            :class="langsmithStatus.enabled ? 'bg-velog-500 animate-pulse' : 'bg-gray-300'" />
          <span>LangSmith</span>
          <span v-if="langsmithStatus.enabled" class="font-semibold">ON</span>
          <span v-else>OFF</span>
        </button>
        <!-- 툴팁 (pointer-events-auto로 대시보드 링크 클릭 가능) -->
        <div class="absolute top-full left-0 mt-1.5 w-72 bg-white border border-gray-100 rounded-xl shadow-lg p-3 z-50
                    opacity-0 invisible group-hover:opacity-100 group-hover:visible transition-all duration-150">
          <p class="text-xs font-semibold text-gray-800 mb-2">
            {{ langsmithStatus.enabled ? '🟢 LangSmith 트레이싱 활성화' : '⚪ LangSmith 비활성화' }}
          </p>
          <template v-if="langsmithStatus.enabled">
            <p class="text-xs text-gray-500 mb-2">
              프로젝트: <span class="font-mono text-velog-600">{{ langsmithStatus.project }}</span>
            </p>
            <a
              v-if="langsmithStatus.dashboard_url"
              :href="langsmithStatus.dashboard_url"
              target="_blank"
              rel="noopener"
              class="text-xs text-velog-500 hover:underline block mb-2"
            >
              → 대시보드 열기
            </a>
          </template>
          <template v-else>
            <p class="text-xs text-gray-400 mb-2">
              {{ langsmithStatus.api_key_set
                ? '클릭하여 트레이싱을 활성화하세요'
                : '.env에 LANGSMITH_API_KEY를 설정해야 합니다' }}
            </p>
          </template>
          <div class="border-t border-gray-100 pt-2 mt-1">
            <p class="text-xs text-gray-400">버튼 클릭으로 ON / OFF 전환</p>
          </div>
        </div>
      </div>

      <div class="ml-auto flex items-center gap-2 flex-wrap">
        <select
          v-model="form.provider"
          @change="onProviderChange"
          class="text-sm border border-gray-200 rounded-lg px-3 py-1.5 bg-white focus:ring-2 focus:ring-velog-300 outline-none"
        >
          <option value="openai">OpenAI</option>
          <option value="anthropic">Anthropic</option>
        </select>

        <select
          v-model="form.model"
          class="text-sm border border-gray-200 rounded-lg px-3 py-1.5 bg-white focus:ring-2 focus:ring-velog-300 outline-none"
        >
          <option v-for="m in store.availableModels" :key="m.value" :value="m.value">
            {{ m.label }}
          </option>
        </select>

        <div class="relative">
          <input
            v-model="form.apiKey"
            :type="showKey ? 'text' : 'password'"
            placeholder="API Key 입력 (sk-...)"
            class="text-sm border border-gray-200 rounded-lg pl-3 pr-9 py-1.5 w-60 bg-white focus:ring-2 focus:ring-velog-300 outline-none"
          />
          <button
            @click="showKey = !showKey"
            class="absolute right-2 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-600 text-xs"
          >
            {{ showKey ? "🙈" : "👁️" }}
          </button>
        </div>

        <button
          @click="handleSave"
          :disabled="saving || !form.apiKey.trim()"
          class="text-sm px-4 py-1.5 bg-velog-500 hover:bg-velog-600 disabled:bg-gray-300 text-white rounded-lg font-medium transition-colors"
        >
          {{ saving ? "저장 중..." : "저장" }}
        </button>

        <button
          v-if="store.isConfigured"
          @click="handleRevoke"
          class="text-sm px-3 py-1.5 border border-gray-200 text-gray-500 hover:text-red-500 rounded-lg transition-colors"
        >
          초기화
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from "vue";
import { useApiKeyStore } from "@/stores/apiKey";
import { useToast } from "@/composables/useToast";
import api from "@/services/api";

const store = useApiKeyStore();
const { showToast } = useToast();

const showKey = ref(false);
const saving = ref(false);
const form = ref({
  provider: store.provider,
  model: store.modelName,
  apiKey: "",
});

const langsmithStatus = ref({ enabled: false, reason: "", project: "", dashboard_url: "", api_key_set: false });
const toggling = ref(false);

onMounted(async () => {
  const res = await api.langsmith.getStatus().catch(() => null);
  if (res) langsmithStatus.value = res.data;
});

const barClass = computed(() =>
  store.isConfigured
    ? "bg-white/95 backdrop-blur-sm border-b border-gray-100 shadow-sm"
    : "bg-amber-50 border-b-2 border-amber-300",
);

const providerLabel = computed(
  () => `${form.value.provider === "openai" ? "OpenAI" : "Anthropic"} / ${store.modelName}`,
);

function onProviderChange() {
  form.value.model = store.availableModels[0]?.value ?? "";
}

async function handleToggle() {
  if (toggling.value) return;
  const next = !langsmithStatus.value.enabled;
  toggling.value = true;
  try {
    const res = await api.langsmith.toggle(next);
    if (res.data.success) {
      langsmithStatus.value = { ...langsmithStatus.value, ...res.data };
      showToast(next ? "LangSmith 트레이싱 ON" : "LangSmith 트레이싱 OFF", "info");
    } else {
      showToast(res.data.reason || "LangSmith 활성화 실패", "error");
    }
  } catch (e) {
    showToast("LangSmith 토글 실패", "error");
  } finally {
    toggling.value = false;
  }
}

async function handleSave() {
  saving.value = true;
  try {
    await store.registerKey(form.value.apiKey, form.value.provider, form.value.model);
    form.value.apiKey = "";
    showToast("API Key가 안전하게 등록되었습니다.", "success");
  } catch (e) {
    showToast(e.response?.data?.detail ?? "등록 실패", "error");
  } finally {
    saving.value = false;
  }
}

async function handleRevoke() {
  await store.revokeKey();
  showToast("API Key 세션이 종료되었습니다.", "info");
}
</script>
