# Implementation status — 0.2.0

| Design area | Executable now | Remaining work |
|---|---|---|
| Supervisor | Native parallel discovery and trust subgraphs, join and bounded fallback | Open-ended LLM task decomposition |
| Memory | Optional SQLite LangGraph checkpoint storage | Interrupt/resume, checkpoint retention and production database |
| Graph retrieval | Indexed adjacency, bounded walks, wallet-owner index, evidence paths | Live registry ingestion, Neo4j, vector embeddings |
| Synthesis | Deterministic citations; optional hosted model with strict extractive validation | Abstractive grounded synthesis and semantic evaluation |
| Settlement | Typed simulation intent, atomic ledger and durable outbox | External signing, x402 facilitator, live chain and escrow |
| Events | Owner-scoped pending event reads and idempotent acknowledgements | Broker delivery, consumer inbox and retry scheduler |
| Observability | Authenticated ledger/status/outbox counts | OTel, Prometheus, traces and alerting |
| Identity | Optional stable configured tenant ID, separate API/approval keys | Multi-tenant OIDC, RBAC and independent approver identities |
| Validation | Existing tests plus concurrency, checkpoint, evidence and API regression cases | CI confirmation, security audit, load and testnet verification |

The runtime remains simulation-only. No credentials or funds are required for the default path. The optional hosted synthesis endpoint transmits synthetic evidence strings only when explicitly requested and configured. It cannot initiate or approve purchases.

## New endpoints
- POST /v1/intelligence?use_model=false — evidence and extractive citations; independent of commerce.
- GET /v1/metrics — authenticated counts and integer ledger totals.
- GET /v1/outbox — pending local settlement events, at-least-once polling.
- POST /v1/outbox/{event_id}/ack — idempotent acknowledgement. A consumer must durably deduplicate event_id before acknowledgement.

## Configuration
- COMMERCE_CHECKPOINT_DB: optional separate persistent SQLite checkpoint file. Planning uses unique order IDs as thread IDs. Concurrent create retries may leave orphaned checkpoints; add retention and cleanup before production.
- COMMERCE_TENANT_ID: stable owner for single-tenant deployment. Setting it on an existing database does not migrate previously hashed owners.
- OPENAI_API_KEY and COMMERCE_SYNTHESIS_MODEL: optional hosted extractive synthesis credentials. Do not expose keys or set model mode by default.

Existing approval remains an API-driven durable pause, not a LangGraph interrupt. Outbox events record successful simulated settlement atomically; they are not an external payment dispatch queue. A live integration needs a separate pre-dispatch reservation/outbox and reconciliation saga.
