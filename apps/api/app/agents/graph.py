"""Shared LangGraph agent used by every channel.

Sprint 1 graph:

    START -> prepare -> respond -> END

`prepare` trims history and validates there is a user message to answer.
`respond` calls the LLM through the service layer. Sprint 2 adds a tool-calling
loop (respond -> tools -> respond) using the registry in app/tools.
"""

from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from app.agents.prompts import SYSTEM_PROMPT
from app.services.llm import ChatTurn, LLMClient


class AgentState(TypedDict, total=False):
    channel: str
    history: list[ChatTurn]
    reply: str


def build_agent(llm: LLMClient, max_history: int = 20):
    def prepare(state: AgentState) -> AgentState:
        history = state.get("history") or []
        if not history or history[-1].role != "user":
            raise ValueError("The agent needs a user message as the last turn")
        trimmed = history[-max_history:]
        # Gemini expects the conversation to start with a user turn.
        while trimmed and trimmed[0].role != "user":
            trimmed = trimmed[1:]
        return {"history": trimmed}

    def respond(state: AgentState) -> AgentState:
        prompt = SYSTEM_PROMPT + f"\nCurrent channel: {state.get('channel', 'website')}."
        return {"reply": llm.generate(prompt, state["history"])}

    graph = StateGraph(AgentState)
    graph.add_node("prepare", prepare)
    graph.add_node("respond", respond)
    graph.add_edge(START, "prepare")
    graph.add_edge("prepare", "respond")
    graph.add_edge("respond", END)
    return graph.compile()


def run_agent(llm: LLMClient, channel: str, history: list[ChatTurn], max_history: int = 20) -> str:
    result = build_agent(llm, max_history).invoke({"channel": channel, "history": history})
    return result["reply"]
