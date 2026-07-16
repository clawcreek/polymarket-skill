---
name: polymarket
description: Query and trade on Polymarket prediction markets — search markets, check live odds/order books, view positions and balances, place and cancel orders, and run a multi-agent opportunity scan that hunts mispricings and arbitrage across strategies. Use when the user mentions Polymarket, prediction-market odds, betting on an event/election/crypto outcome, wants to check or trade a market's probability, or asks to scan/find Polymarket opportunities.
---

# Polymarket

Drive the `poly` CLI to query and trade on Polymarket prediction markets. This skill is the operating
manual; `poly` does the work. Reads are public and free; trades spend real USDC on Polygon.

## Setup — install & wire (run once per session)

This skill drives the `poly` CLI; it ships no code of its own. Bootstrap it **non-interactively**:

**1. Install the `poly` CLI** (our clawcreek fork — public repo, no auth needed):

```bash
if ! command -v poly >/dev/null 2>&1; then
  command -v uv >/dev/null 2>&1 || curl -LsSf https://astral.sh/uv/install.sh | sh
  export PATH="$HOME/.local/bin:$PATH"
  uv tool install git+https://github.com/clawcreek/polymarket_cli.git
fi
poly -o json markets search "test" --limit 1   # works with no key (public) — verifies the install
```

**2. Fast market data — prefer the precomputed report.** A precomputed-report gateway runs the full scan
hourly and serves it in one call, so you skip the slow ~150-call MCP enrichment:

```bash
# Goes through the clawcreek same-origin proxy (/api/v1/market-live/*), which adds the
# upstream auth token server-side — no key needed here. The deploy layer may inject
# POLYMARKET_REPORT_URL (env-appropriate); we fall back to the public clawcreek endpoint.
export POLYMARKET_REPORT_URL="${POLYMARKET_REPORT_URL:-https://api.clawcreek.ai/api/v1/market-live/report}"
poly -o json report        # universe + ranked opportunities + freshness, one HTTP call
```

Prefer this for any scan/dashboard; details in [reference/precomputed-report.md](reference/precomputed-report.md).

**3. (Optional) live MCP** — only if you need fresher-than-hourly data *and* a token is provided in env:

```bash
[ -n "$POLYMARKET_MCP_TOKEN" ] && claude mcp add --transport http --scope user polymarket \
  "${POLYMARKET_MCP_URL:-https://polymarket.mcp.askcloud.ai/mcp}" \
  --header "Authorization: Bearer $POLYMARKET_MCP_TOKEN"   # claude mcp get polymarket → ✔ Connected
```

**4. Credentials** (only for account reads / placing orders — market reads need none). Your runtime
supplies them; make sure each is in the place `poly` reads it, then verify. **Don't assume they're already
configured, and never ask for them in chat.**
- **Signer key** → `poly setup --private-key <KEY>` (writes `~/.config/polymarket/config.json`) or the
  `POLYMARKET_PRIVATE_KEY` env. Resolution order: `--private-key` flag → env → config file.
- **Relayer API key** (only to submit live orders) → `POLYMARKET_RELAYER_API_KEY` env.
- **Deposit wallet address** (only if the SDK picks the wrong one — see *Deposit-address safety*) →
  the `wallet_address` field of `~/.config/polymarket/config.json`.

Confirm with `poly -o json wallet show`. If a read fails with a missing-key error, place the value where
`poly` reads it (above) — don't ask the user to paste it into chat.

## Golden rules

1. **Always pass `-o json`** — put it *before* the subcommand: `poly -o json <command> …`. Table mode is
   for humans; JSON is parseable and includes fields (token ids, condition ids) that table mode omits.
2. **Judge success by the exit code, not the text** — `0` = success, `1` = failure (order rejected,
   validation error, declined). On failure, JSON output carries `{"error": "<message>"}`.
3. **Never print, echo, or log the private key.** The CLI never prints it; don't ask the user to paste it
   into chat — point them at `poly setup` (hidden prompt) or the `POLYMARKET_PRIVATE_KEY` env var.
4. **Never report numbers from memory.** Balances, positions, odds, order status — quote only what a
   `poly` command returned **in this run**. If a read fails, retry it once; if it still fails, tell the
   user the command failed and show the error verbatim — do **not** fill in remembered, estimated, or
   plausible-looking values. A confident wrong balance is worse than an honest error.

