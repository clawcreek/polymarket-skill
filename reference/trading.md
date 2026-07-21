# Trading: the order flow, the readiness gate, and what rejects an order

Read this before placing the first live order of a session. The owner-consent rule and the
deposit-address red line live in SKILL.md — they are not repeated here in full; this file is the
mechanics.

## 0. Readiness gate — once per session, before the FIRST live order

A clean `--dry-run` only proves **signing** works. It is **not** proof the account can fill. Gate on
all three, once (don't re-run before every order):

1. **Wallet resolves.** `poly -o json wallet show` → prints `api_wallet` plus `wallet_source`
   (`config.json` | `polymarket_profile`). Both are authoritative — poly refuses to guess an address —
   so there is **nothing to hand-verify**. If the command *fails* with "no deposit wallet address", the
   signer has never logged in to Polymarket: say exactly that and stop ([wallet-safety.md](wallet-safety.md)).
2. **Funded — hard stop if not.** `poly -o json clob balance --asset-type collateral`. **If it's `0` or
   below the order size, STOP: do not dry-run, do not scan markets, do not "try anyway".** Ask the user
   to fund in one message (send USDC + a little gas to the agent's wallet; the agent then deposits —
   onboarding step 5), and wait. Trying to trade an unfunded account just spins the whole run.
   (Funded-but-reads-`0`? Re-run `deposit scan`: the deposit hop may not have run, or a sub-minimum
   transfer is pending.)
3. **Approved for trading.** With a Relayer key configured, run **`poly approve`** once (gasless; sets
   the deposit-wallet allowances the exchange needs — the CLI equivalent of the website's
   "Enable Trading"). Without a Relayer key the owner must complete "Enable Trading" on
   polymarket.com first ([onboarding.md](onboarding.md)).

## 1. Order flow

1. **Resolve the market.** `markets search` / `markets get` → the **market** slug or the CLOB
   `token_id` for the outcome. (An *event* slug like `fifwc-tur-usa-2026-06-25` is **not** a *market*
   slug — drill down to the specific market, e.g. `…-usa`.)
2. **Dry-run.** Same order with `--dry-run`: builds + signs locally, submits nothing. Check the preview
   (price, size, notional, **wallet**) matches intent.
3. **Submit.** Re-run with `--yes`, no `--dry-run`. Parse `{"result": "ACCEPTED order_id=… status=…"}`
   or `{"result": "REJECTED code=… message=…"}` **and the exit code**.
4. **Handle errors** — see the table below. Do not retry blindly.
5. **Refresh the dashboard** (`polymarket-dashboard`, same fixed name) — see SKILL.md.

**Market-order semantics:** a market **BUY** spends `--usd`; a market **SELL** delivers `--size`.
Mixing them is rejected up front.

## 2. Size and price limits — per market, never constants

Both are **per-market fields the exchange publishes**. Every number below is what we measured on
**2026-07-16**; treat them as "what it looks like today", not as rules.

### Minimum order size

| Where | Field name (they differ!) |
|---|---|
| CLOB `/markets`, `/sampling-markets` | `minimum_order_size` |
| CLOB `/book`, WS `book` event | `min_order_size` |
| Gamma `/markets` | `orderMinSize` |

- **Measured:** across ~12,000 markets the value is 5 (7752), 15 (3965), 0 (279), plus stragglers
  (25 / 14 / 14.96 / 14.97). **Every currently-active market we sampled (1300+) is 5**; the 15s are
  legacy closed markets. It has changed over time (15 → 5) — **never hardcode it**.
- **Unit = shares.** Strong evidence, but note: **Polymarket's docs never state the unit.** The real
  rejection reads `Size (1.08) lower than the minimum: 5` from a user placing **1.2 shares**
  (`py-clob-client` issue #301), and the official py-sdk example passes the field straight in as
  `size = market.trading.minimum_order_size`.
- **Enforced by the exchange, not the client** — the SDK has no min-size check, so an undersized order
  comes back as HTTP 400:
  `{"error": "order <hash> is invalid. Size (1.08) lower than the minimum: 5"}`
  (official error code `INVALID_ORDER_MIN_SIZE`).
- **`poly` does NOT read, validate, or expose this field** — `markets search`/`get` return only
  `condition_id`, `question`, `slug`, `yes_price`, token ids. So you cannot check it up front today.

**Sizing rule of thumb:** with `--usd`, shares ≈ `usd / price` — keep that at or above the market's
minimum (**5 on active markets today**). `--usd 1 --price 0.5` = 2 shares → rejected. If an order is
rejected for size, **quote the exchange's message and the minimum it reported**; don't silently resize
and resubmit.

> ⚠️ **Unverified:** whether the 5-share minimum also applies to **market orders** (FOK/FAK). Also, the
> "$1 minimum notional" you'll find in blog posts has **no official source** — we checked Polymarket's
> docs and help center; don't repeat it as fact.

### Tick size (price granularity)

Official ladder: **0.1 · 0.01 · 0.001 · 0.0001 · 0.0025**. The `0.0025` step applies **only to World Cup
*to advance* / *moneyline* / *spreads* / *totals* markets**. Measured today: active markets are 0.001
(380) / 0.01 (620); no 0.0025 in the active sample (those World Cup market types aren't open right now).

- **Tick changes when price gets extreme.** Crossing **>0.96 or <0.04** triggers a `tick_size_change`
  (tick tightens). Official warning: keep using the old tick and **your orders will be rejected**
  (`INVALID_ORDER_MIN_TICK_SIZE`). Verified on live data: every 0.01-tick market sits inside
  0.045–0.955, none outside [0.04, 0.96].
- **Never validate tick against a fixed enum.** Non-power-of-ten ticks exist in the wild (0.0025
  officially; 0.02 / 0.04 observed on old markets). Upstream SDKs broke on exactly this.
- **What `poly` does:** it reads the market's real tick from Gamma and rounds the price to it, printing
  `note_tick` ("price adjusted 0.155 -> 0.16 (tick 0.01)") when it moves your price, and `note_assumed`
  ("tick size unknown for this token; assumed 0.01") when it couldn't read one. **Read those notes** —
  if the price moved, tell the owner.
- ⚠️ **Known gap:** `poly`'s `ALLOWED_TICKS` is `{0.1, 0.01, 0.001, 0.0001}` — it does **not** include
  `0.0025`, and silently falls back to `0.01` for any tick outside that set. Harmless today (no active
  0.0025 markets), but it will misprice **World Cup to-advance/moneyline/spreads/totals** orders when
  those reopen. If an order is rejected for tick on such a market, that's the cause — say so; don't
  guess prices.
- Don't use a market's quoted `price` as an order price — it's a **midpoint** and may not sit on the
  tick grid.

## 3. Error → real cause → what to do

| Error | Real cause | Fix |
|---|---|---|
| `No private key configured` | signer key not configured | [onboarding.md](onboarding.md) — name the missing credential |
| `maker address not allowed, use the deposit wallet flow` | no Relayer API key → client is on the EOA flow | configure `POLYMARKET_RELAYER_API_KEY`, retry ([onboarding.md](onboarding.md)) |
| `InsufficientAllowanceError` | wallet not approved for trading | `poly approve` once (needs Relayer key), then retry |
| `No deposit wallet address … no profile for this signer` | the signer has **never logged in** to Polymarket, so no account exists yet | have the owner log in at polymarket.com once; **don't** work around it and **don't** pin a guessed address |
| Rejected for size | order below the market's `minimum_order_size` | report the exchange's message + the minimum; ask before resizing |
| Balance reads `0` | most likely **genuinely unfunded** — the address is authoritative now, so this is no longer a "wrong wallet" symptom | check the Deposit screen for a **pending sub-minimum transfer** before saying "deposit more" ([wallet-safety.md](wallet-safety.md)) |
| Redeem fails | market not resolved yet, or no relayer key (then it needs EOA gas) | give the real reason; don't retry variations |

## 4. Spending safety (agent obligations — not enforced by code)

This skill does **not** enforce spending limits; that was deliberate. So:
- Prefer a `--dry-run` and confirm the preview before any live order.
- Honor any per-order / per-day limit the owner states. If they set none and the order is large,
  surface the notional and confirm first.
- The wallet must be **funded and approved** before a live order can fill.
- For the scanner's automated path, limits live in `agent.json` — see [config.md](config.md).

## 5. Collecting winnings (redeem)

A resolved market does **not** pay out by itself — the winnings sit unclaimed until redeemed. This is
the last mile: without it the owner has to go back to polymarket.com to claim.

- **Find what's claimable:** `poly -o json data positions` → rows with **`redeemable: true`** have money
  waiting. Surface them proactively; the owner usually doesn't know.
- **Claim:** `poly -o json redeem --condition-id <id>` (or `--slug <slug>`). One market per call — loop
  over the redeemable rows.
- **Credentials:** signer key + **Relayer key** — redeem goes through the same gasless flow as live
  orders. Without a relayer key the SDK broadcasts from the signer EOA instead and needs MATIC for gas.
- Report only what the command actually returned ("XX 市场已赎回"). If it fails — e.g. the market isn't
  resolved yet — give the real reason and stop; don't retry variations.
