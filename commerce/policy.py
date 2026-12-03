from .models import Offer, OrderRequest
from .graph import AGENTS, BLOCKED_WALLETS, RegistryGraph

MAX_ORDER = 500_000
APPROVAL_THRESHOLD = 100_000
DAILY_LIMIT = 2_000_000

def decide(request: OrderRequest, offer: Offer | None) -> tuple[str, str]:
    if offer is None:
        return "deny", "No trusted provider matches capability and budget"
    profile = AGENTS.get(offer.agent)
    if not profile or offer.wallet in BLOCKED_WALLETS or not RegistryGraph(AGENTS).trust().get(offer.agent, False):
        return "deny", "Unknown or blocked provider"
    if (offer.wallet != profile["wallet"] or offer.price != profile["price"]
            or offer.reputation != profile["rep"] or offer.capability != request.capability
            or request.capability not in profile["caps"]):
        return "deny", "Provider terms mismatch"
    if not 0 < offer.price <= min(request.budget, MAX_ORDER) or offer.reputation < 80:
        return "deny", "Budget or trust constraint violated"
    if offer.price > APPROVAL_THRESHOLD:
        return "approval_required", "Human approval required for exact offer"
    return "allow", "Within trusted provider and per-order limits"
