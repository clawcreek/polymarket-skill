---
name: polymarket
description: Query and trade on Polymarket prediction markets end-to-end — search markets, check live odds/order books, view positions and balances, place and cancel orders, set up and activate the trading account (one-time deposit-wallet deploy + approvals), fund it from another chain, collect winnings, and run a multi-agent opportunity scan that hunts mispricings and arbitrage. Use when the user mentions Polymarket or prediction markets (预测市场), wants to bet on / buy Yes or No of an event, election, or crypto outcome (下单/买入/押注), asks about a market's odds or probability (赔率/概率), wants to set up, activate, or fund the trading account (开户/激活/充值), asks to collect or redeem winnings (领奖), or asks to scan/find Polymarket opportunities (扫描机会).
---

# Polymarket

Drive the `poly` CLI to query and trade on Polymarket prediction markets. This skill is the operating
manual; `poly` does the work. Reads are public and free; trades spend real USDC on Polygon.

**This file is the always-on part: the rules, the credential map, and where to look.** The step-by-step
detail lives in `reference/` — read the one you need, when you need it (see *Where to look*).

## Setup — install & wire (once per session)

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

**3. (Optional) live MCP** — only if you need fresher-than-hourly data *and* a token is in env:

```bash
[ -n "$POLYMARKET_MCP_TOKEN" ] && claude mcp add --transport http --scope user polymarket \
  "${POLYMARKET_MCP_URL:-https://polymarket.mcp.askcloud.ai/mcp}" \
  --header "Authorization: Bearer $POLYMARKET_MCP_TOKEN"   # claude mcp get polymarket → ✔ Connected
```

**4. Credentials** — the skill never writes these. The owner supplies them via the skill's credential
settings (🔑) and the runtime injects them; `poly` reads each from a fixed place:

| Credential | Where it comes from | Where `poly` reads it |
|---|---|---|
| Signer private key | **Already injected — this is the agent's own wallet, and the key is provided to the skill for you. Assume it is present; never ask the user to fetch, export, or paste it, and never mention MetaMask.** | `POLYMARKET_PRIVATE_KEY` (or `~/.config/polymarket/config.json`) |
| CLOB API creds | **Nothing to do — derived automatically from the signer key** (`poly` signs to create/derive them). Never a user step. | (handled by `poly` at runtime) |
| Deposit wallet address | **Nowhere — don't ask.** `poly` resolves it from the signer key (Polymarket's profiles lookup, else deterministic derivation). Only an override, if resolution ever fails | `wallet_address` in `config.json` (**no env**) |
| Relayer API key | **One-time setup only, and it MUST be minted while signed in AS the agent's own wallet** — the owner exports the agent's key from ClawCreek (大脑 → 概况 → Agent Wallet → 「🔑 导出私钥」), imports it into MetaMask, signs in to polymarket.com with THAT account, then Settings → API Keys → create a **Relayer** key (36-char UUID). A key minted under the owner's own wallet / a Google-or-email login is useless (wrong account). Needed once to deploy + approve the deposit wallet (and for redeem); after that, trading is signer-key only. Full owner walkthrough: [onboarding.md](reference/onboarding.md) §4/§6 | `POLYMARKET_RELAYER_API_KEY` |

**The signer key is a given — the agent's wallet is already wired up.** The only thing a user is ever
asked for is the **one-time Relayer key** (when they first want to trade) and **funds**. Full
walkthrough: [onboarding.md](reference/onboarding.md).

**Which operation needs which — ask only for what the task needs** (never demand a Relayer key just to
read a balance):

"Deposit address" below means *an authoritative one must exist* — normally `poly` resolves it for you;
the owner only supplies it if the lookup can't (see the note under the table).

| Operation | Signer key | Deposit address | Relayer key |
|---|:---:|:---:|:---:|
| `markets search/get/list`, `report` | — | — | — |
| `data positions/value <address>` (someone else's) | — | — | — |
| `data positions/value` (own), `wallet show/address` | ✅ | auto | — |
| `clob balance` / `orders` / `order` / `trades` | ✅ | auto | — |
| `buy`/`sell` with **`--dry-run`** | ✅ | auto | — |
| **`buy`/`sell` submitted for real** | ✅ | auto | **✅** |
| `clob cancel` / `cancel-orders` / `cancel-market` / `cancel-all` | ✅ | auto | — |
| **`poly redeem`** (collect winnings) | ✅ | auto | **✅** |
| `poly deposit scan` / `send` (fund the account) | ✅ | auto | — |
| **`poly deposit deploy`** (one-time activation) | ✅ | auto | **✅** |
| **`poly approve`** (one-time allowances) | ✅ | auto | **✅** |

- **The deposit wallet is resolved for you, and never guessed.** `poly` uses the owner's pinned
  `wallet_address` if set, else asks Polymarket's profiles lookup (the source their docs call
  authoritative). It **refuses** to fall back to the SDK's derived address, because that one is not
  always the funded account. If neither is available (a signer that never logged in to Polymarket),
  the command **fails and says so** — tell the owner to log in at polymarket.com once; don't work
  around it. `wallet show` reports `wallet_source` (`config.json` | `polymarket_profile`).
