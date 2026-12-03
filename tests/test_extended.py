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
