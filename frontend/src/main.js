import { createApp } from "vue";
import { createPinia } from "pinia";
import App from "./App.vue";
import router from "./router";
import "./assets/styles/main.css";

// 예전 버전이 저장한 API Key 세션 값을 정리합니다
try {
  localStorage.removeItem("llm_session");
} catch {
  // 저장소를 사용할 수 없는 브라우저는 건너뜁니다
}

const app = createApp(App);

app.use(createPinia());
app.use(router);
app.mount("#app");
