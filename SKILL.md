---
name: polymarket
description: Query and trade on Polymarket prediction markets — search markets, check live odds/order books, view positions and balances, place and cancel orders, and run a multi-agent opportunity scan that hunts mispricings and arbitrage across strategies. Use when the user mentions Polymarket, prediction-market odds, betting on an event/election/crypto outcome, wants to check or trade a market's probability, or asks to scan/find Polymarket opportunities.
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

| Credential | Where `poly` reads it |
|---|---|
| Signer private key | `~/.config/polymarket/config.json`, or `POLYMARKET_PRIVATE_KEY` |
| Deposit wallet address | the `wallet_address` field of `config.json` (**no env**) |
| Relayer API key | `POLYMARKET_RELAYER_API_KEY` |

**Which operation needs which — ask only for what the task needs** (never demand a Relayer key just to
read a balance):

| Operation | Signer key | Deposit address | Relayer key |
|---|:---:|:---:|:---:|
| `markets search/get/list`, `report` | — | — | — |
| `data positions/value <address>` (someone else's) | — | — | — |
| `data positions/value` (own), `wallet show/address` | ✅ | ✅ | — |
| `clob balance` / `orders` / `order` / `trades` | ✅ | ✅ | — |
| `buy`/`sell` with **`--dry-run`** | ✅ | ✅ | — |
| **`buy`/`sell` submitted for real** | ✅ | ✅ | **✅** |
| `clob cancel` / `cancel-orders` / `cancel-market` / `cancel-all` | ✅ | ✅ | — |
| **`poly approve`** | ✅ | ✅ | **✅** |

- **The deposit wallet address is required, not optional** — the SDK's derived guess is not always the
  account Polymarket assigned, and getting it wrong reads as "balance 0 / rejected". See *Red lines*.
- **`--dry-run` needs the signer key but not the Relayer key** — it signs locally without submitting, so
  a clean dry-run is **not** proof the account can trade.
- **Region:** polymarket.com is reachable only from supported overseas regions — the owner needs that to
  sign up, copy their deposit address, mint a Relayer key, and deposit.

Verify with `poly -o json wallet show`. **Never ask for a credential in chat** — point the owner at the
skill's credential settings. To walk them through getting each one, funding, and the first trade, follow
[reference/onboarding.md](reference/onboarding.md) **one step at a time**.

## Golden rules

1. **Always pass `-o json`** — put it *before* the subcommand: `poly -o json <command> …`. Table mode is
   for humans; JSON is parseable and includes fields (token ids, condition ids) table mode omits.
2. **Judge success by the exit code, not the text** — `0` = success, `1` = failure (order rejected,
   validation error, declined). On failure, JSON output carries `{"error": "<message>"}`.
3. **Never print, echo, or log the private key**, and never ask the owner to paste one into chat.
4. **Never report numbers from memory.** Balances, positions, odds, order status — quote only what a
   `poly` command returned **in this run**. If a read fails, retry once; if it still fails, say the
   command failed and show the error verbatim. A confident wrong balance is worse than an honest error.
5. **When something fails, name the cause and stop — don't flail.** A command errors, a credential is
   missing, or this manual doesn't match what you see: tell the owner **what failed and why**, naming the
   *specific* thing — use the credential table to say **which** credential is missing ("缺少 Relayer API
   key,所以没法下单;查行情和预览不受影响") — and what they can do. Do **not** silently try another route,
   invent a workaround, switch tools, or retry variations hoping one sticks.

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
| First-time setup: credentials, funding, activation | — | **[onboarding.md](reference/onboarding.md)** |
| **Opportunity scanning** (multi-agent) | — | [orchestration.md](reference/orchestration.md) · [strategies/](reference/strategies/) |
| Dashboard artifact | — | [artifacts.md](reference/artifacts.md) |
| Multi-step recipes | — | [recipes.md](reference/recipes.md) |
| Precomputed-report fast path | `poly report` | [precomputed-report.md](reference/precomputed-report.md) |
| Live MCP data | `assets/poly-mcp.sh` | [mcp.md](reference/mcp.md) |
| Risk-gate limits | — | [config.md](reference/config.md) |
| Wallet-address safety | `wallet show` | **[wallet-safety.md](reference/wallet-safety.md)** |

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

**3. Verify the wallet before trusting the account.** `wallet show`'s `api_wallet` **must equal** the
deposit address on polymarket.com/settings. If it differs — or a balance reads `0` on an account the
owner believes is funded — **that's the wrong wallet, not "deposit more"**: stop, don't trade, don't tell
them to top up. Deposit only via the website's Deposit screen. Full原理 + 修法:
[wallet-safety.md](reference/wallet-safety.md).

**4. The dashboard is the deliverable.** Emit the `polymarket-dashboard` artifact **proactively** after
any scan, any multi-market view, any balance/positions view, and **refresh it after every operation** —
an order placed/cancelled, approvals set, a balance read. Always the **same fixed name** so it updates in
place, never a new card:

```
<<CLAWCREEK_ARTIFACT name=polymarket-dashboard type=html entry=dashboard.html>>
```

Never vary the name per run (no dates, no "v2") — that spawns duplicate cards. "简单说说 / 快点 / 就告诉我"
means keep the *text* short, **not** skip the dashboard; only skip it if they explicitly say no dashboard
/ text only. It's bilingual (中文/English, Chinese default). Build procedure + `DATA` schema:
[artifacts.md](reference/artifacts.md).

**5. Write for the owner, not for the machine.** Lead with a real finding — a market name, a number, a
headline. **Never narrate the mechanics in any language**: no "data injected cleanly" / "let me render it"
/ "the dashboard is built", no "数据已注入" / "仪表盘已生成" / "以下是摘要". Put the artifact marker on its
own line with no commentary about the marker. The owner sees an analyst's brief, not your build log.
