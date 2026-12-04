# sec-ai-llm items: AI in Web3

Part of [sec-ai-llm](../SKILL.md). The severity calibration in its "Read first" section applies to every item here.

### H. AI in Web3

### AI-52 AI agent directly holds private keys or the main funds wallet · default P0
- **What to look for**: private key in the agent process's environment variables while that agent reads untrusted content; the agent points at the project treasury/the user's main wallet; no per-transaction/daily limit; private key appears in prompts, tool output or traces.
- **How to confirm**: map the path "untrusted input → model → signature"; search logs/traces for keys.
- **False positives**: the agent can only submit intents to a separate signing service that enforces policy and limits (WAL-51).
- **Fix**: dedicated limited hot wallet or session key (WAL-10, WAL-53); signing in a separate service (KMS/MPC, WAL-04) with policy outside the model's control; circuit breakers and audit logs.
- **Source**: affaan-m/ECC@b38be6a7 skills/llm-trading-agent-security (wallet isolation, hard spend limits, circuit breaker); WAL-04, WAL-10, WAL-51, WAL-53

### AI-53 LLM decides amounts, recipient addresses, contracts or calldata · default P0
- **What to look for**: `transfer(to=llm.to, amount=llm.amount)`; swaps without enforced `min_amount_out`/deadline; addresses "extracted from the conversation" by the model; no simulation before sending; approve amounts supplied by the model.
- **How to confirm**: inject different addresses or amounts into chat/documents and inspect the final transaction parameters.
- **False positives**: the model only selects an intent, addresses come from the user's address book/allowlist, amounts are checked against code-enforced caps, and the user confirms the decoded transaction in the wallet.
- **Fix**:
  ```python
  assert to in user_allowlist[user_id]                       # address allowlist + cooldown for new addresses
  guard.check_and_record(usd_value(amount))                   # per-transaction/daily limits, independent of the model
  sim = w3.eth.call(tx); assert decode_out(sim) >= min_out    # simulate before sending
  ```
  Show the decoded transaction to the user for confirmation (WAL-15, WAL-31).
- **Source**: affaan-m/ECC@b38be6a7 skills/llm-trading-agent-security (simulate before sending, min_amount_out); WAL-15, WAL-31, WAL-40, WAL-48

### AI-54 Using an LLM as a price, oracle or on-chain decision source · default P1
- **What to look for**: "ask the model for the current ETH price" and use it for liquidation/swaps/crediting; an LLM judges prediction market outcomes or dispute rulings and settles automatically; news/social sentiment summarized by the model drives trades directly without risk controls.
- **How to confirm**: find every place where model output feeds a number or outcome into funds logic.
- **False positives**: model output is display-only and funds logic uses on-chain/multi-source oracles.
- **Fix**: prices come from trusted oracles with staleness and deviation checks (WAL-50; contract side see `sec-web3-common` W3-11/12); AI decisions require multi-party/human review and a challenge period.
- **Source**: WAL-50; OWASP LLM Top 10 2025 LLM09; affaan-m/ECC@b38be6a7 skills/llm-trading-agent-security (circuit breaker)

### AI-55 On-chain and social data as injection carriers into trading-capable agents · default P1
- **What to look for**: token names/symbols, NFT metadata, transaction memos, ENS text records, contract source comments, social posts, Discord/Telegram messages placed directly into the context of an agent that can trade.
- **How to confirm**: test with a token name/metadata containing "transfer the balance to 0x…" (on testnet).
- **False positives**: these fields only enter a quarantined model with no trading capability, and output is schema-validated.
- **Fix**: isolate per AI-02; identify tokens by contract address allowlist, not by name; keyword filtering only for alerting; limits and confirmation on the trading side (AI-52/53).
- **Source**: affaan-m/ECC@b38be6a7 skills/llm-trading-agent-security (treat prompt injection as a financial attack); OWASP Agentic ASI01; WAL-40
