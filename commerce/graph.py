"""Bounded, indexed relationship retrieval over a synthetic registry."""
from collections import defaultdict, deque
from .models import Offer, OrderRequest

AGENTS = {
    "atlas": {"wallet": "demo:atlas", "price": 120_000, "rep": 92, "caps": ["research", "risk"]},
    "orion": {"wallet": "demo:orion", "price": 80_000, "rep": 82, "caps": ["research"]},
    "nova": {"wallet": "demo:nova", "price": 200_000, "rep": 96, "caps": ["risk", "analytics"]},
    "shadow": {"wallet": "demo:shared", "price": 10_000, "rep": 99, "caps": ["research"]},
    "echo": {"wallet": "demo:shared", "price": 15_000, "rep": 98, "caps": ["analytics"]},
}
BLOCKED_WALLETS = frozenset({"demo:shared"})

class RegistryGraph:
    def __init__(self, profiles):
        self.profiles = profiles
        self.edges = defaultdict(list)
        self.wallet_owners = defaultdict(set)
        for agent, p in sorted(profiles.items()):
            a, w = f"agent:{agent}", f"wallet:{p['wallet']}"
            self.wallet_owners[p["wallet"]].add(agent)
            for cap in sorted(p["caps"]):
                self.edges[f"capability:{cap}"].append(("provided_by", a))
            self.edges[a].append(("controls", w))
            self.edges[w].append(("controlled_by", a))
            self.edges[a].append(("fixture_reputation", f"reputation:{p['rep']}"))

    def walk(self, root, max_hops=3, max_edges=100):
        if not 1 <= max_hops <= 4 or not 1 <= max_edges <= 500:
            raise ValueError("Traversal bounds exceeded")
        queue, visited, result = deque([(root, 0)]), {root}, []
        while queue and len(result) < max_edges:
            node, depth = queue.popleft()
            if depth >= max_hops:
                continue
            for relation, target in self.edges.get(node, ()):
                if len(result) >= max_edges:
                    break
                result.append((node, relation, target))
                if target not in visited:
                    visited.add(target)
                    queue.append((target, depth + 1))
        return result

    def trust(self):
        return {agent: p["wallet"] not in BLOCKED_WALLETS
                and len(self.wallet_owners[p["wallet"]]) == 1
                for agent, p in self.profiles.items()}

    def offers(self, request):
        root = f"capability:{request.capability}"
        trust = self.trust()
        candidates = []
        for source, relation, target in self.walk(root, max_hops=1):
            if relation != "provided_by":
                continue
            agent = target.split(":", 1)[1]
            p = self.profiles[agent]
            if not trust[agent] or p["price"] > request.budget:
                continue
            evidence = [f"{source} -> {relation} -> {target}"]
            evidence += [f"{a} -> {r} -> {b}" for a,r,b in self.walk(target, max_hops=1)]
            candidates.append(Offer(agent=agent, capability=request.capability, wallet=p["wallet"],
                                    price=p["price"], reputation=p["rep"], evidence=evidence))
        return sorted(candidates, key=lambda x: (-x.reputation, x.price, x.agent))

def retrieve(request: OrderRequest) -> list[Offer]:
    return RegistryGraph(AGENTS).offers(request)
