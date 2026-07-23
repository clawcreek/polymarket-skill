# `poly` command reference (agent-facing)

Every command the `poly` CLI exposes, with options, a **read/write** tag, and the JSON shapes you get
back. Upstream source of truth: the CLI's own `docs/COMMANDS.md` — keep this in sync when the CLI changes.

Conventions:
- Global options go **before** the subcommand: `poly [GLOBAL] COMMAND [ARGS]`.
- `-o json` / `--output json` returns full fields; always use it when driving the CLI programmatically.
- `--private-key TEXT` overrides the signer key for one run. Resolution order otherwise:
  `--private-key` → `POLYMARKET_PRIVATE_KEY` env → `~/.config/polymarket/config.json`.
- Exit code: `0` success, `1` failure. On failure with `-o json`, output is `{"error": "<message>"}`.
- **Two addresses:** *signer EOA* (the agent's wallet: signs orders, and is the **funding intake** the
  user sends to) vs *deposit wallet / `api_wallet`* (the Polymarket account: holds the pUSD collateral +
  positions; what polymarket.com shows). Details: [wallet-safety.md](wallet-safety.md).
- **`api_wallet` is resolved from an authoritative source only** — the pinned `wallet_address` or
  Polymarket's own `profiles` lookup; the SDK's derived guess is **refused outright**, and commands fail
  loudly (`No deposit wallet address`) for a signer that has never signed in at polymarket.com. So the
  printed `api_wallet` is trustworthy — but it is the *account*, not a deposit target: the user funds
  the **agent's wallet**, and the agent runs the deposit hop.
