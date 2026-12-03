from concurrent.futures import ThreadPoolExecutor
from fastapi.testclient import TestClient
from commerce.api import create_app
from commerce.graph import RegistryGraph, AGENTS
from commerce.intelligence import synthesize
from commerce.models import OrderRequest
from commerce.store import Store
from commerce.workflow import plan_order

REQUEST = OrderRequest(capability="research", goal="Research", budget=90000)
KEY = "k"*32
APPROVAL = "a"*32
AUTH = {"Authorization": "Bearer "+KEY}

def test_bounded_walk():
    graph = RegistryGraph(AGENTS)
    edges = graph.walk("capability:research", max_hops=3, max_edges=4)
    assert len(edges) == 4
    assert not graph.trust()["shadow"]

def test_native_checkpoint(tmp_path):
    path = str(tmp_path/"checkpoint.db")
    result = plan_order(REQUEST, path, "test-thread")
    assert result.offer.agent == "orion"
    from langgraph.checkpoint.sqlite import SqliteSaver
    with SqliteSaver.from_conn_string(path) as saver:
        snapshot = saver.get_tuple({"configurable":{"thread_id":"test-thread"}})
        assert snapshot is not None

def test_grounded_evidence():
    result = synthesize(REQUEST)
    assert result["mode"] == "deterministic"
    assert result["claims"]
    for claim in result["claims"]:
        assert result["evidence"][claim["citations"][0]] == claim["text"]

def test_parallel_replay_and_outbox(tmp_path):
    store = Store(str(tmp_path/"ledger.db"))
    order = store.create("tenant","same-request",REQUEST)
    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(lambda _: store.settle("tenant", order.id), range(12)))
    assert all(r.receipt == results[0].receipt for r in results)
    assert store.metrics("tenant")["settled_count"] == 1
    events = store.pending_events("tenant")
    assert len(events) == 1
    assert store.pending_events("other") == []
    assert store.acknowledge("tenant",events[0]["event_id"])["acknowledged"]
    assert store.acknowledge("tenant",events[0]["event_id"])["acknowledged"]
    assert store.pending_events("tenant") == []

def test_metrics_and_intelligence_api(tmp_path):
    client = TestClient(create_app(str(tmp_path/"api.db"),KEY,APPROVAL))
    assert client.get("/v1/metrics").status_code == 401
    assert client.get("/v1/metrics",headers=AUTH).json()["settled_count"] == 0
    data = client.post("/v1/intelligence",headers=AUTH,json=REQUEST.model_dump()).json()
    assert data["offers"][0]["agent"] == "orion"

def test_evaluator_falls_back_when_evidence_missing(monkeypatch):
    import commerce.workflow as runtime
    from commerce.graph import retrieve
    request = OrderRequest(capability="research", goal="Research", budget=250000)
    offers = retrieve(request)
    offers[0].evidence = []
    monkeypatch.setattr(runtime, "retrieve", lambda _: offers)
    result = runtime.plan_order(request)
    assert result.offer.agent == "orion"
    assert result.decision == "allow"

def test_concurrent_daily_cap(tmp_path):
    from commerce.store import Conflict
    store = Store(str(tmp_path/"cap.db"))
    orders = [store.create("tenant",f"request-{i:03}",REQUEST) for i in range(28)]
    def settle(order):
        try:
            return store.settle("tenant",order.id).status
        except Conflict:
            return "blocked"
    with ThreadPoolExecutor(max_workers=8) as pool:
        outcomes = list(pool.map(settle,orders))
    assert outcomes.count("settled") == 25
    assert outcomes.count("blocked") == 3
    assert store.metrics("tenant")["settled_micro_usdc"] == 2_000_000
