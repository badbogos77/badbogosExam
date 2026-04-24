from langgraph.graph import StateGraph, END
from typing import TypedDict, List, Any, Optional
from app.core.langgraph.nodes.retriever import (
    retrieve_with_tavily,
    reasoning_step,
    generate_answer,
)
from app.core.langgraph.nodes.validator import validate_answer, should_validate
from app.core.langgraph.nodes.evaluator import evaluate_qa_response


class QAState(TypedDict):
    question: str
    context: List[str]
    search_results: List[Any]
    confidence: dict
    evaluation: dict          # 할루시네이션 + 관련성 평가
    thinking: str
    answer: str
    sources: List[str]
    session_token: str


def create_qa_agent():
    wf = StateGraph(QAState)
    wf.add_node("retrieve", retrieve_with_tavily)
    wf.add_node("think",    reasoning_step)
    wf.add_node("answer",   generate_answer)
    wf.add_node("validate", validate_answer)
    wf.add_node("evaluate", evaluate_qa_response)   # ← NEW
    wf.set_entry_point("retrieve")
    wf.add_edge("retrieve", "think")
    wf.add_edge("think",    "answer")
    wf.add_conditional_edges(
        "answer",
        should_validate,
        {"validate": "validate", "end": "evaluate"},
    )
    wf.add_edge("validate", "evaluate")
    wf.add_edge("evaluate", END)
    return wf.compile()
