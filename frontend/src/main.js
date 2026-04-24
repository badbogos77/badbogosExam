import { createApp } from "vue";
import { createPinia } from "pinia";
import App from "./App.vue";
import router from "./router";
import "./assets/styles/main.css";
import { useApiKeyStore } from "./stores/apiKey";

const app = createApp(App);
const pinia = createPinia();

app.use(pinia);
app.use(router);

const apiKeyStore = useApiKeyStore();
apiKeyStore.initialize().then(() => {
  app.mount("#app");
});