## Command map

Full catalog with every flag and JSON shape: [reference/commands.md](reference/commands.md).

**Read freely** (safe to call any time; most need only a configured key, market reads need nothing):

| Command | Purpose |
|---|---|
| `markets search <q>` · `markets get <ref>` · `markets list` | Find markets / odds (public, no key) |
| `data positions [addr]` · `data value [addr]` | On-chain positions & portfolio value |
| `clob orders` · `clob order <id>` · `clob trades` | Your open orders / one order / trade history |
| `clob balance --asset-type collateral` | USDC cash (or `conditional --token <id>` for shares) |
| `wallet show` · `wallet address` | Your signer EOA & deposit wallet (never the key) |

**Spend / write** (move money or change state — see safety below):

| Command | Purpose |
|---|---|
| `buy` · `sell` | Friendly limit (default) or `--market` order |
| `clob create-order` · `clob market-order` · `clob post-orders` | Explicit limit / market / batch |
| `clob cancel <id>` · `clob cancel-orders <ids>` · `clob cancel-market` · `clob cancel-all` | Cancel orders |
| `wallet create` · `wallet import` · `wallet reset` · `setup` | Key management |

## Trading workflow

**Default: every live order needs the owner's go-ahead.** Submit with `--yes` only when (a) the owner's
**current request explicitly asks** to place this order ("买/卖/挂单…" — the request itself is the
confirmation; show the dry-run preview, then submit), or (b) the owner has **explicitly opted in** to
unattended execution by setting `"auto_execute_enabled": true` in `~/.config/polymarket/agent.json`
(see *Opportunity scanning* — even then only allowlisted structural arbs within hard caps qualify).
Anything else — a scan finding, your own idea, an ambiguous ask — **stops at the dry-run preview and
asks the owner first**. Never treat a market query as permission to trade. Flow for each trade:

0. **Readiness gate — run once before the FIRST live order of a session (mandatory, not optional).**
   A clean `--dry-run` only proves signing works; it is **not** proof the account can actually fill. Before
   the first real `buy`/`sell`, gate on all three:
   - **Right wallet.** `poly -o json wallet show` → the `api_wallet` it prints must equal the deposit
     wallet polymarket.com/settings shows. If they differ, pin the funded deposit address into the
     `wallet_address` field of `~/.config/polymarket/config.json` (see *Deposit-address safety*) and
     re-check `wallet show` — don't trade against the wrong account.
   - **Funded.** `poly -o json clob balance --asset-type collateral` → non-zero USDC. A `0` on an account
     the owner believes is funded means the wrong wallet (fix above), not "deposit more".
   - **Approved for trading.** If a Relayer API key is configured, run **`poly approve`** once up front
     (gasless — sets the deposit-wallet allowances the exchange needs); this is the CLI equivalent of the
     website's "Enable Trading", so the first order doesn't fail with `InsufficientAllowanceError`. No
     relayer key → the owner must complete "Enable Trading" on polymarket.com first (see *Wallet setup*).

   Passing the gate once per session is enough; don't re-run it before every order.

1. **Resolve the market.** `markets search` / `markets get` → get the **market** slug or the CLOB
   `token_id` for the outcome you want. (Note: an *event* slug like `fifwc-tur-usa-2026-06-25` is not a
   *market* slug — drill down to the specific market, e.g. `…-usa`.)
2. **Dry-run sanity check (recommended).** Run the same order with `--dry-run`; it builds, signs, and
   prints the order locally without submitting. Parse the preview (price, size, ~notional, wallet) and
   confirm it matches intent.
3. **Submit.** Re-run with `--yes` (no `--dry-run`). Parse `{"result": "ACCEPTED order_id=… status=…"}`
   or `{"result": "REJECTED code=… message=…"}`, and the exit code.
4. **Handle approvals / flow errors.** Two distinct failures, two fixes:
   - `maker address not allowed, use the deposit wallet flow` → the client is on the EOA flow; live
     trading needs the **deposit-wallet (gasless) flow**, which requires a Relayer API key
     (`POLYMARKET_RELAYER_API_KEY`, a UUID from polymarket.com → Settings → API Keys). Configure it, retry.
   - `InsufficientAllowanceError` → the wallet isn't approved for trading. With the relayer flow set, run
     **`poly approve`** once (gasless: sets the deposit-wallet approvals for the standard + neg-risk
     exchanges), then retry. Otherwise see *Wallet setup* below. Do not retry blindly.

