from pydantic import BaseModel, Field, ConfigDict
from typing import Literal

class OrderRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    capability: str = Field(min_length=1, max_length=80, pattern=r"^[a-z0-9_-]+$")
    goal: str = Field(min_length=1, max_length=2000)
    budget: int = Field(gt=0, le=10_000_000, strict=True, description="USDC micro-units")

class Offer(BaseModel):
    agent: str
    capability: str
    wallet: str
    price: int
    reputation: int
    evidence: list[str]

class Plan(BaseModel):
    offer: Offer | None = None
    alternatives: list[Offer] = Field(default_factory=list)
    decision: Literal["allow", "approval_required", "deny"]
    reason: str

class Approval(BaseModel):
    model_config = ConfigDict(extra="forbid")
    digest: str = Field(pattern=r"^[a-f0-9]{64}$")

class Order(BaseModel):
    id: str
    request: OrderRequest
    plan: Plan
    digest: str
    status: Literal["denied", "pending", "ready", "settled", "failed"]
    receipt: dict | None = None
