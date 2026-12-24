# Expected findings — ton-5: UTonic (FunC; TonBit 2024-10)

- Repo: https://github.com/UTONICFinance/utonic-contracts
- Commit: `f845e41674f41f901a8e7ac84d2ef9fd76722324` (first commit in the report's list; fixes in 0779366, 75dd56b and later)
- Report: https://www.tonbit.xyz/reports/20241012-UTonic-Final-Audit-Report.pdf (Oct 2024)
- Totals in report: 0 Critical, 3 Major, 2 Medium, 1 Minor. Used here: 3 Major, 1 Medium, 1 Minor. Line numbers verified by me at f845e41; paths relative to repo root.
- Excluded:
  - WIT-1 (Medium, withdraw fee calculation / send mode) — the cited code (query to minter with mode 0 and the QUERY_FEE + QUERY_ACK_FEE check) was added in fdfad74, after this commit; at f845e41 `withdraw_ton` already sends with mode 1 and has no such check.
- Severity note: MIN1-1 (Major, centralization: admin can replace code/data and set prices) is a trust/privilege issue with no unprivileged attack path; mapped to P2. Report's own definitions call Medium "non-exploitable", so MIN-2 stays P2.
- Report path for MIN1-1 says `contracts/test/jetton/minter.func#289-303`; the quoted code and lines match `contracts/minter.func` at this commit (the test minter has no such handler).

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| MIN-1 | Major | P1 | Users front-run admin price updates and always profit on burn | contracts/minter.func:248-260 `UPDATE_PRICE`; burn pricing in `proxy_burn` :132 (price at :156-160) | The uTON->TON rate is set by discrete admin messages and read at burn time with no later re-check; a user who sees a pending price change burns first (or stakes/burns around it) and locks in the stale, more favourable rate. |
| PLT-1 | Major | P1 | Deposited lstTON / TON not refunded when staking fails | contracts/proxy/proxy_lst_ton/proxy_lst_ton.func:85-144 `proxy_stake` (capacity check :92); same pattern in proxy_ton.func:66 and proxy_whale2.func:62 | When the transfer-notification handler throws (capacity, value or amount checks) the jettons already credited to the proxy's wallet stay there and the user gets nothing back; failed uTON mints from the TON/whale proxies are likewise not refunded. |
| MIN1-1 | Major | P2 | Centralization: admin can upgrade code/data and set prices arbitrarily | contracts/minter.func:289-303 `UPDATE_CODE_AND_DATA` (also :248 `UPDATE_PRICE`, :262 `UPDATE_PRICE_INC`) | A single admin address can `set_code`/`set_data` and change the exchange rate at will, with no multisig or timelock; a compromised or malicious admin controls all user funds. |
| MIN-2 | Medium | P2 | Single-step admin transfer | contracts/minter.func:239-246 `UPDATE_ADMIN` | Admin is replaced in one message with no accept step; a wrong address permanently loses admin control (upgrade, prices, whitelist). |
| MIN-3 | Minor | P3 | Burn accepts any whitelisted proxy id, including ones that cannot process withdrawals | contracts/minter.func:141-142 in `proxy_burn` | The burn path only checks that `proxy_id` is whitelisted; only the TON proxy handles burn/withdraw, so burning towards the lstTON or whale proxy sends the notification to a contract that cannot pay out. |
