import pytest
from fastapi.testclient import TestClient
from commerce.api import create_app
from commerce.models import OrderRequest
from commerce.graph import retrieve

KEY = "client-key-" + "a"*32
APPROVAL = "approval-key-" + "b"*32
AUTH = {"Authorization":"Bearer "+KEY}

@pytest.fixture
def client(tmp_path):
    return TestClient(create_app(str(tmp_path/"test.db"),KEY,APPROVAL))

def create(client, budget=250000, idem="request-123", capability="research"):
    return client.post("/v1/orders", headers={**AUTH,"Idempotency-Key":idem},
                       json={"goal":"Research", "capability":capability,"budget":budget})

def test_graph_blocks_shared_wallet():
    results = retrieve(OrderRequest(goal="Research",capability="research",budget=250000))
    assert [x.agent for x in results] == ["atlas","orion"]
    assert all(x.evidence for x in results)

def test_approval_and_settlement(client):
    order = create(client).json()
    path = "/v1/orders/"+order["id"]
    assert order["status"] == "pending"
    assert client.post(path+"/settle",headers=AUTH).status_code == 409
    assert client.post(path+"/approve",headers=AUTH,json={"digest":order["digest"]}).status_code == 403
    headers={**AUTH,"X-Approval-Key":APPROVAL}
    assert client.post(path+"/approve",headers=headers,json={"digest":"0"*64}).status_code == 409
    assert client.post(path+"/approve",headers=headers,json={"digest":order["digest"]}).json()["status"] == "ready"
    first=client.post(path+"/settle",headers=AUTH).json()
    assert first["status"] == "settled"
    assert first["receipt"]["mode"] == "simulation"
    assert client.post(path+"/settle",headers=AUTH).json() == first
    assert len(client.get(path+"/audit",headers=AUTH).json()) == 3

def test_idempotency(client):
    first=create(client).json()
    assert create(client).json()["id"] == first["id"]
    assert create(client,100000).status_code == 409

def test_budget_and_deny(client):
    assert create(client,90000).json()["status"] == "ready"
    assert create(client,1000,idem="request-456").json()["status"] == "denied"

def test_auth(client):
    assert client.get("/v1/orders/anything").status_code == 401
    assert client.get("/v1/orders/anything",headers=AUTH).status_code == 404

def test_daily_limit(client):
    for i in range(25):
        o=create(client,90000,idem=f"daily-{i:03}").json()
        assert client.post("/v1/orders/"+o["id"]+"/settle",headers=AUTH).status_code == 200
    o=create(client,90000,idem="daily-026").json()
    assert client.post("/v1/orders/"+o["id"]+"/settle",headers=AUTH).status_code == 409

def test_strict_budget(client):
    assert create(client,1.5).status_code == 422
