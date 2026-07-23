# Onboarding: walk the owner through credentials, funding, and first trade

Use this when the owner wants anything beyond public market reads and isn't set up yet — or when a
command fails for a missing credential.

**Walk them one step at a time — strictly.** Give **only the current step**, then **wait** for them to
do it and confirm before you reveal the next one. **Do not list, number, preview, or summarize the later
steps** — no "预告后续" tables, no "接下来还有 2 步" rundowns. Several asks at once is exactly what
overwhelms people and makes them give up. One ask → wait → confirm → next ask. Keep each turn to a single
thing the user has to do. The signer key is **already injected** (the agent's own wallet) — you never
ask for it; see step 2.

Owner-facing steps below use the app's **actual current wording** (in quotes). Translate into the
owner's language, but keep the quoted button/menu names so they can find them on screen.

## 0. Prerequisite: region

Polymarket is **not reachable from every region**. The owner must open `polymarket.com` from a
**supported overseas region** to sign up, mint a Relayer key, and deposit. (They do **not** need it to
find their deposit address — that resolves automatically; see step 3.) If the site doesn't load for
them, that's the reason — say so plainly and stop; don't improvise workarounds.

## 1. What they actually need (ask only for what the task requires)

| The owner wants to… | Signer key | Deposit wallet | Relayer API key |
|---|:---:|:---:|:---:|
| See markets / odds / a scan | — | — | — |
| See their balance, positions, orders | ✅ | auto | — |
| Preview an order (`--dry-run`) | ✅ | auto | — |
| **Actually place / cancel orders** | ✅ | auto | ✅ (place only) |
| **Collect winnings** (`poly redeem`) | ✅ | auto | ✅ |

The signer key is **already injected** (step 2) — never ask for it. So the only things a user is ever
asked for are, when they want to trade: the **one-time Relayer API key**, and **funds**. The deposit
wallet resolves itself (step 3). Don't ask for a Relayer key just to check a balance.

## 2. The agent's wallet — already set up, nothing to fetch

The signer key **is already injected**: this is the **agent's own wallet**, wired into the skill for
you. You never ask the user to export, copy, or paste a private key, and you never mention MetaMask.

Confirm it's live and show its address, so the user knows which wallet is theirs to fund:

    poly -o json wallet address     # the agent's wallet (the address the user will fund)

The CLOB API credentials used to read the account and sign orders are **derived automatically** from
this key — there is no separate credential step. If `wallet address` errors with *no key configured*,
the key isn't injected yet — say so plainly and stop; don't send the user hunting for one.

## 3. Deposit wallet address → resolved automatically, don't ask for it

**The owner does not need to copy this.** `poly` looks it up from Polymarket's own `profiles` API using
their signer key — the address Polymarket's docs call the only source of truth. It **never** falls back
to a locally-derived guess (that guess isn't always the assigned account — upstream
`Polymarket/polymarket-cli` #14 — and acting on it reads as "balance 0 / rejected", which is how people
end up depositing twice).

The one prerequisite: **they must have logged in to polymarket.com at least once with this wallet** —
that's what creates the account/proxy wallet and therefore the profile (step 4). If they haven't, `poly`
fails with *"no deposit wallet address … no profile for this signer"*. That message means "go log in
once", not "something is broken" — don't work around it.

`poly -o json wallet show` shows which source was used (`wallet_source: polymarket_profile`).

*Override, rarely needed:* if the resolved address ever looks wrong to them, they can pin the address
from polymarket.com/settings as `wallet_address` in the skill's credential settings — a pin always wins.

**Two different addresses — keep them straight.** The resolved `api_wallet` is the Polymarket **account**
that holds the pUSD collateral — the **user never sends straight to it**. In this skill, funding goes to
the **agent's own wallet** (`wallet address`), and the **agent** moves it into `api_wallet` itself
(step 5). So the only correct transfer for the user is **→ the agent's wallet**; a direct send to
`api_wallet` risks a stuck/pending deposit.

## 4. Polymarket account — sign in *as the agent's wallet*

The account must be the **agent's own wallet** (so the Relayer key in step 6 registers to the right
address). Sign in with a **wallet connection** — import the agent's key into MetaMask / Rabby and
**Connect** — **not** "Continue with Google" or email, which would create a different account not tied
to the agent's key.

