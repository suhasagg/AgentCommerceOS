"""Native LangGraph orchestration with deterministic specialist nodes."""
from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from .models import OrderRequest, Offer, Plan
from .graph import retrieve
from .policy import decide

class State(TypedDict, total=False):
    request: OrderRequest
    candidates: list[Offer]
    selected: Offer | None
    plan: Plan

def discovery(state: State):
    return {"candidates": retrieve(state["request"])}

def negotiation(state: State):
    eligible = [o for o in state["candidates"] if decide(state["request"], o)[0] != "deny"]
    return {"selected": eligible[0] if eligible else None}

def evaluator(state: State):
    decision, reason = decide(state["request"], state["selected"])
    return {"plan": Plan(offer=state["selected"], alternatives=state["candidates"],
                         decision=decision, reason=reason)}

builder = StateGraph(State)
builder.add_node("discovery", discovery)
builder.add_node("negotiation", negotiation)
builder.add_node("evaluator", evaluator)
builder.add_edge(START, "discovery")
builder.add_edge("discovery", "negotiation")
builder.add_edge("negotiation", "evaluator")
builder.add_edge("evaluator", END)
workflow = builder.compile()

def plan_order(request: OrderRequest) -> Plan:
    return workflow.invoke({"request": request})["plan"]
