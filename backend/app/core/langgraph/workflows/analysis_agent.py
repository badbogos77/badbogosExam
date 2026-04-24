from langgraph.graph import StateGraph, END
from typing import TypedDict, List
from app.services.llm_service import LLMService
from app.core.prompts.analysis_prompts import (
    PATTERN_PROMPT,
    WEAK_TOPICS_PROMPT,
    STUDY_PLAN_PROMPT,
)
from langchain_core.messages import HumanMessage
from collections import Counter

_svc = LLMService()


class AnalysisState(TypedDict):
    wrong_answers: List[dict]
    patterns: List[str]
    weak_topics: List[str]
    study_plan: str
    session_token: str


def _summarize_wrong_answers(wrong_answers: List[dict]) -> str:
    """오답 목록을 과목별로 그룹화하여 컨텍스트 절약형 텍스트로 변환"""
    subject_groups: dict = {}
    for w in wrong_answers:
        subj = w.get("subject", "미분류")
        subject_groups.setdefault(subj, []).append(w)

    lines = []
    for subj, items in subject_groups.items():
        lines.append(f"\n[{subj}] ({len(items)}개 오답)")
        for w in items[:15]:  # 과목당 최대 15개 표시
            q_text = (w.get("question") or "")[:60]
            chapter = w.get("chapter", "")
            source = w.get("source_label", "")
            lines.append(f"  - [{chapter}] {q_text}" + (f" ({source})" if source else ""))
        if len(items) > 15:
            lines.append(f"  ... 외 {len(items) - 15}개")

    return "\n".join(lines)


async def analyze_patterns(state: dict) -> dict:
    llm = _svc.get_llm(state["session_token"])
    wrong_answers = state["wrong_answers"]
    if not wrong_answers:
        return {**state, "patterns": ["오답 데이터가 없습니다."]}

    wa_text = _summarize_wrong_answers(wrong_answers)
    prompt = PATTERN_PROMPT.format(wrong_answers=wa_text, total=len(wrong_answers))
    response = await llm.ainvoke([HumanMessage(content=prompt)])
    patterns = [line.strip() for line in response.content.split("\n") if line.strip()]
    return {**state, "patterns": patterns}


async def identify_weak_topics(state: dict) -> dict:
    llm = _svc.get_llm(state["session_token"])
    prompt = WEAK_TOPICS_PROMPT.format(patterns="\n".join(state["patterns"]))
    response = await llm.ainvoke([HumanMessage(content=prompt)])
    topics = [
        line.strip().lstrip("- ").strip()
        for line in response.content.split("\n")
        if line.strip().startswith("-")
    ]
    return {**state, "weak_topics": topics}


async def create_study_plan(state: dict) -> dict:
    llm = _svc.get_llm(state["session_token"])
    prompt = STUDY_PLAN_PROMPT.format(weak_topics="\n".join(state["weak_topics"]))
    response = await llm.ainvoke([HumanMessage(content=prompt)])
    return {**state, "study_plan": response.content}


def create_analysis_agent():
    wf = StateGraph(AnalysisState)
    wf.add_node("analyze_patterns",    analyze_patterns)
    wf.add_node("identify_weak_topics", identify_weak_topics)
    wf.add_node("create_study_plan",   create_study_plan)
    wf.set_entry_point("analyze_patterns")
    wf.add_edge("analyze_patterns",    "identify_weak_topics")
    wf.add_edge("identify_weak_topics", "create_study_plan")
    wf.add_edge("create_study_plan",   END)
    return wf.compile()