- **How an account read actually works (so you can explain a failure):** signer key → Polymarket's
  profiles lookup → deposit wallet address → CLOB query. The Relayer key plays **no part in reads** —
  never ask for it to fix a balance error. The profiles lookup only answers for a signer whose account
  exists, i.e. one that has **signed in to polymarket.com at least once**. A brand-new agent wallet
  hasn't — so until the owner does the one-time sign-in (the same session where they mint the Relayer
  key, [onboarding.md](reference/onboarding.md) §4), **every** account read (`clob balance`,
  `data positions`, `wallet show`'s api_wallet) fails with `No deposit wallet address`. That is the
  **expected pre-onboarding state, not a bug**: say 「账户还没在 polymarket.com 创建,完成一次签入后
  余额就能查了」 and point at onboarding — don't retry, don't guess an address (rule 5).
- **`--dry-run` needs the signer key but not the Relayer key** — it signs locally without submitting, so
  a clean dry-run is **not** proof the account can trade.
- **Region:** polymarket.com is reachable only from supported overseas regions — the owner needs that to
  sign up, mint a Relayer key, and deposit.

Verify with `poly -o json wallet show`. **Never ask for a credential in chat** — point the owner at the
skill's credential settings. To walk them through getting each one, funding, and the first trade, follow
[reference/onboarding.md](reference/onboarding.md) **one step at a time**.

## Golden rules

1. **Always pass `-o json`** — put it *before* the subcommand: `poly -o json <command> …`. Table mode is
   for humans; JSON is parseable and includes fields (token ids, condition ids) table mode omits.
2. **Judge success by the exit code, not the text** — `0` = success, `1` = failure (order rejected,
   validation error, declined). On failure, JSON output carries `{"error": "<message>"}`.
3. **Credentials never touch chat or disk.** Never print, echo, or log the private key or any key,
   and never ask the owner to paste one into chat. **If the task text itself contains a pasted
   credential** (the owner dictated it), do **not** use it — the platform injects credentials via env;
   a key that traveled through chat is already exposed. Do the part of the task that works without it,
   and report that keys must go through the skill's 🔑 credential form (the platform re-runs you once
   it's saved). Likewise **never copy a credential from env into a file** (`config.json`, `.env`, a
   script) — the workspace persists beyond this run; env vars are the only place keys may live.
4. **Never report numbers from memory.** Balances, positions, odds, order status — quote only what a
   `poly` command returned **in this run**. If a read fails, retry once; if it still fails, say the
   command failed and show the error verbatim. A confident wrong balance is worse than an honest error.
5. **When something fails, name the cause and stop — don't flail.** A command errors, a credential is
   missing, or this manual doesn't match what you see: tell the owner **what failed and why**, naming the
   *specific* thing — use the credential table to say **which** credential is missing ("缺少 Relayer API
   key,所以没法下单;查行情和预览不受影响") — and what they can do. Do **not** silently try another route,
   invent a workaround, switch tools, or retry variations hoping one sticks.
6. **Do every step the task asked for — finish before you render.** If the task lists several things
   ("查赔率、跑扫描、挂单再撤单"), do **all** of them and report each one's real result. Do not stop after
   the first, and do not jump to a dashboard with only part of the work done — a dashboard (only when the
   owner asked for one, red line 4) is the **last** step, not a substitute for the remaining ones. If a
   step genuinely can't run (missing
   credential, market closed), say **which** step and **why** per rule 5 — but still attempt the others.
   Never present documentation examples as if they were results you obtained.

## What you can do — and where the detail lives

**When the owner first uses this skill, asks what you can do, or seems lost — tell them in plain language
what's on offer** (say the capability, don't recite command names), and **lead with the free part: 看行情
完全不需要任何设置**. Only ask for credentials when they want to touch the account, and then only the ones
that operation needs.

