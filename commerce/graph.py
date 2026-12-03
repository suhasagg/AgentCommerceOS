"""Bounded relationship retrieval; fixture graph, not on-chain attestation."""
from .models import Offer, OrderRequest

AGENTS = {
    "atlas": {"wallet": "demo:atlas", "price": 120_000, "rep": 92, "caps": ["research", "risk"]},
    "orion": {"wallet": "demo:orion", "price": 80_000, "rep": 82, "caps": ["research"]},
    "nova": {"wallet": "demo:nova", "price": 200_000, "rep": 96, "caps": ["risk", "analytics"]},
    "shadow": {"wallet": "demo:shared", "price": 10_000, "rep": 99, "caps": ["research"]},
    "echo": {"wallet": "demo:shared", "price": 15_000, "rep": 98, "caps": ["analytics"]},
}
BLOCKED_WALLETS = frozenset({"demo:shared"})

def retrieve(request: OrderRequest) -> list[Offer]:
    results = []
    for agent, profile in AGENTS.items():
        if request.capability not in profile["caps"] or profile["price"] > request.budget:
            continue
        wallet = profile["wallet"]
        peers = sorted(k for k, v in AGENTS.items() if k != agent and v["wallet"] == wallet)
        if wallet in BLOCKED_WALLETS or peers:
            continue
        evidence = [
            f"capability:{request.capability} -> provides <- agent:{agent}",
            f"agent:{agent} -> controls -> wallet:{wallet}",
            f"agent:{agent} -> fixture_reputation -> {profile['rep']}",
        ]
        results.append(Offer(agent=agent, capability=request.capability, wallet=wallet,
                             price=profile["price"], reputation=profile["rep"], evidence=evidence))
    return sorted(results, key=lambda x: (-x.reputation, x.price, x.agent))
