import hashlib
import hmac
import os
from pathlib import Path
from typing import Annotated
from fastapi import FastAPI, Depends, Header, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from .models import OrderRequest, Approval, Order
from .store import Store, Conflict, Missing
from .intelligence import synthesize
from fastapi import Query

def create_app(db_path=None, api_key=None, approval_key=None):
    key = api_key or os.environ.get("COMMERCE_API_KEY", "")
    approver = approval_key or os.environ.get("COMMERCE_APPROVAL_KEY", "")
    if len(key) < 24 or len(approver) < 24 or key == approver:
        raise RuntimeError("Configure distinct API and approval keys (24+ characters)")
    if os.getenv("COMMERCE_MODE", "simulation") != "simulation":
        raise RuntimeError("Live settlement is intentionally disabled")
    store = Store(db_path or os.getenv("COMMERCE_DB", "commerce.db"))
    app = FastAPI(title="AgentCommerceOS", version="0.2.0")
    owner = os.getenv("COMMERCE_TENANT_ID") or hashlib.sha256(key.encode()).hexdigest()
    def auth(authorization: Annotated[str | None, Header()] = None):
        if not hmac.compare_digest(authorization or "", "Bearer " + key):
            raise HTTPException(401, "Unauthorized")
        return owner
    def approve_auth(x_approval_key: Annotated[str | None, Header()] = None):
        if not hmac.compare_digest(x_approval_key or "", approver):
            raise HTTPException(403,"Approval credential required")

    @app.exception_handler(Conflict)
    async def conflict(request: Request, exc: Conflict):
        return JSONResponse(status_code=409, content={"detail":str(exc)})
    @app.exception_handler(Missing)
    async def missing(request: Request, exc: Missing):
        return JSONResponse(status_code=404, content={"detail":"Order not found"})

    @app.get("/")
    def ui():
        return FileResponse(Path(__file__).parent / "static" / "index.html")
    @app.get("/health")
    def health():
        return {"status":"ok","mode":"simulation"}
    @app.post("/v1/orders", response_model=Order)
    def create(request: OrderRequest, principal: str = Depends(auth),
               idempotency_key: Annotated[str, Header(min_length=8,max_length=128)] = ""):
        if not 8 <= len(idempotency_key) <= 128: raise HTTPException(400,"Idempotency-Key required")
        return store.create(principal,idempotency_key,request)
    @app.get("/v1/orders/{order_id}", response_model=Order)
    def get(order_id: str, principal: str = Depends(auth)):
        return store.get(principal,order_id)
    @app.post("/v1/orders/{order_id}/approve", response_model=Order, dependencies=[Depends(approve_auth)])
    def approve(order_id: str, approval: Approval, principal: str = Depends(auth)):
        return store.approve(principal,order_id,approval.digest)
    @app.post("/v1/orders/{order_id}/settle", response_model=Order)
    def settle(order_id: str, principal: str = Depends(auth)):
        return store.settle(principal,order_id)
    @app.get("/v1/orders/{order_id}/audit")
    def audit(order_id: str, principal: str = Depends(auth)):
        return store.audit(principal,order_id)
    @app.post("/v1/intelligence")
    def intelligence(request: OrderRequest, principal: str = Depends(auth), use_model: bool = False):
        try:
            return synthesize(request, use_model)
        except ValueError:
            raise HTTPException(422, "Synthesis unavailable or invalid")
        except Exception:
            raise HTTPException(502, "Synthesis provider unavailable")

    @app.get("/v1/metrics")
    def metrics(principal: str = Depends(auth)):
        return store.metrics(principal)

    @app.get("/v1/outbox")
    def events(principal: str = Depends(auth), limit: int = Query(100, ge=1, le=100)):
        return store.pending_events(principal, limit)

    @app.post("/v1/outbox/{event_id}/ack")
    def acknowledge(event_id: str, principal: str = Depends(auth)):
        return store.acknowledge(principal,event_id)
    return app