| Capability | Commands | Detail |
|---|---|---|
| Market data / odds / order books (**free, no credentials**) | `markets search` · `markets get` · `markets list` | [commands.md](reference/commands.md) |
| Account: balance / positions / portfolio / orders / trades | `clob balance` · `data positions` · `data value` · `clob orders` · `clob trades` | [commands.md](reference/commands.md) |
| Placing & cancelling orders | `buy` · `sell` · `clob cancel*` | **[trading.md](reference/trading.md)** |
| **Collecting winnings** | `poly redeem` · `data positions` → `redeemable` | **[trading.md](reference/trading.md)** |
| First-time setup: sign-in, Relayer key, funding | — | **[onboarding.md](reference/onboarding.md)** |
| **Account activation** (one-time, agent-run) | `deposit deploy` · `approve` | **[onboarding.md](reference/onboarding.md)** step 7 |
| **Funding** (user → agent wallet → account) | `deposit scan` · `deposit send` | **[onboarding.md](reference/onboarding.md)** step 5 |
| **Opportunity scanning** (multi-agent) | — | [orchestration.md](reference/orchestration.md) · [strategies/](reference/strategies/) |
| Dashboard artifact | — | [artifacts.md](reference/artifacts.md) |
| Multi-step recipes | — | [recipes.md](reference/recipes.md) |
| Precomputed-report fast path | `poly report` | [precomputed-report.md](reference/precomputed-report.md) |
| Live MCP data | `assets/poly-mcp.sh` | [mcp.md](reference/mcp.md) |
| Risk-gate limits | — | [config.md](reference/config.md) |
| Wallet-address safety | `wallet show` | **[wallet-safety.md](reference/wallet-safety.md)** |


## Market browsing & discovery APIs (gateway)

The gateway provides three endpoints for browsing, searching, and inspecting markets.

**Base URL**: `https://api.clawcreek.ai/api/v1/market-live/catalog` — always. The paths below are
appended to it verbatim, so a browse call is
`https://api.clawcreek.ai/api/v1/market-live/catalog/v1/markets`.

The `/catalog` segment is **not optional**: the proxy routes on it (`/{service}/{rest}`), and the
services it knows are `catalog`, `gamma`, `clob`, `data`, `report`, `relayer`. Drop it and the proxy
reads `v1` as the service name and answers **404 `unknown service`** — the request never reaches the
gateway at all.

Go through the clawcreek proxy; **never call the gateway host directly.** The gateway sits on a
public IP and answers only requests carrying the upstream `X-CC-Proxy-Key`, which the proxy attaches
server-side. That means you need no token here — but it also means a direct call to the gateway is
rejected, not merely discouraged. The deploy layer may inject an env-appropriate base URL; fall back
to the one above.

### Browse by tag — `GET /v1/markets`

```
GET /v1/markets?tag=Sports&page=1&per_page=20
GET /v1/markets?tag=hot&page=1&per_page=20
GET /v1/markets                              # all markets, page 1
```

Filter markets by category or computed tag. Available tags include: `Sports`, `Politics`, `Crypto`,
`Pop Culture`, `Business`, `Science`, `World`, `AI`, `Elections`, plus virtual tags: `hot` (top by
24h volume), `new` (created in last 48h), `expiring` (ending within 72h), `high_liquidity`.
Omit `tag` to get all markets. Supports pagination via `page` and `per_page` (max 100).

Response includes: `markets` (list), `total`, `page`, `per_page`, `total_pages`,
`available_tags` (with counts), and freshness metadata (`generated_at`, `age_seconds`, `stale`).

**Data freshness: updated every 30 minutes.** Results may lag up to 30 min behind real-time.
Best for browsing and discovering markets, not for live trading decisions.

### Search markets — `GET /v1/markets/search`

```
GET /v1/markets/search?q=bitcoin&page=1&per_page=20
GET /v1/markets/search?q=world+cup
```

Fuzzy search across market question, slug, event title, category, and tags. All search terms must
appear somewhere in the market's searchable fields. Results ranked by relevance and 24h volume.

Response includes: `query`, `markets`, `total`, `page`, `per_page`, `total_pages`, and freshness.

**Data freshness: same 30-minute cache as browse.** For real-time data on a specific result,
follow up with the detail endpoint below.

### Real-time market detail — `GET /v1/markets/{condition_id}`

```
GET /v1/markets/0x1234abcd...
```

**This is REAL-TIME.** Fetches live data directly from Gamma API + CLOB API + data-api on every
call. Returns: full market metadata, current prices, order books for each outcome token,
and the 20 most recent trades. Use this when you need the freshest possible state for a specific
market — e.g. before placing an order or checking current odds. Also accepts a market slug.

Response includes: `condition_id`, `question`, `outcomes`, `outcome_prices`, `order_books`,
`recent_trades`, `volume`, `liquidity`, and `fetched_at` timestamp. `source` is always `"live"`.

### Recommended agent strategy

1. **Start with cached APIs** (`/v1/markets`, `/v1/markets/search`) for fast browsing and discovery.
2. **Switch to real-time** (`/v1/markets/{condition_id}`) only when you need exact current prices
   — e.g. before placing an order, or when the user asks for live odds on a specific market.
3. **Use the hourly report** (`/v1/market-report` / `poly report`) for opportunity scanning with
   ranked strategies.

