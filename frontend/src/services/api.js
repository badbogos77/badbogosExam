import axios from "axios";

const apiClient = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000",
  headers: { "Content-Type": "application/json" },
});

export default {
  study: {
    getSubjects:      ()         => apiClient.get("/api/study/subjects"),
    getChapters:      (sub)      => apiClient.get(`/api/study/subjects/${sub}/chapters`),
    organizeContent:  (data)     => apiClient.post("/api/study/organize", data),
    getMaterials:     (params)   => apiClient.get("/api/study/materials", { params }),
    getMaterialDetail:(id)       => apiClient.get(`/api/study/materials/${id}`),
    toggleBookmark:   (id)       => apiClient.post(`/api/study/bookmark/${id}`),
    deleteMaterial:   (id)       => apiClient.delete(`/api/study/materials/${id}`),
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
    countSaved:     (params)     => apiClient.get("/api/quiz/bank/count", { params }),
    startSaved:     (data)       => apiClient.post("/api/quiz/bank", data),
    getSessions:    (subject)    => apiClient.get("/api/quiz/sessions", { params: { subject } }),
    getSession:     (quizId)     => apiClient.get(`/api/quiz/sessions/${encodeURIComponent(quizId)}`),
    deleteQuestion: (question)   => apiClient.post("/api/quiz/questions/delete", { question }),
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
};
