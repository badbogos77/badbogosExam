from app.core.langgraph.workflows.study_organizer import create_study_organizer_graph
from app.core.langgraph.workflows.qa_agent import create_qa_agent
from app.core.langgraph.workflows.quiz_generator import create_quiz_generator
from app.core.langgraph.workflows.analysis_agent import create_analysis_agent
from typing import List, Optional
import uuid


class LangGraphService:
    def __init__(self):
        self._study_graph   = None
        self._qa_graph      = None
        self._quiz_graph    = None
        self._analysis_graph = None

    @property
    def study_graph(self):
        if not self._study_graph:
            self._study_graph = create_study_organizer_graph()
        return self._study_graph

    @property
    def qa_graph(self):
        if not self._qa_graph:
            self._qa_graph = create_qa_agent()
        return self._qa_graph

    @property
    def quiz_graph(self):
        if not self._quiz_graph:
            self._quiz_graph = create_quiz_generator()
        return self._quiz_graph

    @property
    def analysis_graph(self):
        if not self._analysis_graph:
            self._analysis_graph = create_analysis_agent()
        return self._analysis_graph

    async def organize_study_material(
        self, subject: str, chapter: str, past_exams: List[dict], session_token: str
    ) -> dict:
        return await self.study_graph.ainvoke({
            "subject": subject,
            "chapter": chapter,
            "raw_content": [str(e) for e in past_exams],
            "search_results": [],
            "pdf_sources": [],
            "confidence": {},
            "evaluation": {},
            "organized_content": "",
            "key_concepts": [],
            "examples": [],
            "summary": "",
            "session_token": session_token,
        })

    async def generate_quiz(
        self,
        subject: str,
        chapter: Optional[str],
        num_questions: int,
        difficulty: str,
        session_token: str,
    ) -> dict:
        result = await self.quiz_graph.ainvoke({
            "subject": subject,
            "chapter": chapter or "",
            "difficulty": difficulty,
            "num_questions": num_questions,
            "base_questions": [],
            "generated_questions": [],
            "pdf_context": "",
            "pdf_sources": [],
            "session_token": session_token,
        })
        return {
            "id": str(uuid.uuid4()),
            "questions": result.get("generated_questions", []),
            "time_limit": num_questions * 90,
        }

    async def answer_question(self, question: str, session_token: str) -> dict:
        return await self.qa_graph.ainvoke({
            "question": question,
            "context": [],
            "search_results": [],
            "confidence": {},
            "evaluation": {},
            "thinking": "",
            "answer": "",
            "sources": [],
            "session_token": session_token,
        })

    async def analyze_wrong_answers(
        self, wrong_answers: List[dict], session_token: str
    ) -> dict:
        return await self.analysis_graph.ainvoke({
            "wrong_answers": wrong_answers,
            "patterns": [],
            "weak_topics": [],
            "study_plan": "",
            "session_token": session_token,
        })
