# AgentCommerceOS

### Autonomous agent procurement · Relationship-aware discovery · Policy-controlled settlement

![System architecture](docs/graphics/architecture.svg)

**AgentCommerceOS is an independent, production-oriented reference architecture for the agent economy:** a control plane in which an AI agent can request a capability, discover competing providers, evaluate relationship-based trust, select an offer, obtain authorization and settle a simulated payment with an auditable receipt.

The architectural premise is that **intelligence can propose a commercial action, but deterministic controls must authorize it**. A planner, provider response, reputation claim or LLM output must never be treated as permission to spend money.

> **Implementation status (0.2.0):** executable single-node simulation with native hierarchical LangGraph, optional persistent SQLite checkpoints, bounded indexed graph retrieval, evidence synthesis, policy enforcement, atomic settlement and durable outbox. Optional hosted extractive synthesis is separately invoked; no live payments or remote provider execution. See [implementation matrix](docs/implementation-status.md) for remaining production work. CI success has not yet been established.

## Implementation update — 0.2.0

![Implemented supervisor and outbox](docs/graphics/implemented-v2.svg)

The current release implements a parallel discovery/trust join, bounded evaluator fallback, optional persistent checkpoints, indexed relationship traversal, a typed simulation adapter, transactional outbox with acknowledgement, authenticated metrics, and evidence-grounded synthesis. The historical diagrams below include the original baseline and proposed target architecture; the [implementation matrix](docs/implementation-status.md) is authoritative.

## Contents