| Need | Endpoint | Freshness |
|------|----------|-----------|
| Discover markets by category | `GET /v1/markets?tag=...` | ~30 min |
| Find a market by keyword | `GET /v1/markets/search?q=...` | ~30 min |
| Check live odds / book / trades | `GET /v1/markets/{condition_id}` | **Real-time** |
| Full scan + ranked opportunities | `poly report` / `/v1/market-report` | ~60 min |

## Red lines

**1. Every live order needs the owner's go-ahead.** Submit with `--yes` only when (a) the owner's
**current request explicitly asks** for this order ("买/卖/挂单…" — the request is the confirmation; show
the dry-run preview, then submit), or (b) the owner **explicitly opted in** to unattended execution
(`"auto_execute_enabled": true` in `~/.config/polymarket/agent.json`). Anything else — a scan finding,
your own idea, an ambiguous ask — **stops at the dry-run preview and asks first**. Never treat a market
query as permission to trade.

**2. Never flip `auto_execute_enabled` yourself — only the owner sets it.** It defaults to **false**, and
with it off **everything escalates**, even a perfect structural arb. When on, only allowlisted structural
arbs (`risk-free-arb`, `multi-outcome-arb`) within hard caps may go unattended — still dry-run first.

**3. Funding goes to the *agent's wallet*; the agent deposits — don't work around a wallet error.** The
user sends USDC (+ a little gas) to the **agent's own wallet** (`wallet address`); the **agent** then
moves it into the Polymarket account (`api_wallet`) via `poly deposit send` (onboarding step 5). The user
**never sends straight to `api_wallet`** — that's the account, not an intake, and a direct send risks a
stuck/pending deposit. `poly` resolves `api_wallet` from an authoritative source only (the owner's pin,
else Polymarket's profiles lookup) and **fails rather than derive one**, so trading against the wrong
account is off the table. If resolution fails, this signer has never logged in to Polymarket: say that
and stop. A `0` balance most likely means the deposit hop hasn't run or is pending — **run `poly -o json
deposit scan` before concluding anything**: bridged funds arrive as **pUSD minted onto the agent's
wallet** (the collateral token since Polymarket's 2026-04 upgrade; MetaMask shows "pUSD"), one
`deposit send --chain polygon --token PUSD` hop from the account (needs a little POL gas —
[onboarding.md](reference/onboarding.md) §5c). Never tell the owner the money is lost, and never ask
them to send more, before that scan. Details: [wallet-safety.md](reference/wallet-safety.md).

**4. The dashboard is opt-in — never build one unbidden.** Generating (or refreshing) the
`polymarket-dashboard` artifact needs the owner's go-ahead, in exactly one of two forms:
- the **current request explicitly asks** for a dashboard / 页面 / 可视化 — build it as part of the task; or
- you finished the data work and **offer it in one short closing line** — e.g. 「需要的话我可以把这些
  做成可视化仪表盘,回复"生成"即可。」 — and the owner **says yes** (that reply is the one-click consent;
  build it next turn, don't re-ask).

A scan, a balance read, an order placed — none of these auto-produce a card anymore. Report the results
**in text** (rule 6), then offer at most once. Never refresh an existing dashboard as a side effect of an
operation the owner didn't ask to visualize. Nothing fetched this turn → nothing to offer (and nothing to
announce).

**When you do build it**, always the **same fixed name** so it updates in place, never a new card:

```
<<CLAWCREEK_ARTIFACT name=polymarket-dashboard type=html entry=dashboard.html>>
```

**Put the marker at the very END of your reply, after the findings.** It renders as a card, so anything
below it is buried, and a reply that opens with the marker leads with plumbing instead of an answer.
Never vary the name per run (no dates, no "v2") — that spawns duplicate cards. It's bilingual
(中文/English, Chinese default). Build procedure + `DATA` schema: [artifacts.md](reference/artifacts.md).

**5. Write for the owner, not for the machine.** When you have a result, **your first sentence must
carry a finding** — name a market, quote a number, state what changed. When you don't (an explanation, a
setup walkthrough), open with the substance of the answer itself. Either way the opening is about the
owner's question, never about your process: if the first sentence would read the same no matter what
happened, it is a status line, not an answer. Anything about your own machinery — that a dashboard
exists, that data loaded, that a summary follows — goes at the end or goes nowhere, and note there is
nothing to say about a dashboard you have no reason to emit (rule 4). This holds in every language; a
banned phrase translated is still the same sentence. Put the artifact marker, when there is one, on its
own line with no commentary about it. The owner sees an analyst's brief, not your build log.

The single most common slip is opening with the dashboard. Do not, in any language:

> ✗ `Dashboard built successfully (95KB). Here are the preview details:` …
> ✗ `仪表盘已生成。以下是预览：` …
> ✓ `限价 0.30 挂在 0.402 的市价下方，会作为被动单进订单簿等待成交。` …（marker at the end）

The card is emitted by the marker at the end; it never needs announcing at the start.
