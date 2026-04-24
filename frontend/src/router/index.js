import { createRouter, createWebHistory } from "vue-router";

const routes = [
  { path: "/",            component: () => import("@/views/Home.vue") },
  { path: "/study",       component: () => import("@/views/StudyMaterial/SubjectList.vue") },
  { path: "/study/:subjectId",           component: () => import("@/views/StudyMaterial/ChapterView.vue") },
  { path: "/study/:subjectId/:chapterId", component: () => import("@/views/StudyMaterial/MaterialDetail.vue") },
  { path: "/chat",        component: () => import("@/views/ChatBot/ChatInterface.vue") },
  { path: "/quiz",        component: () => import("@/views/Quiz/QuizSetup.vue") },
  { path: "/quiz/play",   component: () => import("@/views/Quiz/QuizPlay.vue") },
  { path: "/quiz/results", component: () => import("@/views/Quiz/QuizResults.vue") },
  { path: "/notes",       component: () => import("@/views/WrongNotes/NotesList.vue") },
  { path: "/notes/analysis", component: () => import("@/views/WrongNotes/Analysis.vue") },
  { path: "/saved-files", component: () => import("@/views/SavedFiles/FileList.vue") },
  { path: "/saved-files/:filename", component: () => import("@/views/SavedFiles/FileDetail.vue") },
];

export default createRouter({
  history: createWebHistory(),
  routes,
});