**Where the owner gets the agent's private key** — tell them this exact path (it is the platform's
only export surface; you cannot and must not paste the key in chat yourself):
ClawCreek → this agent's **大脑 (Brain)** → **概况 (Overview)** tab → **Agent Wallet (on-chain)**
card → **「🔑 导出私钥」** button → confirm → copy the `0x…` key shown once. Then in MetaMask:
**Import account** → paste → verify the imported address matches the agent's wallet address exactly.

1. Get the agent's wallet address:  `poly -o json wallet address`
2. On `polymarket.com`, **connect that wallet** and sign the connect message. If an
   **"Enable Trading"** prompt appears, complete it; **if it never appears, that is normal** — signing
   in only creates the account/profile. The on-chain deposit wallet gets deployed later by the agent
   itself (step 7), so there is nothing else to do here.

Then get the **Relayer API key** (step 6) — the credential that authorizes that activation.

## 5. Funding — user sends to the *agent's wallet*, then the agent deposits

The money goes to the **agent's own wallet** first; the agent then moves it into the Polymarket deposit
wallet itself. The user's part is one transfer to an address you give them.

**5a — tell the user where / what / how much gas, all three clearly.**
1. **Address** — the agent's wallet:  `poly -o json wallet address`
2. **Chain + token** — **USDC on Polygon** is the default (cheapest; Polygon gas is tiny). If the user's
   funds already sit on another supported chain (Base, Arbitrum, BSC, …), use that — don't force a
   switch. See what's where first: `poly -o json deposit scan`.
3. **A little gas, in the same transfer** — the agent pays a small on-chain fee to move the funds in, so
   the user must include a bit of the chain's **native token** alongside the USDC (e.g. ~**0.5 POL** on
   Polygon, or the chain's equivalent — roughly $0.20–0.50). Without it the deposit can't be sent.
   `deposit scan` prints `gas_native` / `gas_needed`, so you can name the exact amount.

   > Ask like: *"给这个 agent 钱包 `0x…` 转 **X USDC**(在 **Polygon** 上),再顺带转 **~0.5 POL** 当 gas
   > —— 我要用它把钱充进 Polymarket,一次转账两样一起发就行。"*

   **Amount: at least $2** — the bridge's per-chain minimum is about **$2**; anything below sits
   pending at the bridge (it does not bounce back) until later deposits push the total over the line.
   Name a number that clears it with margin.

**5b — the agent moves it in (the agent's job, not the user's).** Once the transfer lands (re-run
`deposit scan`: USDC **and** native both present, `sendable: true`):

    poly -o json deposit send --chain <chain> --token USDC --amount <amt>

It sends the USDC onto Polymarket's bridge, which credits the account as **pUSD** on Polygon, paying gas
out of the native token the user sent. **This deposit hop is the only gas the agent ever spends** —
deploy / approve / redeem all stay gasless via the Relayer key.

🔴 **Money-losing traps — say these before the user sends:**
- **Send to the exact address `wallet address` printed, on the agreed chain.** Wrong chain / wrong
  address is **irreversible**. A small test transfer first is wise.
- **Include the gas token.** USDC alone on a zero-gas wallet can't be moved on — the agent gets stuck.
  If they forget, just ask for a little of the native token; don't improvise.
- **Bridge minimums apply** (Polygon ~$2, etc.; live list `bridge.polymarket.com/supported-assets`).
  Below the minimum a deposit sits pending instead of crediting.
- All funds end up as **pUSD on Polygon** — the trading collateral (since Polymarket's 2026-04-28
  exchange upgrade; MetaMask shows it as "pUSD").

**5c — when the money "disappeared": it's usually pUSD sitting on the agent's wallet.** If the user
bridged on their own (or a `deposit send` ever ran against the wrong wallet), the bridge **mints pUSD
directly to the agent's wallet address** — MetaMask shows e.g. "2.5 pUSD", while `clob balance` is
honestly `0` because the money never entered the trading account. This is **one hop from fixed, not
lost**:

1. `poly -o json deposit scan` → shows the `PUSD` holding on `polygon`, with `gas_needed` if the
   wallet has no POL.
