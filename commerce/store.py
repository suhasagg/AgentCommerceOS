"""Single-node transactional demo ledger. No external payment side effects."""
import hashlib
import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from .models import Order, OrderRequest, Plan
from .policy import decide, DAILY_LIMIT
from .workflow import plan_order

class Conflict(Exception): pass
class Missing(Exception): pass

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)

def digest_for(order_id, request, plan):
    payload = {"id": order_id, "request": request.model_dump(), "plan": plan.model_dump()}
    return hashlib.sha256(canonical(payload).encode()).hexdigest()

class Store:
    def __init__(self, path: str):
        self.path = path
        with self.transaction() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS orders (
                id TEXT PRIMARY KEY, owner TEXT NOT NULL, idem TEXT NOT NULL,
                body TEXT NOT NULL, UNIQUE(owner, idem))""")
            db.execute("""CREATE TABLE IF NOT EXISTS ledger (
                order_id TEXT PRIMARY KEY, owner TEXT NOT NULL, day TEXT NOT NULL,
                amount INTEGER NOT NULL CHECK(amount > 0), receipt TEXT NOT NULL)""")
            db.execute("""CREATE TABLE IF NOT EXISTS audit (
                seq INTEGER PRIMARY KEY, order_id TEXT NOT NULL,
                event TEXT NOT NULL, at TEXT NOT NULL)""")

    @contextmanager
    def transaction(self):
        db = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        try:
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def _event(self, db, order_id, event):
        db.execute("INSERT INTO audit(order_id,event,at) VALUES(?,?,?)",
                   (order_id,event,datetime.now(timezone.utc).isoformat()))

    def _load(self, db, owner, order_id):
        row = db.execute("SELECT body FROM orders WHERE owner=? AND id=?", (owner,order_id)).fetchone()
        if row is None: raise Missing()
        return Order.model_validate_json(row[0])

    def _save(self, db, order):
        db.execute("UPDATE orders SET body=? WHERE id=?", (order.model_dump_json(), order.id))

    def create(self, owner, idem, request):
        with self.transaction() as db:
            row = db.execute("SELECT body FROM orders WHERE owner=? AND idem=?", (owner,idem)).fetchone()
            if row:
                existing = Order.model_validate_json(row[0])
                if existing.request != request: raise Conflict("Idempotency key reused with different request")
                return existing
            plan = plan_order(request)
            order_id = str(uuid.uuid4())
            status = {"allow":"ready", "approval_required":"pending", "deny":"denied"}[plan.decision]
            order = Order(id=order_id, request=request, plan=plan,
                          digest=digest_for(order_id, request, plan), status=status)
            db.execute("INSERT INTO orders VALUES(?,?,?,?)",(order.id,owner,idem,order.model_dump_json()))
            self._event(db,order.id,"created:"+status)
            return order

    def get(self, owner, order_id):
        with self.transaction() as db:
            return self._load(db,owner,order_id)

    def approve(self, owner, order_id, digest):
        with self.transaction() as db:
            order = self._load(db,owner,order_id)
            if order.status != "pending" or order.digest != digest or digest_for(order.id,order.request,order.plan) != digest:
                raise Conflict("Approval does not match pending order")
            if decide(order.request,order.plan.offer)[0] == "deny":
                raise Conflict("Policy no longer permits offer")
            order.status = "ready"
            self._save(db,order)
            self._event(db,order.id,"approved")
            return order

    def settle(self, owner, order_id):
        with self.transaction() as db:
            order = self._load(db,owner,order_id)
            if order.status == "settled": return order
            if order.status != "ready": raise Conflict("Order not ready")
            if order.digest != digest_for(order.id,order.request,order.plan):
                raise Conflict("Order digest mismatch")
            decision,_ = decide(order.request,order.plan.offer)
            if decision == "deny": raise Conflict("Policy denied")
            if decision == "approval_required" and not db.execute(
                "SELECT 1 FROM audit WHERE order_id=? AND event='approved'", (order.id,)
            ).fetchone(): raise Conflict("Approval required")
            amount = order.plan.offer.price
            day = datetime.now(timezone.utc).date().isoformat()
            spent = db.execute("SELECT COALESCE(SUM(amount),0) FROM ledger WHERE owner=? AND day=?", (owner,day)).fetchone()[0]
            if spent + amount > DAILY_LIMIT: raise Conflict("Daily spending limit exceeded")
            # Deterministic local service delivery; no remote API or chain call.
            result = {"capability": order.request.capability, "provider": order.plan.offer.agent,
                      "evidence": order.plan.offer.evidence, "mode": "fixture"}
            if not result["evidence"]: raise Conflict("Service evaluation failed")
            receipt = {"mode":"simulation", "order_id":order.id,"amount":amount,
                       "currency":"USDC_MICRO","delivery":result}
            db.execute("INSERT INTO ledger VALUES(?,?,?,?,?)",(order.id,owner,day,amount,canonical(receipt)))
            order.status,order.receipt = "settled",receipt
            self._save(db,order)
            self._event(db,order.id,"simulated_settlement")
            return order

    def audit(self, owner, order_id):
        with self.transaction() as db:
            self._load(db,owner,order_id)
            return [{"event":e,"at":t} for e,t in db.execute(
                "SELECT event,at FROM audit WHERE order_id=? ORDER BY seq",(order_id,))]
