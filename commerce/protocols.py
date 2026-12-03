"""Protocol-shaped simulation adapters; no external transaction or signing."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

class PaymentIntent(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    order_id: str
    digest: str = Field(pattern=r"^[a-f0-9]{64}$")
    payee: str = Field(pattern=r"^demo:[a-z0-9_-]+$")
    amount: int = Field(gt=0, le=500_000, strict=True)
    currency: Literal["USDC_MICRO"] = "USDC_MICRO"
    network: Literal["simulation"] = "simulation"

class SimulationAdapter:
    """Deterministic local receipt. The ledger is the source of truth."""
    def deliver(self, intent: PaymentIntent, capability: str, provider: str, evidence: list[str]):
        if not evidence:
            raise ValueError("Service evaluation failed")
        return {"mode": "simulation", "order_id": intent.order_id,
                "amount": intent.amount, "currency": intent.currency,
                "delivery": {"capability": capability, "provider": provider,
                             "evidence": evidence, "mode": "fixture"}}