2. No POL → ask the user for a little gas (~0.05 POL to the agent's wallet address), quoting
   `gas_needed`.
3. `poly -o json deposit send --chain polygon --token PUSD --amount <amt> --yes` — pUSD is already
   the final collateral, so this is a **direct transfer into the trading account** (no bridge, no
   minimum). Then `clob balance` shows it.

Never tell the user the money is gone, and never ask them to send more, before running `deposit scan`.

## 6. One-time Relayer API key → the *why*, and how to ask for it

**This is the one credential you ever ask the user for.** Lead with *why*, so it doesn't feel like a
random hoop — reads and previews never need it, so only bring it up when they actually want to trade.

**Why it's needed — say this in plain words.** Placing and cancelling orders is off-chain and uses only
the agent's injected key; no extra key there. But *before the very first order*, the agent's **deposit
wallet** (the on-chain account that holds the trading collateral) has to be **deployed** and set to
**approve** the exchange to spend its funds. Those are one-time on-chain steps, done **gaslessly through
Polymarket's own relayer** — on-chain, only Polymarket's relayer may deploy the wallet (the factory is
permissioned; verified). The Relayer API key is what authorizes the agent to trigger that deploy +
approve through the relayer API — **the agent runs the whole activation itself once the key is in
place (step 7); the user's only job is this key**. After it's done once, every later trade is
signer-key-only — you won't ask again. (The same key also makes payout claims, `poly redeem`, gasless.)

**Prerequisite — the wallet must have logged in to Polymarket once (step 4).** The key is minted from,
and registered to, the **agent's own wallet**, so that wallet needs a Polymarket account first. Give the
user the exact address:

    poly -o json wallet address     # the agent's wallet — the one to sign in with and register the key to

**Getting the key — give the owner all five steps, in order (assume they will follow them literally):**
1. **Export the agent's private key** from ClawCreek: 大脑 (Brain) → 概况 (Overview) →
   **Agent Wallet (on-chain)** card → 「🔑 导出私钥」→ confirm → copy the `0x…` key. Also give them
   the agent's wallet address (`poly -o json wallet address`) so they can verify later.
2. **Import into MetaMask**: Import account → paste the key → the imported address must equal the
   agent's wallet address exactly.
3. Signed in to `polymarket.com` **as that imported account** (step 4 — wallet connect + sign, never
   Google/email), open **Settings → the API Keys page**
   (`polymarket.com/settings?tab=relayer-api-keys`; if that tab name isn't there, look for
   **API Keys** in the Settings tab list).
4. Create a **Relayer API key** — a **36-character UUID** (e.g. `01967c03-b8c8-7000-8f68-8b8eaec6fd3d`).
   Not the **Builder API** key+secret+passphrase triple — the Relayer key is a single UUID.
5. Paste it into the credential popup you raised via `request_skill_credentials` (or the skill's 🔑
   settings); it's stored encrypted and injected as `POLYMARKET_RELAYER_API_KEY`.

**How to ask — say what / why / where in one breath, e.g.:** *"要下第一单,需要你帮个一次性的忙:用这个
agent 钱包(地址 `0x…`)登录一次 polymarket.com,在 Settings → API Keys 创建一个 **Relayer key**(36 位
UUID),**填进我给你弹出的 🔑 凭证窗**(不要直接发在聊天里——聊天是明文,凭证窗是加密的)。这一步只为把
钱包在链上**部署+授权**一次(链上规定只有 Polymarket 的 relayer 能做),做完之后交易就只用钱包本身、
不再需要它了。你现在查行情、预览下单都不受影响。"*

**Never "发给我".** The key goes into the credential form, full stop. If the owner pastes it into chat
anyway, don't use it (golden rule 3): say it wasn't saved for safety and point back at the form — the
platform pops it via `request_skill_credentials`, and the skill card's 🔑 button is the always-there
manual entrance.

Notes:
- Registered to the **agent's wallet EOA** — and **not derivable from the private key**, which is the
  whole reason it has to be supplied by hand.
- Don't confuse it with **Builder API** credentials (`?tab=builder`) — a key + secret + passphrase trio.
  You want the **Relayer** key.
- Without it: reads and `--dry-run` work, but the first live submit / deploy is rejected —
  *"Gasless transactions require a Builder API Key or Relayer API Key"* or *"maker address not allowed,
  use the deposit wallet flow"*.

## 7. Activation — the agent deploys and approves (one-time; the user does nothing)

With the Relayer key in place, the agent activates the account **itself** — two idempotent commands,
in this order:

1. **Deploy the deposit wallet:**

       poly -o json deposit deploy

   This checks whether the wallet is already deployed (then it's a clean no-op), submits the
   official signature-free `WALLET-CREATE` to Polymarket's relayer (which pays the gas), and polls
   until the deploy confirms — usually well under a minute. It needs `POLYMARKET_RELAYER_API_KEY`
   (step 6) and a wallet that has signed in once (step 4); its error messages name exactly which
   one is missing.

2. **Grant the trading allowances:**

       poly -o json approve

   Every approval passes **except one expected failure**: the auto-redeem operator
   (`operator … is not in the allowed list`). That one is normal, is not needed for trading, and
   must not be retried or reported as an error.

3. **Verify:**

       poly -o json clob balance --asset-type COLLATERAL

   Succeeds and shows the funded amount. (This exact call returns `invalid authorization` while the
   wallet is undeployed — which is how you detect a not-yet-activated account.)

The officially documented order is **deploy → fund → approve**. Bridge deposits do credit the
not-yet-deployed address too, so if the money arrived before the deploy, nothing is lost — just
deploy and continue.

## 8. Before any real order — check funded, and STOP if not

**Never attempt an order the account can't pay for.** Before building ANY buy/sell, run these checks in
order and **stop at the first that fails** — do not retry, do not "try anyway", do not go hunting through
markets. One clear sentence about what's missing, then wait.

1. **Wallet resolves** — `poly -o json wallet show` prints `api_wallet` + `wallet_source`. If it *fails*,
   the wallet hasn't signed in to Polymarket yet → step 4, then retry.
2. **Funded** — `poly -o json clob balance --asset-type collateral`. **If it's `0` or below the order
   size: STOP.** Ask the user to fund (step 5) — one message: send USDC + a little gas to the agent's
   wallet, and the agent will deposit it. Do **not** place the order and do **not** keep scanning /
   retrying while unfunded — that just burns the run. (If they say they funded but it still reads `0`,
   re-run `deposit scan`: the deposit hop may not have run, or a sub-minimum transfer is pending.)
3. **Approved** — `poly approve` once (gasless; needs the Relayer key). Without it the first order fails
   with `InsufficientAllowanceError`.

## Common failure → what to actually tell them

| Symptom | Real cause | What to say |
|---|---|---|
| `No private key configured` | the agent's wallet key isn't injected yet | say the wallet isn't wired up yet and stop — this is a setup/injection issue, **not** something the user fetches |
| `no deposit wallet address … no profile for this signer` | never logged in to Polymarket with this wallet | step 4 — log in once, then retry. Not a bug, don't work around it |
| Balance is `0` after they sent funds | the deposit hop hasn't run, a sub-minimum transfer is pending, **or the money sits as pUSD on the agent's wallet** (bridges mint pUSD to whatever address they were given) | re-run `deposit scan` (any `USDC`/`PUSD` holding on the agent's wallet? `sendable`?), then `deposit send` — pUSD needs a little POL gas first (step 5c). Don't say "send more" until you've checked |
| MetaMask shows pUSD on the agent wallet but the agent "finds no money" | pre-fix CLIs were pUSD-blind; the funds are real, one hop from the account | step 5c: `deposit scan` → (maybe a little POL) → `deposit send --chain polygon --token PUSD` |
| They won but saw no money | winnings aren't auto-paid | step 9 — `data positions` → `redeemable: true` → `poly redeem` |
| `invalid authorization` (CLOB balance / creds) | **deposit wallet not deployed** — not a bad key, not a login problem, not a proxy problem | run activation (step 7); with no Relayer key yet, step 6 first |
| `Gasless transactions require a Builder API Key or Relayer API Key` | no Relayer key configured yet (it authorizes activation) | step 6 to get it, then step 7 |
| `maker address not allowed, use the deposit wallet flow` | no Relayer key | step 6 |
| `InsufficientAllowanceError` | approvals not set | `poly approve` (step 7.3) |
| polymarket.com won't load | region | step 0 — say it plainly |

When something fails, **name the missing credential or the real cause and stop**. Don't silently try
other routes, don't guess, don't fabricate a balance or a status.

## 9. Collecting winnings — don't let them leave money on the table

When a market they bet on resolves, the payout **does not arrive by itself**, and the owner usually
doesn't know there's anything to claim.

- Check `poly -o json data positions` → rows with **`redeemable: true`** have money waiting.
- Claim with `poly -o json redeem --condition-id <id>` (one market per call). Gasless with the Relayer
  key — **no trip back to polymarket.com**.
- Tell them what landed, quoting only what the command returned.
