# External protocol adaptation

The executable runtime is intentionally simulation-only. No chain keys, external HTTP calls, real funds, or official integrations are included.

| Target | Adaptation | Required validation |
|---|---|---|
| Coinbase / Base | x402 client plus CDP scoped wallet | Bind resource, payee, amount, chain, token, nonce and expiry to an approved quote; reconcile facilitator settlement |
| Circle | USDC wallet and payment adapter | Verify token decimals, chain and transaction finality; wallet spending controls |
| Virtuals | Agent Commerce Protocol discovery and job adapter | Map request, agreement, delivery, evaluation and escrow to durable state transitions |
| ERC-8004 | Identity and reputation indexer | Confirm chain-specific deployment, provenance, revocations and reorg handling |
| Chainlink | Verified external workflow evidence | Verify source, freshness and signatures before policy evaluation |
| MCP / A2A | Capability registry and delegated task adapter | Strict schemas, server allowlists, scoped auth, untrusted content isolation |

## Live settlement design (not implemented)
Reserve budget transactionally; persist signed quote digest and outbox event before dispatch; use a durable worker with provider idempotency keys. Reconcile uncertain sends by provider lookup, never blind retries. Only finalize after verified settlement and delivery. On-chain transfers cannot be rolled back by database transactions. Use separate isolated signing service, multisig or delegated credentials, testnet-only validation, security review, and operational limits before any real funds.

## GraphRAG evolution
Replace fixture graph with versioned evidence edges in Neo4j, a canonical agent and wallet index, vector search for capability descriptions, bounded graph expansion, re-ranking and citation-aware synthesis. Treat registry claims as untrusted. An LLM may propose plans but must never authorize or sign a payment. Measure retrieval recall, false trust acceptance, evidence completeness, budget violations and replay safety.

## Production checklist
OIDC and tenant-scoped RBAC, distinct approval principals, managed secrets, TLS, rate limiting, PostgreSQL migrations, transactional outbox, durable audit export, backup recovery drills, tracing and alerting, dependency lock and security scanning, integration and load tests. Current SQLite ledger is single-node only; API token maps to one tenant; rotating it changes the tenant identity. No claims of audit immutability or production certification.