- [1. Product vision and use cases](#1-product-vision-and-use-cases)
- [2. Requirements and scope](#2-requirements-and-scope)
- [3. High-level system design](#3-high-level-system-design)
- [4. LangGraph orchestration](#4-langgraph-orchestration)
- [5. Relationship intelligence and GraphRAG](#5-relationship-intelligence-and-graphrag)
- [6. Order lifecycle and data model](#6-order-lifecycle-and-data-model)
- [7. Policy and security architecture](#7-policy-and-security-architecture)
- [8. Settlement consistency and failure recovery](#8-settlement-consistency-and-failure-recovery)
- [9. REST API and end-to-end walkthrough](#9-rest-api-and-end-to-end-walkthrough)
- [10. Distributed production architecture](#10-distributed-production-architecture)
- [11. Web3 ecosystem adaptations](#11-web3-ecosystem-adaptations)
- [12. Observability and evaluations](#12-observability-and-evaluations)
- [13. Run and deploy](#13-run-and-deploy)
- [14. Tests and repository map](#14-tests-and-repository-map)
- [15. Trade-offs and production roadmap](#15-trade-offs-and-production-roadmap)

## 1. Product vision and use cases

Traditional APIs assume a human or application developer selects a vendor, agrees to pricing and manages credentials. Agentic commerce introduces a different problem: an autonomous process must select a service dynamically, reason about its dependencies, establish the terms of engagement and execute only within delegated authority.

| Use case | Example | Control requirement | Status |
|---|---|---|---|
| Agent-to-agent procurement | Purchase market intelligence from a specialist agent | Trust, price and evidence | Fixture workflow |
| Risk intelligence | Compare risk analysis providers before a DeFi operation | Reputation and spend cap | Fixture workflow |
| Analytics procurement | Select a data analysis service | Capability match and approval | Fixture workflow |
| Pay-per-request APIs | Pay for a premium dataset via x402 | Resource-bound payment authorization | Proposed |
| Agent marketplace | Contract another autonomous agent for a task | Escrow, delivery and dispute handling | Proposed |
| Enterprise treasury | Delegate small operational budgets to agents | Tenant-level governance, reconciliation | Proposed |
| Cross-chain commerce | Discover and pay providers across networks | Chain finality, routing and asset controls | Proposed |

### Worked scenario

A research agent has a budget of 0.25 USDC and needs market intelligence. Three fixture providers advertise research: Atlas, Orion and Shadow. Shadow has the highest declared reputation but shares a blocked wallet. It is excluded before ranking. Atlas ranks ahead of Orion by reputation. Its 0.12 USDC offer exceeds the automatic-approval threshold, so a separate approval credential and exact order digest are required. After approval, the settlement operation rechecks policy, enforces the daily budget, records a simulated charge and returns a durable receipt.

This scenario demonstrates **commercial decision-making with constrained autonomy**, not a real purchase of market research.

## 2. Requirements and scope

### Functional requirements

1. Accept a structured goal, capability identifier and integer spending budget.
2. Retrieve compatible providers and evidence paths; exclude blocked/shared wallets.
3. Rank eligible offers deterministically and expose the alternatives.
4. Produce a decision of allow, approval required or deny.
5. Persist the order, decision, digest and lifecycle.
6. Bind approval to the exact order and require a distinct credential.
7. Revalidate authorization and cumulative spend before settlement.
8. Return the same receipt on repeated successful settlement calls.
9. Expose order history through authenticated APIs and a browser console.

### Non-functional requirements

| Dimension | Current mechanism | Production target (not measured) |
|---|---|---|
| Correctness | Integer money, transactional writes, uniqueness constraints | No duplicate debits; zero unauthorized executions |
| Security | Two configured credentials, deny-by-default policy | OIDC, scoped identities, isolated signing, tenant RBAC |
| Durability | SQLite persistent file | Replicated database, backups, recovery drills |
| Latency | Local synchronous discovery and storage | p95 planning under 500 ms excluding external/LLM calls |
| Availability | Single application instance | 99.9% monthly API availability objective |
| Traceability | Provider evidence and audit events | End-to-end trace correlation, tamper-evident export |
| Scalability | Serialized local transactions | Partitioned work queues and tenant-scoped budgets |

The production targets are proposed design objectives, not benchmark results or commitments.

## 3. High-level system design

![System architecture](docs/graphics/architecture.svg)

### Architectural layers

| Layer | Responsibilities | Implementation |
|---|---|---|
| Experience plane | Collect goal, capability, budget; show decision and receipt | Browser console, OpenAPI |
| API boundary | Validate input, authenticate principal, route operations | FastAPI + Pydantic |
| Intelligence plane | Discover and rank providers, evaluate offer | Native LangGraph |
| Trust plane | Relate capabilities, agents, wallets and reputation evidence | In-memory fixture graph |
| Authorization plane | Enforce identity, price, budget and approval | Deterministic Python policy |
| Transaction plane | Persist lifecycle, ledger and audit atomically | SQLite |
| Integration plane | Wallet, agent registry, paid service and chain adapters | Proposed interfaces |
| Operations plane | Health, tests, deployment, future telemetry | Health endpoint, Docker, CI |

The architecture separates **planning**, **authorization** and **execution**. Planning computes a proposal without moving funds. Authorization checks a specific proposal against trusted configuration. Execution is reached only through the settlement endpoint and must revalidate that proposal. A future LLM or remote agent belongs on the planning side, never inside a signing service.

```mermaid
flowchart LR
    U["Client or buyer agent"] --> A["FastAPI"]
    A --> G["LangGraph planner"]
    G --> D["Capability and wallet graph"]
    G --> P["Deterministic policy"]
    P --> O["Persisted order"]
    O --> H["Approval endpoint"]
    O --> S["Settlement endpoint"]
    H --> S
    S --> R["Policy recheck"]
    R --> L["Atomic SQLite ledger"]
    L --> T["Receipt and audit"]
```

The diagram describes logical dependencies, not independently deployed microservices. The current system packages these modules in one Python process.

## 4. LangGraph orchestration

![Commerce workflow](docs/graphics/workflow.svg)

See [commerce/workflow.py](commerce/workflow.py).

The original baseline graph was a small, deterministic state machine (shown for comparison):

```mermaid
flowchart TD
    ST(["START"]) --> D["discovery"]
    D --> N["negotiation"]
    N --> E["evaluator"]
    E --> EN(["END"])
```

The current graph adds supervisor initialization, parallel discovery and trust subgraphs, explicit join, negotiation and evaluator fallback (at most three candidate attempts). Shared state uses JSON-compatible dictionaries for checkpoint storage.

### Shared workflow state

| State key | Type | Producer | Purpose |
|---|---|---|---|
| request | OrderRequest | API / Store | Structured user goal, capability and maximum spend |
| candidates | list of Offer | discovery | Compatible providers with evidence |
| selected | Offer or None | negotiation | First policy-eligible ranked offer |
| plan | Plan | evaluator | Decision, reason, chosen offer and alternatives |

### Node contracts

**Discovery.** Reads the request, calls the relationship retrieval function, and returns candidates. No remote provider calls or wallet operations occur.

**Negotiation.** Iterates through sorted candidates, checks policy eligibility and selects the first acceptable offer. It is a deterministic ranking step rather than an actual negotiation with remote agents.

**Evaluator.** Reapplies policy to the selected offer and constructs a typed Plan. If no candidate survives, the evaluator returns a denial. This evaluator checks policy, not semantic answer quality.

```python
builder.add_edge(START, "discovery")
builder.add_edge("discovery", "negotiation")
builder.add_edge("negotiation", "evaluator")
builder.add_edge("evaluator", END)
workflow = builder.compile()
```

### Human approval and persistence

Approval happens outside the compiled graph, through a persisted pending order and a dedicated REST endpoint. This is not LangGraph interrupt/resume. Optional planning checkpoints are now persisted separately via SqliteSaver when COMMERCE_CHECKPOINT_DB is set. It nevertheless avoids retaining a live workflow process while an operator decides. In a production extension, use persistent checkpoints for multi-step planning, explicit interrupts for approval and bounded retries for evaluator feedback; keep final spending authorization independent of graph state.

### Proposed hierarchical supervisor design

```mermaid
flowchart TD
    S["Supervisor: task decomposition"] --> D["Discovery subgraph"]
    S --> T["Trust subgraph"]
    D --> J["Join candidate evidence"]
    T --> J
    J --> N["Quote and negotiation subgraph"]
    N --> E{"Evaluator passes?"}
    E -->|No, bounded retry| S
    E -->|Yes| P{"Policy gate"}
    P -->|Denied| X["Stop"]
    P -->|Approval required| H["Human review"]
    P -->|Allowed| Q["Durable execution queue"]
    H -->|Approved| Q
    Q --> R["Receipt reconciliation"]
```

This diagram remains a broader extension blueprint: the current implementation includes parallel subgraphs and bounded evaluator fallback, but not open-ended task decomposition or a durable execution queue. Parallel specialists must join before the evaluator consumes their outputs; retries must have a deadline and attempt cap.

## 5. Relationship intelligence and GraphRAG

![Trust graph](docs/graphics/trust-graph.svg)

### Current evidence graph

See [commerce/graph.py](commerce/graph.py). The graph is represented by a Python dictionary, with relationships reconstructed during retrieval. It contains five synthetic providers.

| Agent | Capabilities | Wallet | Price (micro-USDC) | Fixture reputation |
|---|---|---|---:|---:|
| Atlas | research, risk | demo:atlas | 120,000 | 92 |
| Orion | research | demo:orion | 80,000 | 82 |
| Nova | risk, analytics | demo:nova | 200,000 | 96 |
| Shadow | research | demo:shared | 10,000 | 99 |
| Echo | analytics | demo:shared | 15,000 | 98 |

A shared wallet is a conservative rejection rule for this demo. It is not proof of fraud in real marketplaces, where legitimate agents may share custodial infrastructure.

Retrieval proceeds through capability filtering, budget filtering, wallet association checks, exclusion of blocked/shared wallets, evidence construction, and deterministic sorting by descending reputation, ascending price and agent identifier. Policy then applies additional reputation and per-order limits.

Example evidence:
```text
capability:research -> provides <- agent:atlas
agent:atlas -> controls -> wallet:demo:atlas
agent:atlas -> fixture_reputation -> 92
```

The evidence strings explain retrieval decisions, but they are not authenticated on-chain provenance.

### Proposed production knowledge graph

| Entity | Key attributes |
|---|---|
| Agent | Registry ID, chain ID, owner, version, status |
| Capability | Schema, service description, semantic embedding |
| Wallet | Chain, address, custody class, revocation status |
| Offer | Quote ID, asset, amount, expiry, service scope |
| Reputation event | Reviewer, outcome, source, timestamp |
| Tool / service | Endpoint, schema, authorization scopes |
| Payment | Settlement ID, transaction reference, finality |
| Evidence | Source hash, observation time, confidence, validity |

```mermaid
flowchart LR
    A["Agent"] -->|PROVIDES| C["Capability"]
    A -->|CONTROLS| W["Wallet"]
    A -->|QUOTES| O["Offer"]
    A -->|HAS_EVIDENCE| R["Reputation event"]
    A -->|DEPENDS_ON| T["Tool"]
    O -->|SETTLED_BY| P["Payment"]
    R -->|ATTESTED_BY| E["Evidence source"]
    W -->|RELATED_TO| W2["Other wallet"]
```

A production graph ingestion pipeline would normalize registry events, handle chain reorgs, record provenance and materialize freshness-aware relationship edges. Use graph indexes for exact identities, vector retrieval for semantic capability matching and bounded graph traversal for dependency and risk evidence. A reranker would combine relevance and verified reputation; a grounded LLM would synthesize a proposal with citations to evidence IDs. The deterministic policy gateway would then verify the proposal separately.

Suggested GraphRAG controls: maximum hop count, fan-out and token budget; minimum source freshness; cycle detection; provenance deduplication; tenant-aware access; and rejection of unverifiable or revoked attestations. Current code uses an indexed in-memory adjacency graph and bounded traversal, plus an independent evidence synthesis endpoint with optional hosted extractive LLM mode. It does not use Neo4j, embeddings or live registry data.

## 6. Order lifecycle and data model

```mermaid
stateDiagram-v2
    [*] --> pending: Approval required
    [*] --> ready: Allowed
    [*] --> denied: Policy denies
    pending --> ready: Matching digest and credentials
    ready --> settled: Atomic simulated settlement
    settled --> settled: Replay returns receipt
    denied --> [*]
```

Invalid transitions return HTTP 409 and leave state unchanged. The model also defines a failed status, but the current store does not transition into it: execution errors roll back and leave the order ready.

### Data model

See [commerce/models.py](commerce/models.py) and [commerce/store.py](commerce/store.py).

| Model | Important fields |
|---|---|
| OrderRequest | capability, goal, budget |
| Offer | agent, capability, wallet, price, reputation, evidence |
| Plan | selected offer, alternatives, decision, reason |
| Order | id, request, plan, digest, status, receipt |
| Approval | exact SHA-256 order digest |

```mermaid
erDiagram
    ORDERS ||--o| LEDGER : has
    ORDERS ||--o{ AUDIT : records
    ORDERS {
        string id PK
        string owner
        string idem
        string body
    }
    LEDGER {
        string order_id PK
        string owner
        string day
        int amount
        string receipt
    }
    AUDIT {
        int seq PK
        string order_id
        string event
        string at
    }
```

The ER diagram shows logical relations: SQLite tables do not currently enforce foreign keys between them. Orders store a typed JSON body. A uniqueness constraint on (owner, idem) prevents duplicate order creation. A ledger primary key on order_id prevents duplicate charges. Audit events record timestamps in UTC.

The principal defaults to the hash of the configured API key; COMMERCE_TENANT_ID can be configured for stable single-tenant identity. Without a configured stable tenant ID, key rotation changes that principal and therefore access to previously created orders; use a stable tenant identifier and independently rotated credentials in production.

## 7. Policy and security architecture

### Deterministic authorization

See [commerce/policy.py](commerce/policy.py).

| Rule | Value / behavior |
|---|---|
| Maximum request budget | 10,000,000 micro-USDC (10 USDC) |
| Maximum single order | 500,000 micro-USDC (0.5 USDC) |
| Automatic approval ceiling | 100,000 micro-USDC (0.1 USDC), inclusive |
| Daily cumulative settlement cap | 2,000,000 micro-USDC (2 USDC), UTC day |
| Minimum reputation | 80 |
| Provider integrity | Exact wallet, price, reputation and capability must match fixture |
| Blocked wallet | Deny |
| Missing offer | Deny |

An offer priced exactly at the approval ceiling is eligible for automatic authorization if it passes all other checks. Above that ceiling, explicit approval is required. Daily budget is checked at settlement rather than reserved during planning.

### Approval binding

The store computes a SHA-256 digest over canonical JSON containing the order ID, request and complete plan. Approval requires the supplied digest to equal both the persisted digest and its recomputed value. Settlement checks this invariant again.

The digest is a consistency mechanism, not a cryptographic signature or protection from a fully compromised database. Production should bind an authenticated approver, policy version, expiry, asset, network, destination and canonical quote to a signed authorization.

### Threat model

| Threat | Current mitigation | Remaining production requirement |
|---|---|---|
| Unauthorized API calls | Bearer authentication with constant-time comparison | OIDC, short-lived scoped credentials |
| Approval bypass | Separate approval key and matching digest | Distinct identities, RBAC, MFA |
| Offer tampering | Canonical digest and policy recheck | Signed quotes, isolated trust store |
| Sybil / shared-wallet abuse | Fixture wallet exclusion | Verified identity, adversarial graph evaluation |
| Duplicate payment | Unique ledger order ID and atomic transaction | Provider idempotency and reconciliation |
| Budget overspend | Serialized daily cap check | Tenant budget reservation and distributed consistency |
| Malicious provider content | No remote content ingestion; UI uses textContent | Prompt injection defenses, output validation |
| SSRF / tool abuse | No arbitrary URL invocation | Egress allowlists and capability-scoped tools |
| Secret leakage | Environment variables, no committed keys | Vault/KMS, key rotation, TLS |
| Database compromise | Application-level order checks | Access isolation, encrypted backups, tamper-evident audit |

Do not expose the development console to the public internet. The demo is single-tenant, and its two secrets do not establish separate user identities. No rate limiter, remote attestation, signing service or immutable audit storage is implemented.

## 8. Settlement consistency and failure recovery

![Settlement](docs/graphics/settlement.svg)

### Current local settlement sequence

```mermaid
sequenceDiagram
    participant B as Buyer
    participant A as API
    participant S as Store
    participant P as Policy
    participant D as SQLite
    B->>A: POST settle
    A->>S: Authenticated owner and order ID
    S->>D: BEGIN IMMEDIATE
    S->>D: Load order
    alt Already settled
        S-->>A: Existing receipt
    else Ready order
        S->>P: Revalidate offer and digest
        S->>D: Check approval and daily sum
        S->>D: Insert unique ledger record
        S->>D: Update order and append audit
        S->>D: COMMIT
        S-->>A: Simulated receipt
    end
    A-->>B: Order result
```

SQLite serializes write transactions using BEGIN IMMEDIATE. The daily spending calculation, ledger insertion, order status update and audit event occur in the same transaction. A failure rolls back the local writes. A durable outbox event is inserted in the same transaction as each successful settlement. Consumers poll and acknowledge by event ID. This is a local post-settlement notification outbox, not a live payment dispatcher. The fixture delivery only returns capability/provider/evidence metadata; no real service was purchased or independently quality-checked.

### Failure handling

| Failure | Expected behavior |
|---|---|
| Identical create retry | Return previously persisted order |
| Same idempotency key, different request | HTTP 409 |
| No acceptable provider | Persist denied order |
| Missing / invalid approval | HTTP 403 or 409 as appropriate |
| Settlement attempted before approval | HTTP 409 |
| Current policy rejects selected offer | HTTP 409; no ledger write |
| Daily spending cap exceeded | HTTP 409; no ledger write |
| Exception before commit | Roll back local writes |
| Client loses response after successful commit | Retry settlement; return same receipt |
| SQLite lock timeout or storage failure | Error; no custom backoff/recovery implemented |

### Proposed external settlement saga

An external payment cannot be undone by a database rollback. For live integrations, use a durable state machine with explicit uncertain outcomes:

```mermaid
flowchart TD
    P["Approved quote"] --> R["Reserve budget + transactional outbox"]
    R --> W["Durable settlement worker"]
    W --> S["Isolated signer / facilitator"]
    S --> C{"Outcome known?"}
    C -->|Confirmed| F["Record finality and receipt"]
    C -->|Unknown| Q["Reconcile by payment ID"]
    Q --> C
    C -->|Rejected| X["Release reservation if safe"]
    F --> E["Evaluate delivery"]
    E --> A["Finalize or enter dispute workflow"]
```

Use provider idempotency keys, transaction identifiers and explicit finality tracking. Never blindly resend after a timeout. A reconciliation worker must distinguish not submitted, submitted, confirmed, reverted and ambiguous states. Refunds or disputes are separate business operations, not assumed rollbacks. x402 prepayment and escrow-based agent commerce require different delivery sequencing.

## 9. REST API and end-to-end walkthrough

See [commerce/api.py](commerce/api.py). Interactive OpenAPI is available at /docs when the server runs.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | / | Browser console |
| GET | /health | Basic process/mode health |
| POST | /v1/orders | Discover, rank and persist plan |
| GET | /v1/orders/{id} | Read order |
| POST | /v1/orders/{id}/approve | Approve exact pending plan |
| POST | /v1/orders/{id}/settle | Simulate authorized settlement |
| GET | /v1/orders/{id}/audit | Read audit history |

Order routes require Authorization: Bearer with the configured API key. Create additionally requires Idempotency-Key (8–128 characters). Approve additionally requires X-Approval-Key.

### Step 1 — Create a research order

```bash
curl -X POST http://127.0.0.1:8000/v1/orders \
  -H "Authorization: Bearer $COMMERCE_API_KEY" \
  -H 'Idempotency-Key: sample-order-001' \
  -H 'Content-Type: application/json' \
  -d '{"capability":"research","goal":"Compare providers","budget":250000}'
```

Expected result: Atlas selected at 120,000 micro-USDC, Orion listed as an alternative, Shadow excluded, and status pending. Copy the actual returned id and digest.

### Step 2 — Approve

```bash
export ORDER_ID='<returned-id>'
export ORDER_DIGEST='<returned-digest>'
curl -X POST "http://127.0.0.1:8000/v1/orders/$ORDER_ID/approve" \
  -H "Authorization: Bearer $COMMERCE_API_KEY" \
  -H "X-Approval-Key: $COMMERCE_APPROVAL_KEY" \
  -H 'Content-Type: application/json' \
  -d "{\"digest\":\"$ORDER_DIGEST\"}"
```

Expected status: ready.

### Step 3 — Simulate settlement and inspect audit

```bash
curl -X POST "http://127.0.0.1:8000/v1/orders/$ORDER_ID/settle" \
  -H "Authorization: Bearer $COMMERCE_API_KEY"

curl "http://127.0.0.1:8000/v1/orders/$ORDER_ID/audit" \
  -H "Authorization: Bearer $COMMERCE_API_KEY"
```

Expected result: settled, receipt.mode = simulation, amount = 120000, currency = USDC_MICRO. Audit contains created:pending, approved and simulated_settlement. These are illustrative expected outputs derived from the code, not captured execution results.

### Additional 0.2.0 endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| POST | /v1/intelligence | Graph evidence and validated extractive synthesis; no purchase |
| GET | /v1/metrics | Authenticated ledger and outbox counts |
| GET | /v1/outbox | Poll pending committed settlement events |
| POST | /v1/outbox/{event_id}/ack | Idempotently acknowledge a consumed event |

### Error contract

401 indicates missing/invalid API authentication; 403 indicates missing/invalid approval authentication; 404 indicates an order not found for the principal; 409 indicates a lifecycle, policy, digest, cap or idempotency conflict; 422 indicates request validation errors. The create endpoint also explicitly checks the idempotency key and may return 400 for an absent or invalid key.

## 10. Distributed production architecture

The following is a **proposed evolution**, not deployed infrastructure.

```mermaid
flowchart TD
    U["Buyer agents / operators"] --> A["API gateway + OIDC"]
    A --> O["Order service"]
    O --> P["Planner workers"]
    P --> G["Graph + vector retrieval"]
    P --> V["Provider registry adapters"]
    O --> T["Policy / approval service"]
    O --> DB[("PostgreSQL orders and budgets")]
    T --> DB
    DB --> B["Transactional outbox relay"]
    B --> Q["Kafka work and event topics"]
    Q --> W["Settlement workers"]
    W --> K["Isolated signing service"]
    K --> C["Payment networks / facilitators"]
    C --> R["Reconciliation workers"]
    R --> DB
    Q --> M["Telemetry and audit export"]
```

### Service boundaries and ownership

| Service | Owns | Scaling model |
|---|---|---|
| API gateway | Auth, quota, request correlation | Stateless horizontal replicas |
| Order service | Canonical lifecycle and order idempotency | Partition by tenant/order |
| Planner workers | Discovery, ranking and synthesis | Queue-based concurrency and deadlines |
| Registry indexer | Versioned evidence and chain ingestion | Partition by chain and block range |
| Policy service | Authorization rules and versions | Deterministic evaluation, signed policy distribution |
| Budget ledger | Reservations, debits, release | Strongly consistent tenant/account boundary |
| Settlement workers | Dispatch and provider reconciliation | At-least-once delivery, idempotent consumers |
| Signing service | Scoped wallet operations | Isolated credentials, narrow interface |
| Audit pipeline | Append-only exported business events | Partition by tenant, retention policies |

### Storage choices

PostgreSQL would own commercial state and transactional outbox; Neo4j could own relationships and evidence navigation; a vector index could serve semantic capability discovery; Redis could cache public registry lookups and short-lived quota counters. Redis and graph caches must not be authoritative for money or authorization. Kafka would carry business events, not replace the ledger.

### Consistency and concurrency

Use an atomic conditional budget reservation or account-row lock in the ledger service. Order IDs and event IDs should be globally unique. Keep tenant-level spending decisions strongly consistent; allow eventual consistency for search indexes and dashboards. Preserve ordering for lifecycle events by order ID, enforce version checks for stale events, and deduplicate consumers. Use transactional outbox + inbox rather than claiming exactly-once delivery across a database and blockchain.

### Capacity planning example

For an illustrative workload of 100 orders/second, five candidate offers/order yields 500 offer evaluations/second; with a 10% settlement rate the system handles approximately 10 settlement operations/second. At one million orders and an assumed 4 KB/order, the raw order payload alone is approximately 4 GB before indexes, evidence, replicas and logs. Benchmark actual CPU, model latency, graph fan-out, queue delay and database contention before sizing.

The current SQLite implementation serializes even read transactions with BEGIN IMMEDIATE, now performs planning outside the creation write lock and indexes wallet owners, but still scans the synthetic profiles and serializes SQLite transactions. These choices simplify the demo but constrain throughput; move expensive planning outside write locks with versioned revalidation and index wallet relationships.

### Resilience and deployment

Proposed patterns: bounded retries with jitter, per-provider deadlines, circuit breakers, dead-letter queues, reconciliation queues, backpressure, transactional reservations, point-in-time recovery, tested disaster recovery and versioned schema migrations. Use container replicas behind TLS, workload identities, managed databases and least-privilege network policies. Multi-region writes for the same budget require a consistent authority rather than independent regional counters.

## 11. Web3 ecosystem adaptations

![Integrations](docs/graphics/integrations.svg)

These are independent adaptation designs; no official integrations or partnerships are claimed.

| Ecosystem | Adapter responsibilities | Security gate |
|---|---|---|
| Coinbase / Base | x402 service negotiation and scoped wallet execution | Verify asset, amount, destination, network and resource binding |
| Circle / USDC | Wallet/payment operations and treasury reconciliation | Asset identity, decimals, limits and finality |
| Virtuals Protocol | Agent discovery, job agreement, delivery and evaluation | Job terms, escrow conditions and dispute evidence |
| Ethereum / ERC-8004 | Identity and reputation event indexing | Deployment verification, provenance, revocation and reorg handling |
| Chainlink | External verified data/workflow evidence | Source integrity, freshness, authorization |
| MCP / A2A | Typed capability discovery and delegated tasks | Scoped credentials, schemas, allowlists, untrusted content isolation |

### Coinbase / Base: pay-per-request service workflow (proposed)

```mermaid
sequenceDiagram
    participant A as Buyer agent
    participant C as Commerce control plane
    participant V as Paid service
    participant P as Policy gateway
    participant W as Wallet adapter
    A->>C: Request capability
    C->>V: Request service
    V-->>C: Payment terms
    C->>P: Validate exact payment intent
    P-->>C: Authorized or blocked
    C->>W: Approved scoped intent only
    W-->>C: Payment authorization
    C->>V: Retry with payment authorization
    V-->>C: Service response and settlement evidence
    C-->>A: Verified result or reconciliation state
```

An x402 adapter must validate the protocol version and supported network, bind payment terms to the approved service resource, and reconcile settlement without blindly repeating authorizations. A wallet adapter must never sign arbitrary LLM-produced payloads.

### Circle: agentic treasury (proposed)

Introduce stable tenant/account IDs, treasury budget envelopes, wallet balances, reservation and reconciliation ledgers, scoped approvals, transaction finality monitoring and spend alerts. A policy-aware agent could acquire services within a delegated allowance while the treasury service retains authority over budgets and credentials.

### Virtuals: multi-agent marketplace (proposed)

Map marketplace jobs to discover → agree → authorize → deliver → evaluate → settle/dispute. Use GraphRAG to compare provider capabilities, reputation history and service dependencies. Escrow release must depend on verified job terms and applicable evaluator rules, not unconstrained model judgment.

### ERC-8004 / Consensys ecosystem: trust and wallet safety (proposed)

Normalize agent identities across registries, maintain versioned reputation evidence, link ownership and wallet relationships, detect correlated suspicious behaviors and enforce explicit transaction permissions. Shared ownership alone must not be treated as fraud; use evidence-backed scoring and manual review where necessary.

### Chainlink: verifiable commercial decisions (proposed)

Attach signed and freshness-bounded external workflow evidence to commercial decisions. The policy service should reject stale or unverifiable evidence. Store its source and hash alongside the order to support later investigation and reconciliation.

Further details: [integration roadmap](docs/integration-roadmap.md) and [architecture invariants](docs/architecture.md).

## 12. Observability and evaluations

### Current observability

The /health endpoint reports process status and simulation mode, and authenticated audit reads expose lifecycle events. Authenticated /v1/metrics now returns ledger, status and outbox counts. No OpenTelemetry instrumentation, Prometheus exporter or external observability stack is implemented.

### Proposed telemetry

| Signal | Example metric / attribute | Purpose |
|---|---|---|
| Planning | plan_latency_seconds, candidate_count | Discovery performance |
| Retrieval | evidence_coverage, graph_hops | Evidence completeness |
| Policy | policy_decisions_total by reason | Detect denied / unsafe behavior |
| Approvals | approval_wait_seconds | Human workflow bottlenecks |
| Settlement | settlement_attempts_total, reconciliation_age | Detect stuck or ambiguous payments |
| Budget | reserved_amount, settled_amount | Spending invariant monitoring |
| Queue | queue_lag_seconds, dead_letter_total | Operational recovery |

Correlate request, order, workflow, approval and payment IDs. Avoid raw goals, credentials, private wallet metadata and high-cardinality identifiers in metrics; use access-controlled traces and redacted logs.

### Evaluation strategy

| Evaluation | Suggested metric | Acceptance objective |
|---|---|---|
| Capability discovery | Recall@K on labeled requests | Baseline and improve with measured dataset |
| Trust filtering | False acceptance of blocked adversaries | Zero on deterministic regression suite |
| Graph grounding | Supported claims / generated claims | High citation completeness |
| Policy enforcement | Unauthorized settlement count | Zero |
| Replay safety | Duplicate ledger debit count | Zero |
| Budget consistency | Overspend under concurrent requests | Zero |
| Failure recovery | Reconciled ambiguous payments | No unresolved payments beyond agreed SLA |
| Provider quality | Task-specific rubric, evaluator agreement | Defined per service |

Deterministic behavioral, concurrent settlement, checkpoint, evidence and API tests are included. Benchmark datasets, LLM judging, adversarial evaluations, load tests and live protocol tests remain future work.

## 13. Run and deploy

Requires Python 3.11+.

```bash
git clone https://github.com/suhasagg/AgentCommerceOS.git
cd AgentCommerceOS
python -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
export COMMERCE_API_KEY="$(python -c 'import secrets; print(secrets.token_hex(32))')"
export COMMERCE_APPROVAL_KEY="$(python -c 'import secrets; print(secrets.token_hex(32))')"
uvicorn commerce.api:create_app --factory --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000 and enter the generated credentials into the appropriate fields. Open /docs for the API schema. Keep both keys private and distinct.

Docker:

```bash
docker compose up --build
```

Export the same credentials before running Compose. The service binds to localhost and persists the demo ledger in a named volume.

| Environment variable | Purpose |
|---|---|
| COMMERCE_API_KEY | API credential (24+ characters) |
| COMMERCE_APPROVAL_KEY | Separate approval credential (24+ characters) |
| COMMERCE_DB | SQLite file path; defaults to commerce.db |
| COMMERCE_MODE | simulation; other values fail startup |
| COMMERCE_CHECKPOINT_DB | Optional separate SQLite planning checkpoint file |
| COMMERCE_TENANT_ID | Optional stable single-tenant ID |
| OPENAI_API_KEY / COMMERCE_SYNTHESIS_MODEL | Optional hosted extractive synthesis; disabled unless explicitly requested |

## 14. Tests and repository map

```bash
pytest -q
```

Twelve regression tests are included for shared-wallet filtering, approval and settlement, idempotency, budget and denial, authentication, daily caps and strict integer budgets. The initial GitHub Actions run was unsuccessful; logs were unavailable. See [Actions](https://github.com/suhasagg/AgentCommerceOS/actions) for current CI status. The test suite should be rerun before any deployment.

```text
AgentCommerceOS/
├── commerce/
│   ├── api.py                # FastAPI application factory
│   ├── models.py             # Typed request, offer, plan and order
│   ├── graph.py              # Fixture capability/wallet relationships
│   ├── policy.py             # Deterministic authorization rules
│   ├── workflow.py           # Native LangGraph StateGraph
│   ├── store.py              # Orders, approvals, ledger and audit
│   └── static/index.html     # Browser console
├── commerce/intelligence.py  # Evidence synthesis
├── commerce/protocols.py     # Typed simulated payment intent
├── tests/test_commerce.py
├── tests/test_extended.py
├── docs/
│   ├── architecture.md
│   ├── integration-roadmap.md
│   └── graphics/             # Original SVG diagrams
├── .github/workflows/ci.yml
├── Dockerfile
├── compose.yaml
└── pyproject.toml
```

## 15. Trade-offs and production roadmap

| Design choice | Benefit | Cost / limitation |
|---|---|---|
| Deterministic planner | Explainable, reproducible, no model dependency | Cannot interpret arbitrary goals semantically |
| Reputation-first ranking | Predictable quality preference | May favor expensive offers over adequate cheaper ones |
| Fixture graph | Easy offline demonstration | No registry ingestion or real trust attestation |
| Separate approval endpoint | Durable pause without running workflow | No LangGraph checkpoint/resume or identity-level separation |
| SQLite atomic ledger | Simple transaction and replay guarantees locally | Single-node locking and limited throughput |
| Simulation-only settlement | Avoids real financial side effects | No live provider/payment validation |
| Integer micro-units | Precise local arithmetic | Multi-asset decimals and network-specific identifiers needed |

### Delivery roadmap

| Phase | Deliverable | Exit criteria |
|---|---|---|
| 0 — Reference | Current fixture planner and simulated ledger | Verify CI and local smoke test |
| 1 — Reliability | Concurrency tests, dependency lock, migrations, structured logs | Reproducible CI, budget/replay tests under load |
| 2 — Intelligence | Registry ingestion, graph/vector retrieval, grounded synthesis | Labeled retrieval and adversarial trust evaluations |
| 3 — Identity | Stable tenant IDs, OIDC/RBAC, distinct approval principals | Authorization and isolation tests |
| 4 — Testnet commerce | x402 / wallet adapter, durable outbox and reconciliation | Verified testnet outcomes and failure injection |
| 5 — Marketplace | Remote agent job contracts and delivery verification | End-to-end quality and dispute workflows |
| 6 — Production readiness | Isolated signing, key rotation, monitoring, backups, security review | Independent review, incident drills and approved launch controls |

The key engineering contribution of AgentCommerceOS is the boundary between agent intelligence and commercial authority: a proposal is not a payment instruction, an approval binds specific terms, and execution must remain idempotent, policy-constrained and traceable.
