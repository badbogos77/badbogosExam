import axios from "axios";
import { useApiKeyStore } from "@/stores/apiKey";

const apiClient = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || "http://localhost:8000",
  headers: { "Content-Type": "application/json" },
});

apiClient.interceptors.request.use((config) => {
  const store = useApiKeyStore();
  Object.assign(config.headers, store.getHeaders());
  return config;
});

apiClient.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.status === 401) {
      const store = useApiKeyStore();
      store.sessionToken = null;
    }
    return Promise.reject(err);
  },
);

export default {
  auth: {
    registerKey: (data) => apiClient.post("/api/auth/register-key", data),
    revokeKey: ()       => apiClient.delete("/api/auth/revoke-key"),
  },
  study: {
    getSubjects:      ()         => apiClient.get("/api/study/subjects"),
    getChapters:      (sub)      => apiClient.get(`/api/study/subjects/${sub}/chapters`),
    organizeContent:  (data)     => apiClient.post("/api/study/organize", data),
    getMaterials:     (params)   => apiClient.get("/api/study/materials", { params }),
    getMaterialDetail:(id)       => apiClient.get(`/api/study/materials/${id}`),
    toggleBookmark:   (id)       => apiClient.post(`/api/study/bookmark/${id}`),
    search:           (q, sub)   => apiClient.get("/api/study/search", { params: { q, subject: sub } }),
  },
  chat: {
    getHistory: (sid) => apiClient.get(`/api/chat/history/${sid}`),
  },
  quiz: {
    generate:   (data)           => apiClient.post("/api/quiz/generate", data),
    submit:     (quizId, answers)=> apiClient.post("/api/quiz/submit", { quiz_id: quizId, answers }),
    getResults: (quizId)         => apiClient.get(`/api/quiz/results/${quizId}`),
    analyze:    (subject)        => apiClient.post("/api/quiz/analyze", null, { params: subject ? { subject } : {} }),
  },
  notes: {
    save:            (data) => apiClient.post("/api/notes/wrong-answers", data),
    list:            (params) => apiClient.get("/api/notes/wrong-answers", { params }),
    detail:          (id)   => apiClient.post(`/api/notes/wrong-answers/${id}/detail`),
    analyze:         ()     => apiClient.post("/api/notes/analyze"),
    delete:          (id)   => apiClient.delete(`/api/notes/wrong-answers/${id}`),
    resolve:         (id)   => apiClient.patch(`/api/notes/wrong-answers/${id}/resolve`),
    toggleImportant: (id)   => apiClient.patch(`/api/notes/wrong-answers/${id}/important`),
  },
  files: {
    save:            (data)     => apiClient.post("/api/files/save", data),
    list:            (type, subject) => {
      const params = {};
      if (type)    params.file_type = type;
      if (subject) params.subject   = subject;
      return apiClient.get("/api/files/list", { params });
    },
    content:         (filename) => apiClient.get(`/api/files/content/${encodeURIComponent(filename)}`),
    delete:          (filename) => apiClient.delete(`/api/files/delete/${encodeURIComponent(filename)}`),
    toggleImportant: (filename) => apiClient.patch(`/api/files/important/${encodeURIComponent(filename)}`),
  },
  dashboard: {
    getStats:    () => apiClient.get("/api/dashboard/stats"),
    getProgress: () => apiClient.get("/api/dashboard/progress"),
  },
  langsmith: {
    getStatus: ()              => apiClient.get("/api/langsmith/status"),
    toggle:    (enabled)       => apiClient.post("/api/langsmith/toggle", { enabled }),
  },
};