5. **Refresh the dashboard.** Every Polymarket operation ends by re-emitting the `polymarket-dashboard`
   artifact (same fixed name — see *Dashboard artifact*): after an order is placed or cancelled, after
   approvals are set, after a balance / positions / portfolio read, after a market query the user asked
   about. The card must always show the account and markets **as of the operation you just did** —
   finishing a trade and leaving a stale dashboard on screen is a bug, not a shortcut.

Market-order side semantics: a market **BUY** spends `--usd`; a market **SELL** delivers `--size`.
Mixing them is rejected up front.

## Wallet setup & first-time activation — read this before a new wallet's first trade

**`poly wallet import` / `poly wallet create` only configures the *signing key*. It does NOT make a
brand-new wallet ready to trade.** A wallet that has never been used on Polymarket can sign orders and
pass `--dry-run`, but its live orders will fail until it is activated on Polymarket's side.

**When the user imports/creates a key, or mentions a new or never-used wallet, proactively tell them**
(before attempting any live `buy`/`sell`):

> If this wallet is brand-new (never used on Polymarket), do this on the **website** first:
> 1. Go to **polymarket.com** and connect/log in with this wallet (e.g. import the private key into a
>    browser wallet like MetaMask, then click **Connect** on the site — or use the email/Magic login that
>    owns it).
> 2. **Deposit USDC** into the account **from the website's own "Deposit" screen** — send only to the
>    address that screen shows. Funds live on the **deposit wallet**, not your signer address, and **not**
>    necessarily the address the CLI prints (see *Deposit-address safety* below).
> 3. Complete the on-screen **"Enable Trading" approvals**. This deploys your proxy/deposit wallet and
>    grants the USDC + conditional-token (CTF) allowances the exchange needs. Easiest on the website
>    (gasless). **CLI alternative:** with the relayer flow configured (`POLYMARKET_RELAYER_API_KEY`), run
>    **`poly approve`** to set these approvals gaslessly — no browser, no gas.

Until that's done, live orders fail with `InsufficientAllowanceError` or insufficient-balance — and a
clean `--dry-run` is **not** proof of readiness (it only checks signing).

