import { defineStore } from "pinia";
import { ref, computed } from "vue";
import { secureSet, secureGet, secureClear } from "@/utils/cryptoStorage";
import api from "@/services/api";

export const MODELS = {
  openai: [
    { value: "gpt-4o", label: "GPT-4o (추천)" },
    { value: "gpt-4o-mini", label: "GPT-4o Mini (빠름)" },
    { value: "gpt-4-turbo", label: "GPT-4 Turbo" },
  ],
  anthropic: [
    { value: "claude-sonnet-4-6", label: "Claude Sonnet 4.6 (추천)" },
    { value: "claude-opus-4-7", label: "Claude Opus 4.7 (고성능)" },
    { value: "claude-haiku-4-5-20251001", label: "Claude Haiku 4.5 (빠름)" },
  ],
};

export const useApiKeyStore = defineStore("apiKey", () => {
  const sessionToken = ref(null);
  const provider = ref("openai");
  const modelName = ref("gpt-4o");
  const expiresAt = ref(null);

  const isConfigured = computed(() => !!sessionToken.value);
  const availableModels = computed(() => MODELS[provider.value] ?? []);
  const isExpired = computed(
    () => expiresAt.value && Date.now() > expiresAt.value,
  );

  async function initialize() {
    const saved = await secureGet("llm_session");
    if (saved && Date.now() < saved.expiresAt) {
      sessionToken.value = saved.token;
      provider.value = saved.provider;
      modelName.value = saved.model;
      expiresAt.value = saved.expiresAt;
    } else {
      secureClear("llm_session");
    }
  }

  async function registerKey(apiKey, newProvider, newModel) {
    const res = await api.auth.registerKey({
      api_key: apiKey,
      provider: newProvider,
      model: newModel,
    });
    const expiry = Date.now() + res.data.expires_in * 1000;

    sessionToken.value = res.data.session_token;
    provider.value = res.data.provider;
    modelName.value = res.data.model;
    expiresAt.value = expiry;

    await secureSet("llm_session", {
      token: sessionToken.value,
      provider: provider.value,
      model: modelName.value,
      expiresAt: expiry,
    });
  }

  async function revokeKey() {
    if (sessionToken.value) {
      await api.auth.revokeKey().catch(() => {});
    }
    sessionToken.value = null;
    secureClear("llm_session");
  }

  function getHeaders() {
    return sessionToken.value ? { "X-Session-Token": sessionToken.value } : {};
  }

  return {
    sessionToken,
    provider,
    modelName,
    isConfigured,
    isExpired,
    availableModels,
    initialize,
    registerKey,
    revokeKey,
    getHeaders,
  };
});