- **Collateral is pUSD** (Polymarket's 2026-04 exchange upgrade): `clob balance` = the `api_wallet`'s
  on-chain pUSD balance. Bridged deposits can mint pUSD onto the *agent's wallet* — surface with
  `deposit scan`, move with `deposit send --chain polygon --token PUSD`.

---

## Setup & wallet — WRITE (local config only)

Backed by `~/.config/polymarket/config.json` (`chmod 600`). Keys are never printed.
**Configuring a key does NOT make a brand-new wallet trade-ready** — see [recipes.md](recipes.md)
"Activate a brand-new wallet".

| Command | Args / options | Notes |
|---|---|---|
| `setup` | `--private-key TEXT` (optional; else hidden prompt) | First-time key config. |
| `wallet create` | `--force` (overwrite existing) | Generate a brand-new random wallet. **Never used on Polymarket → must be activated before trading.** |
| `wallet import <PRIVATE_KEY>` | `<PRIVATE_KEY>` required arg | Import an existing key. |
| `wallet show` | — | **READ.** Signer EOA + `api_wallet` + `key_source` (`flag`/`env`/`config.json`) + `wallet_source` (`config.json`/`polymarket_profile`). Honors the full key-resolution order, so it works with the platform-injected env key. |
| `wallet address` | — | **READ.** `api_wallet` (the account) address. **Not** a deposit target — the user funds the *agent's wallet*; the agent deposits. |
| `wallet reset` | `--force` (required to delete) | Delete saved config. |

---

## Market discovery (`markets`) — READ (public, no key needed)

Returns `question`, `yes_price`, `slug` in table mode; `-o json` adds `condition_id`, `yes_token_id`,
`no_token_id`.

| Command | Args / options | Notes |
|---|---|---|
| `markets search <QUERY>` | `<QUERY>` required; `--limit INT` (default 20) | Keyword search across events + markets. |
| `markets get <REF>` | `<REF>` = id, slug, or URL (auto-detected) | Single market. |
| `markets list` | `--limit INT` (default 20); `--closed`/`--active` (default active) | List open or resolved markets. |

> **Event slug ≠ market slug.** `fifwc-tur-usa-2026-06-25` is an *event* with several markets
> (`…-usa`, `…-tur`, `…-draw`). Trading needs the **market** slug — drill down via search/get.

JSON shape (search/list = array; get = object):
```json
[{"question": "...", "slug": "...", "condition_id": "0x...", "yes_price": "0.65",
  "yes_token_id": "12345", "no_token_id": "12346"}]
```

---

## Trading — WRITE (spends real USDC)

`buy`/`sell` are aliases: without `--market` = limit order (`clob create-order`); with `--market` =
market order (`clob market-order`). All build + sign + preview, then require a typed `YES` unless
`--yes`. `--dry-run` previews without submitting (and needs no confirmation).

### `buy` / `sell` (identical options)

| Option | Req | Default | Meaning |
|---|---|---|---|
| `--token-id`/`--token TEXT` \| `--slug TEXT` \| `--url TEXT` | exactly one | — | What to trade. |
| `--outcome TEXT` | optional | `yes` | `yes`/`no`; ignored with `--token-id`. |
| `--usd TEXT` \| `--size TEXT` | one | — | Limit: `--usd` (size = usd÷price, floored) or `--size`. Market: **BUY needs `--usd`**, **SELL needs `--size`**. |
| `--price TEXT` | limit only | — | Per-share price, strictly 0–1, rounded to tick. Required for limit. |
| `--market` | optional | off | Market order instead of limit. |
| `--max-spend TEXT` | optional | = `--usd` | Market BUY fee-inclusive USD cap. |
| `--dry-run` | optional | off | Build + sign + preview only; never submits. |
| `--yes` | optional | off | Skip the typed-`YES` confirmation (required for autonomous submit). |

```bash
poly -o json buy  --slug <market-slug> --outcome yes --usd 1 --price 0.5 --dry-run
poly -o json sell --token-id 472367... --size 10 --price 0.4 --yes
poly -o json buy  --url https://polymarket.com/event/... --outcome yes --usd 2 --market --yes
```

### `clob create-order` (explicit limit) / `clob market-order` (explicit market)

Same targets as above. `create-order`: `--side BUY|SELL` (required), `--price` (required), `--size`/`--usd`.
`market-order`: `--side` (required), `--usd` (BUY) / `--size` (SELL), `--max-spend`, `--order-type FAK|FOK`
(default `FAK`). Both take `--dry-run` and `--yes`.

### `clob post-orders` — batch limit orders

All required, comma-separated, positionally aligned: `--tokens`, `--side`, `--prices`, `--sizes`.
```bash
poly -o json clob post-orders --tokens 111,222 --side BUY --prices 0.4,0.6 --sizes 10,5
```

**With `-o json`, trade commands print TWO objects: a preview, then the result/dry-run.**

Preview (always printed first):
```json
{"market": "Will ...?", "outcome": "Yes", "condition": "0x...", "side": "BUY",
 "token_id": "275777...", "wallet": "0x...", "order": "limit / GTC",
 "price": "0.5 USDC/share", "size": "2 shares", "~notional": "1 USDC", "book_price": "0.61 (BUY)"}
```
Then, on a real submit — the result:
```json
{"result": "ACCEPTED  order_id=0x...  status=PENDING"}   // exit 0
{"result": "REJECTED  code=INVALID_PRICE  message=..."}  // exit 1
```
Or, with `--dry-run` — the signed order (no submission; amounts are integer base units, 6-decimal USDC):
```json
{"dry_run": true, "maker": "0x...", "signer": "0x...", "token_id": "275777...", "side": "BUY",
 "maker_amount": 1000000, "taker_amount": 2000000, "order_type": "GTC",
 "signature_type": 3, "expiration": 0, "wallet": "0x..."}
```

---

## Order management (`clob`) — mostly WRITE (cancels); listing is READ

| Command | Args / options | R/W | Notes |
|---|---|---|---|
| `clob orders` | `--market TEXT` (filter by condition id) | READ | Your open orders. |
| `clob order <ORDER_ID>` | required arg | READ | One order's details. |
| `clob cancel <ORDER_ID>` | required arg | WRITE | Cancel one order. |
| `clob cancel-orders <IDS>` | comma-separated arg | WRITE | Cancel several. |
| `clob cancel-market --market <ID>` | required | WRITE | Cancel all in one market. |
| `clob cancel-all` | `--yes` (skip prompt) | WRITE | Cancel **all** open orders. Typed-`YES` unless `--yes`. |

---

## Account & balances — READ

| Command | Args / options | Notes |
|---|---|---|
| `clob balance --asset-type <collateral\|conditional>` | `--token TEXT` (required for `conditional`) | Human units + `raw` base units. |
| `clob trades` | — | Account trade history. |
| `data positions [ADDRESS]` | `--limit INT` (default 20) | Positions; ADDRESS defaults to your deposit wallet. |
| `data value [ADDRESS]` | — | Portfolio value; defaults to your deposit wallet. |

**Balance JSON** (the `note` explains the pUSD model and the deposit-scan triage for a surprising 0):
```json
{"asset_type": "COLLATERAL", "balance": "1234.567", "raw": "1234567000",
 "note": "balance is for api_wallet, your Polymarket account … Collateral is pUSD … if it reads 0 but the account was funded, run `poly deposit scan` …"}
```

---

## Funding, activation & winnings — WRITE (moves real money; needs owner intent)

| Command | Args / options | Notes |
|---|---|---|
| `deposit scan` | — | **READ.** Every chain's holdings on the **agent's wallet** (USDC/USDT/`PUSD` + gas native), with `sendable` and `gas_needed`. **Always run this before declaring an account unfunded.** |
| `deposit send` | `--chain <name>` `--token <sym>` `--amount <n>` `--wallet <addr>` (optional override) `--yes` | The deposit hop. USDC & co go onto Polymarket's bridge (credits the account as pUSD). **`--token PUSD` on polygon transfers straight into the account** (pUSD is the final collateral — no bridge, no minimum). Refuses cleanly on missing gas / short balance / sub-minimum; **fails loudly if the account wallet can't be resolved** (never bridges to a guessed address). |
| `deposit gasless` | `--chain <name>` `--token <sym>` `--amount <n>` | Sponsored (EIP-7702) transfer for a wallet holding a stable but **no gas**. |
| `deposit status <deposit-address>` | — | **READ.** Bridge leg status: `DEPOSIT_DETECTED → … → COMPLETED`. |
| `deposit deploy` | — | One-time **account activation**: signature-free `WALLET-CREATE` via Polymarket's relayer (needs `POLYMARKET_RELAYER_API_KEY`). Idempotent (`already_deployed: true`). |
| `approve` | — | One-time gasless allowances (USDC/CTF) via the Relayer key. Without it the first live order fails `InsufficientAllowanceError`. |
| `redeem` | `--condition-id TEXT` \| `--slug TEXT` (one of) | Collect winnings from a resolved market (gasless; needs the Relayer key). Find candidates: `data positions` → `redeemable: true`. |
| `report` | — | **READ.** The precomputed hourly scan (`$POLYMARKET_REPORT_URL`): universe + ranked opportunities in one call. |

---

## Gotchas

- **Configuring a key ≠ trade-ready.** A brand-new wallet must be activated: sign in once at
  polymarket.com (creates the account), then `deposit deploy` + `approve` (agent-run, gasless via the
  Relayer key). Unactivated wallets pass `--dry-run` but fail live with `InsufficientAllowanceError`.
- **Signer EOA vs deposit wallet** — `wallet address`, `data positions/value`, and balances use the
  **deposit wallet** (holds the pUSD). The EOA signs — and temporarily holds funds the user sent,
  until the `deposit send` hop moves them in.
- **A 0 balance is a triage, not a verdict** — `deposit scan` first (funds may sit as pUSD/USDC on the
  agent's wallet), pending sub-minimum bridge deposit second, genuinely unfunded last.
  See [wallet-safety.md](wallet-safety.md).
- **`--dry-run` is a signing check, not a readiness check.** It always succeeds if the order is valid.
- **Market-order side semantics** — BUY spends `--usd`; SELL delivers `--size`. Mixing is rejected.