**Read-only readiness checks** (run these before a new wallet's first live trade):

- `poly -o json wallet show` → **confirm the `api_wallet` it prints exactly equals the deposit-wallet
  address shown on polymarket.com/settings.** If they differ, do **not** trade or deposit — see the
  deposit-address warning below. (Signer EOA ≠ deposit wallet; the deposit wallet holds funds and approvals.)
- `poly -o json clob balance --asset-type collateral` → is USDC actually funded? A `0` balance on an
  account you believe is funded is a red flag that the CLI is pointed at the wrong wallet (see below).

### ⚠️ Deposit-address safety — the CLI's `api_wallet` can be the WRONG address

**Never treat any address the CLI prints as a deposit target, and never assume `api_wallet` is your real
account.** One private key deterministically derives **several distinct on-chain addresses** (the signer
EOA plus up to four contract wallets: POLY_PROXY, GNOSIS_SAFE, and *two* variants of the type-3 deposit
wallet). By default the CLI/SDK computes the deposit wallet from the *current* factory, which is **not
guaranteed to be the wallet your account actually deployed and funded.** We have observed a live account
where `poly wallet show` reported one deposit wallet (0 USDC) while the funds and the account
polymarket.com/CLOB actually recognize lived at a *different* derived address. Sending USDC to the
CLI-shown address in that case would strand the funds.

Therefore:

1. **Deposit only via the polymarket.com "Deposit" screen** — send USDC to the address that screen shows,
   never to an address the CLI/SDK printed. (This matches the "deposit via the website" note the CLI itself
   prints.)
2. **Verify before trusting the CLI account:** `poly wallet show`'s `api_wallet` **must** match the
   deposit-wallet address on polymarket.com/settings. If it doesn't, the SDK picked the wrong wallet.
3. **Fix a mismatch by pinning the wallet:** set `"wallet_address": "0x…"` in
   `~/.config/polymarket/config.json` to the address polymarket.com/settings shows (the funded deposit
   wallet). The SDK then signs/trades as exactly that account; there is **no** `--wallet` CLI flag — this
   `config.json` field is the only override. Don't assume it's already set — verify `api_wallet` matches
   after pinning.
4. **Consistency gate before any live order:** the wallet in the trade preview (`wallet`/`maker`) must be
   the funded account CLOB recognizes. If the SDK signs as address A but your balance lives on address B,
   orders are rejected for insufficient balance — stop and fix (step 3), don't retry.

The CLI also carries this warning **in its output** — a `note` field on `wallet show`, `wallet address`,
and `clob balance` — so you see it at call time. Read that `note`; don't ignore it.

## Trading safety (guidance, not enforced)

This skill does **not** enforce spending limits — that was a deliberate design choice. Treat the
following as obligations on the agent's behavior:

- Prefer a `--dry-run` pass before any live order and confirm the preview.
- Honor any per-order or per-day spending limit the user states; if they haven't set one and an order is
  large, surface the notional and confirm before submitting.
- A wallet must be funded **and** approved (see above) before live orders can fill.

## Recipes

Copy-pasteable multi-step workflows (find→price→preview→submit, check positions, cancel a market's
orders, activate a new wallet): [reference/recipes.md](reference/recipes.md).

## Opportunity scanning (multi-agent)

When the user asks to **scan / find opportunities** (mispricings, arbitrage, movers worth
trading), run the orchestration playbook in [reference/orchestration.md](reference/orchestration.md).
In one on-demand pass it: scouts a shared candidate universe via the MCP, fans out six
parallel strategy sub-agents (momentum, mean-reversion, multi-outcome-arb, spread-capture,
risk-free-arb, smart-money — see [reference/strategies/](reference/strategies/)), synthesizes
and ranks their Opportunity objects, then runs each through the deterministic risk gate
(`assets/risk_gate.py`).

**Execution is owner-gated by default.** The risk gate decides per opportunity: **escalate**
(the default for EVERYTHING — present the opportunity with its dry-run preview and wait for the
owner's confirmation), **auto-execute**, or **skip**. Auto-execute is **off unless the owner has
set `"auto_execute_enabled": true` in `~/.config/polymarket/agent.json`** (`risk_gate.py` defaults
it to false — with the switch off, even a perfect structural arb escalates). When, and only when,
the owner has opted in: allowlisted structural arbs (`risk-free-arb`, `multi-outcome-arb`) that
clear the confidence floor and hard caps may submit unattended — still running `--dry-run` and a
preview match before `--yes`. All limits live in `agent.json` (every key explained in
[reference/config.md](reference/config.md)); conservative defaults apply if absent, and the owner
may override limits inline for a run. **Never flip `auto_execute_enabled` yourself — only the owner
sets it.**

**The dashboard is the deliverable — always emit it.** A scan is **not complete** until you render
the visual dashboard artifact (orchestration **Step 7** → [reference/artifacts.md](reference/artifacts.md)).
Build it **every run, by default**, without waiting to be asked; the ranked text table from Step 6 is only
a short summary that accompanies it, never a substitute. A request to be **brief / "简单说说" / quick /
just tell me** means keep the *accompanying text* short — it does **NOT** mean skip the dashboard. Only
skip the artifact when the user *explicitly* says **no dashboard** / **text only** / **don't make a chart**.

**Write the summary for the user, not for the machine.** Lead with the findings — the ranked
opportunities and what they mean — and keep it tight. **Never narrate the mechanics, in ANY language.**
Do not open with, or include, phrases like: "data injected cleanly", "both markers replaced", "let me
render it", "the dashboard is built", "now I'll emit the artifact", "here's the summary", nor their
Chinese equivalents "数据已注入" / "仪表盘已生成" / "已生成仪表盘" / "让我渲染" / "以下是摘要". The FIRST
words the user reads must be a real finding — a market name, a number, or a headline (e.g. "世界杯主导了
今天的成交量……" or "3 个机会浮现……"). Put the `<<CLAWCREEK_ARTIFACT …>>` marker on its own line with no
commentary about the marker itself. The user sees a polished analyst's brief, not your build log.

**MCP access.** Reach the polymarket MCP through [assets/poly-mcp.sh](assets/poly-mcp.sh)
(see [reference/mcp.md](reference/mcp.md)); native `mcp__polymarket__*` calls may be blocked
by a health-check hook false positive.

**Fast path: use the precomputed report first.** A precomputed-report gateway runs this scan
once an hour and serves it in one call — `poly -o json report` (or the `GET /v1/market-report`
endpoint). Prefer it for any scan/dashboard: it replaces the slow ~150-call MCP enrichment with a
single fetch. Still run **your** risk gate against **your** limits on its `opportunities`, overlay
the user's live account for Layer C, and tell the user the report's `generated_at` (offer a live
refresh if `stale`). If `poly report` errors, fall back to the full orchestration above. Full
usage: [reference/precomputed-report.md](reference/precomputed-report.md).

## Dashboard artifact (visualize)

**Default to the dashboard — build it proactively, don't wait for a second ask.** Render the multi-tab
HTML dashboard as an **Artifact** (instead of printing JSON/text tables) whenever you produce any of:
a **scan result** (always — see *Opportunity scanning* above), **more than a couple of markets**, or a
**positions/balance/portfolio** view — and of course whenever the user says show / visualize / "make a
dashboard" / "display my positions or markets". When in doubt, build it. The artifact is sandboxed — it
**cannot** run `poly` or call the MCP — so you inject a data snapshot at generation time. Full procedure,
`DATA` schema, and source map: [reference/artifacts.md](reference/artifacts.md).

**Always emit the dashboard under the SAME fixed name so it refreshes in place, never as a new card.**
Use `name=polymarket-dashboard` in the marker EVERY time:

```
<<CLAWCREEK_ARTIFACT name=polymarket-dashboard type=html entry=dashboard.html>>
```

The platform keys the artifact card by this `name` (scoped to this skill), so a re-emitted
`polymarket-dashboard` updates the existing card rather than piling up duplicates.

**Refresh it after every operation, not just scans.** An order placed/cancelled, approvals set, a
balance or positions read, a market lookup — each run that touched Polymarket ends with a fresh
`polymarket-dashboard` emit reflecting that operation (updated Account tab from `clob balance` /
`data positions` / `clob orders`, updated Markets if you fetched any). The user's mental model is
"the card = my account, live"; never leave it showing pre-trade state. Do **not** vary the
name per run (no dates, no market names, no "dashboard-v2") — that is exactly what spawns duplicate cards.
Other deliverables get their own stable canonical name and keep it across runs (e.g.
`polymarket-positions` for a standalone positions/portfolio view), one fixed name per kind of deliverable.

**The dashboard is bilingual (中文/English), defaulting to Chinese** with an instant header `中/EN` toggle.
The UI translates itself; for a scan, have the strategy sub-agents write `thesis` and `risks` bilingually
(`{"en":…,"zh":…}`) so the per-market analysis toggles too. Set `run.json.lang` to change the default.

1. **Fetch** what they asked to see: Markets → **the 50 most-traded markets in the last 24h** (pass them
   as the `universe` pool — `build_data.py` ranks by `volume_24h` and takes the top 50), enriched via MCP
   `get_order_book_depth` / `get_price_history` / `get_market_stats` for depth / OHLC candles / flow;
   Recommendations → your own analysis (a separate tab — not merged into Markets); Account → `clob balance`,
   `data value`, `data positions`, `clob orders`, `clob trades`, `wallet show` (skip and set
   `account: null` if no key is configured).
2. **Build** one `DATA` object (schema in artifacts.md). Keep numbers as the Decimal strings the sources
   return; stamp `meta.generated_at` = now. Unfetched lists → `[]`, skipped objects → `null`.
   **Always build the Markets universe through [assets/build_data.py](assets/build_data.py)** — it owns
   the display rules (top `MARKETS_LIMIT=50` by 24h volume, dead markets with YES ≤ `MIN_YES_PRICE` dropped).
   Do **not** hand-roll these filters inline; hand-rolled DATA drifts from the canonical rules run to run.
   ⚠️ The sandbox may have **no system `python3`** (`command not found`). uv is already installed by Setup
   step 1, so run it as **`uv run python3 assets/build_data.py …`** (uv fetches a managed Python on first
   use). Node (`node`) is available for the *injection* step below, but the filtering stays in build_data.py.
3. **Inject** — read [assets/dashboard-template.html](assets/dashboard-template.html), replace only the
   `POLYMARKET_DATA_START…END` block with your `const DATA = {…}`, emit the file as the artifact.
4. **Caveat**: the dashboard is a snapshot frozen at `generated_at`; tell the user to regenerate for
   fresh data. Always render through this template — don't hand-roll one-off dashboard HTML.
