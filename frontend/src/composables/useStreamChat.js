import { ref } from "vue";
import { useApiKeyStore } from "@/stores/apiKey";

export function useStreamChat() {
  const isStreaming = ref(false);
  const streamingText = ref("");
  const lastMetadata = ref(null); // { confidence, sources, evaluation, search_query }

  async function streamMessage(question, subject, sessionId, onToken, onMetadata) {
    const store = useApiKeyStore();
    if (!store.isConfigured) throw new Error("API Key를 먼저 입력해주세요.");

    isStreaming.value = true;
    streamingText.value = "";
    lastMetadata.value = null;

    const res = await fetch(
      `${import.meta.env.VITE_API_BASE_URL || "http://localhost:8000"}/api/chat/stream`,
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...store.getHeaders(),
        },
        body: JSON.stringify({ question, subject, session_id: sessionId }),
      },
    );

    if (!res.ok) {
      isStreaming.value = false;
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail ?? "스트림 오류");
    }

    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split("\n");
      buffer = lines.pop(); // 마지막 불완전한 라인 보존

      for (const line of lines) {
        if (!line.startsWith("data: ")) continue;
        const payload = line.slice(6).trim();
        if (payload === "[DONE]") {
          isStreaming.value = false;
          continue;
        }
        try {
          const parsed = JSON.parse(payload);
          if (parsed.type === "metadata") {
            // 신뢰도 + 출처 메타데이터 이벤트
            lastMetadata.value = parsed;
            onMetadata?.(parsed);
          } else if (parsed.token) {
            streamingText.value += parsed.token;
            onToken?.(parsed.token);
          } else if (parsed.error) {
            throw new Error(parsed.error);
          }
        } catch (e) {
          if (e.message && !e.message.includes("JSON")) throw e;
        }
      }
    }
    isStreaming.value = false;
  }

  return { isStreaming, streamingText, lastMetadata, streamMessage };
}
