# Architecture and invariants

- Discovery reads a curated fixture relationship graph: capability to provider to wallet; shared or blocked wallets are excluded.
- LangGraph executes discovery, negotiation and evaluator nodes. Ranking prioritizes reputation then price, with explicit policy checks. This is deterministic retrieval and reasoning, not LLM-generated GraphRAG.
- The order digest binds the complete plan and user request to an order identifier. Approval requires a distinct credential and matching digest. The policy is checked again at settlement.
- SQLite BEGIN IMMEDIATE serializes ledger changes. The unique order key prevents duplicate ledger entries. Integer micro-units avoid floating-point money arithmetic.
- The transaction contains local delivery evidence, simulated settlement and audit event. A rollback leaves no local charge. External execution needs an outbox and reconciliation protocol.
- Idempotency is scoped by principal and key; a reused key with changed request is rejected.
- The UI never renders service content as HTML. The demo has no dynamic URLs or wallet signing.

![Workflow](graphics/workflow.svg)
![Trust graph](graphics/trust-graph.svg)
![Settlement](graphics/settlement.svg)
![Protocol roadmap](graphics/integrations.svg)

## Version 0.2.0

The baseline has evolved to parallel specialist subgraphs, a join before negotiation, optional persistent planning checkpoints, bounded graph traversal, and an atomic post-settlement outbox. See [implementation status](implementation-status.md).

![Implemented release](graphics/implemented-v2.svg)
