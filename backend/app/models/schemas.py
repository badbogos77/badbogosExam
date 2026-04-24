from pydantic import BaseModel
from typing import Optional, List, Any
from datetime import datetime


class QuizQuestion(BaseModel):
    id: str
    question: str
    options: List[str]
    correct_answer: int
    explanation: str
    difficulty: str
    chapter: str
    tags: List[str] = []


class QuizGenerateRequest(BaseModel):
    subject: str
    chapter: Optional[str] = None
    num_questions: int = 10
    difficulty: str = "medium"


class QuizSubmitRequest(BaseModel):
    quiz_id: str
    answers: List[dict]


class WrongAnswerCreate(BaseModel):
    question_id: str
    subject: str
    chapter: str
    question_text: str
    options: List[str] = []
    selected_answer: int
    correct_answer: int
    explanation: str
    source_label: str = ""
    key_summary: str = ""


class WrongAnswerResponse(BaseModel):
    id: str
    question_id: str
    subject: str
    chapter: str
    question_text: str
    selected_answer: int
    correct_answer: int
    explanation: str
    review_count: int
    is_resolved: bool
    created_at: datetime

    class Config:
        from_attributes = True


class StudyOrganizeRequest(BaseModel):
    subject: str
    chapter: str
    past_exams: List[dict] = []


class ChatRequest(BaseModel):
    question: str
    subject: Optional[str] = None
    session_id: Optional[str] = None


class DashboardStats(BaseModel):
    total_study_time: int = 0
    quiz_attempts: int = 0
    correct_rate: float = 0.0
    streak_days: int = 0
    weak_subjects: List[str] = []


class AnalyzeResponse(BaseModel):
    total_analyzed: int
    patterns: List[str]
    weak_topics: List[str]
    study_plan: str
