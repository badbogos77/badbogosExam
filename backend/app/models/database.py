from sqlalchemy import (
    create_engine, Column, String, Integer, Float,
    Boolean, DateTime, Text, JSON, text,
)
from sqlalchemy.orm import declarative_base, sessionmaker
from datetime import datetime
import os

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./data/app.db")

os.makedirs("data", exist_ok=True)

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if "sqlite" in DATABASE_URL else {},
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class QuizAttempt(Base):
    __tablename__ = "quiz_attempts"
    id = Column(String, primary_key=True)
    subject = Column(String)
    chapter = Column(String, nullable=True)
    difficulty = Column(String)
    total_questions = Column(Integer)
    correct_count = Column(Integer, default=0)
    score = Column(Float, default=0.0)
    time_spent = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)


class WrongAnswer(Base):
    __tablename__ = "wrong_answers"
    id = Column(String, primary_key=True)
    question_id = Column(String)
    subject = Column(String)
    chapter = Column(String)
    question_text = Column(Text)
    options = Column(JSON, default=list)          # 4지선다 보기
    selected_answer = Column(Integer)
    correct_answer = Column(Integer)
    explanation = Column(Text)
    source_label = Column(String, default="")     # 기출 출처
    key_summary = Column(Text, default="")        # 핵심요약
    review_count = Column(Integer, default=0)
    is_resolved = Column(Boolean, default=False)
    is_important = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)


class StudyMaterial(Base):
    __tablename__ = "study_materials"
    id = Column(String, primary_key=True)
    subject = Column(String)
    chapter = Column(String)
    content = Column(JSON)
    bookmarked = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)


class QuizSession(Base):
    """퀴즈 세션 영속 캐시 (서버 재시작 내성)"""
    __tablename__ = "quiz_sessions"
    id = Column(String, primary_key=True)
    subject = Column(String)
    chapter = Column(String, nullable=True)
    questions = Column(JSON)
    time_limit = Column(Integer, default=900)
    created_at = Column(DateTime, default=datetime.utcnow)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


_MIGRATIONS = [
    "ALTER TABLE wrong_answers ADD COLUMN is_important BOOLEAN DEFAULT FALSE",
    "ALTER TABLE wrong_answers ADD COLUMN options TEXT DEFAULT '[]'",
    "ALTER TABLE wrong_answers ADD COLUMN source_label TEXT DEFAULT ''",
    "ALTER TABLE wrong_answers ADD COLUMN key_summary TEXT DEFAULT ''",
]


def init_db():
    Base.metadata.create_all(bind=engine)
    with engine.connect() as conn:
        for sql in _MIGRATIONS:
            try:
                conn.execute(text(sql))
                conn.commit()
            except Exception:
                pass  # 이미 존재하는 컬럼
