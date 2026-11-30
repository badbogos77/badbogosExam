import { ref } from "vue";

export function useStreamChat() {
  const isStreaming = ref(false);
  const streamingText = ref("");

  // onDone: 답변이 끝난([DONE]) 즉시 전체 답변과 함께 호출
  // onMetadata: 그 뒤에 도착하는 답변 근거·평가
  async function streamMessage(question, subject, sessionId, { onToken, onDone, onMetadata, webSearch = false } = {}) {
    isStreaming.value = true;
    streamingText.value = "";
    let answer = "";
    let answered = false;

    try {
      const res = await fetch(
        `${import.meta.env.VITE_API_BASE_URL || "http://localhost:8000"}/api/chat/stream`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ question, subject, session_id: sessionId, web_search: webSearch }),
        },
      );

      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(typeof err.detail === "string" ? err.detail : "스트림 오류");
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
            answered = true;
            isStreaming.value = false;
            onDone?.(answer);
            continue;
          }
          let parsed;
          try {
            parsed = JSON.parse(payload);
          } catch {
            continue;
          }
          if (parsed.type === "metadata") {
            onMetadata?.(parsed);
          } else if (parsed.error) {
            throw new Error(parsed.error);
          } else if (parsed.token) {
            answer += parsed.token;
            streamingText.value = answer;
            onToken?.(parsed.token);
          }
        }
      }
      if (!answered) throw new Error("답변이 중간에 끊겼습니다.");
    } finally {
      // [DONE] 이후에는 다음 질문이 같은 상태를 쓰고 있을 수 있어 건드리지 않습니다
      if (!answered) isStreaming.value = false;
    }
  }

  return { isStreaming, streamingText, streamMessage };
}
