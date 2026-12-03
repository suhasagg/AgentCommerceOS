"""Native hierarchical LangGraph with parallel specialists and bounded fallback.

State is JSON-compatible for persistent checkpoint serialization. Financial authority
remains in the Store; checkpoint data is never an authorization credential.
"""
from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from .models import OrderRequest, Offer, Plan
from .graph import retrieve, RegistryGraph, AGENTS
from .policy import decide

class State(TypedDict, total=False):
    request: dict
    candidates: list[dict]
    trusted: dict[str, bool]
    selected: dict | None
    excluded: list[str]
    attempts: int
    plan: dict
    retry: bool

def discovery(state: State):
    return {"candidates": [o.model_dump() for o in retrieve(OrderRequest.model_validate(state["request"]))]}

def trust(state: State):
    return {"trusted": RegistryGraph(AGENTS).trust()}

class DiscoveryState(TypedDict, total=False):
    request: dict
    candidates: list[dict]

class TrustState(TypedDict, total=False):
    request: dict
    trusted: dict[str, bool]

class SpecialistInput(TypedDict):
    request: dict

class DiscoveryOutput(TypedDict):
    candidates: list[dict]

class TrustOutput(TypedDict):
    trusted: dict[str, bool]

def specialist(fn, name, schema, output):
    # Parallel children must not emit shared input channels back into the parent.
    b = StateGraph(schema, input_schema=SpecialistInput, output_schema=output)
    b.add_node(name, fn)
    b.add_edge(START, name)
    b.add_edge(name, END)
    return b.compile()

def supervisor(state: State):
    return {"excluded": [], "attempts": 0}

def negotiation(state: State):
    request = OrderRequest.model_validate(state["request"])
    offers = [Offer.model_validate(o) for o in state["candidates"]]
    eligible = [o for o in offers if state["trusted"].get(o.agent, False)
                and o.agent not in state["excluded"] and decide(request, o)[0] != "deny"]
    return {"selected": eligible[0].model_dump() if eligible else None,
            "attempts": state["attempts"] + 1}

def evaluator(state: State):
    request = OrderRequest.model_validate(state["request"])
    offer = Offer.model_validate(state["selected"]) if state["selected"] else None
    decision, reason = decide(request, offer)
    # Evidence is required for acceptance; a rejected candidate may be replaced.
    invalid = offer is not None and (not offer.evidence or not state["trusted"].get(offer.agent, False))
    retry = bool(invalid and state["attempts"] < 3)
    if invalid:
        decision, reason = "deny", "Missing or untrusted evidence"
    excluded = state["excluded"] + ([offer.agent] if invalid else [])
    return {"plan": Plan(offer=None if invalid else offer,
                         alternatives=[Offer.model_validate(o) for o in state["candidates"]],
                         decision=decision, reason=reason).model_dump(),
            "retry": retry, "excluded": excluded}

def build_workflow(checkpointer=None):
    b = StateGraph(State)
    b.add_node("supervisor", supervisor)
    b.add_node("discovery", specialist(discovery, "retrieve", DiscoveryState, DiscoveryOutput))
    b.add_node("trust", specialist(trust, "wallet_review", TrustState, TrustOutput))
    b.add_node("negotiation", negotiation)
    b.add_node("evaluator", evaluator)
    b.add_edge(START, "supervisor")
    b.add_edge("supervisor", "discovery")
    b.add_edge("supervisor", "trust")
    b.add_edge(["discovery", "trust"], "negotiation")
    b.add_edge("negotiation", "evaluator")
    b.add_conditional_edges("evaluator", lambda s: "negotiation" if s["retry"] else END)
    return b.compile(checkpointer=checkpointer)

workflow = build_workflow()

def plan_order(request: OrderRequest, checkpoint_path=None, thread_id=None) -> Plan:
    data = {"request": request.model_dump()}
    if checkpoint_path is not None:
        if not thread_id:
            raise ValueError("Checkpoint thread ID required")
        from langgraph.checkpoint.sqlite import SqliteSaver
        with SqliteSaver.from_conn_string(checkpoint_path) as saver:
            graph = build_workflow(saver)
            result = graph.invoke(data, {"configurable": {"thread_id": thread_id}, "recursion_limit": 20})
    else:
        result = workflow.invoke(data, {"recursion_limit": 20})
    return Plan.model_validate(result["plan"])
