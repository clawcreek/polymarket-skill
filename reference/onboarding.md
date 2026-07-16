# Onboarding: walk the owner through credentials, funding, and first trade

Use this when the owner wants anything beyond public market reads and isn't set up yet — or when a
command fails for a missing credential. **Walk them one step at a time**: give the current step, wait
for them to do it, confirm, then the next. Never dump the whole page at them, and never ask them to
paste a private key into chat — it goes in the skill's credential settings.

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

Only **two** things to ask the owner for: the **signer key**, and — when they want to trade — the
**Relayer API key**. The deposit wallet resolves itself (step 3). Don't ask for a Relayer key just to
check a balance.

## 2. Signer private key → the skill's credential settings

The **path differs between phone and desktop** — ask which they're on first. Most owners are on phone.

**MetaMask mobile (iOS / Android)**
1. Open MetaMask; at the top, use the **account selector** to pick the account they'll trade with.
2. Tap the **three dots** next to that account.
3. Tap **"Private keys"** (plural).
4. Enter the MetaMask password.
5. Tap the icon next to the **network** to copy the key.
   ⚠️ A multi-chain account lists a key **per network** — they must pick the **EVM / Ethereum** one.
   A Solana key will not work at all.

**MetaMask browser extension**
1. Click the **account selector** at the top.
2. Click the **three vertical dots** next to the account → **"Account details"**.
3. Click **"Private key"** (singular) and enter the password.
4. **Press and hold** **"Hold to reveal Private Key"**.
5. Copy it, then click **"Done"**.

> The old "account menu → account details → export private key" path no longer matches either app —
> mobile has **no "Account details" screen**; the extension **requires** it. Use the right one.

Then: they paste it into **the skill's credential settings (🔑)**, not into chat. It is encrypted and
injected at runtime. MetaMask's own warning is worth repeating: *never share this key with anyone* —
and watch for clipboard snooping / screen sharing while it's on screen.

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

**Still true, and still the way money gets lost:** this address is their *account*, **not a deposit
target**. Never send funds to it (or to their MetaMask address) — deposits go only through the website's
Deposit screen (step 5).

## 4. Polymarket account (login options)

Any one of: **"Continue with Google"** · **email + a 6-digit code** (then **"Continue"**) · or
**connect a crypto wallet** (MetaMask / Rabby / Phantom). The proxy wallet is deployed automatically
on first login.

During wallet sign-up Polymarket asks them to sign a connect message and then **"Enable Trading"**
(a message signature, not a token-approval popup). Have them complete it.

## 5. Deposit USDC (funding)

1. Click **"Deposit"**.
2. Choose crypto: **"Use Crypto"** → **"Transfer Crypto"**. (Card / Coinbase options also exist.)
3. Pick asset + chain — **USDC on Polygon** is the default and the cheapest path.
4. **Copy the deposit address from their profile** and send to exactly that address.
5. Wait for confirmation, then **refresh the page**.

**Minimums (Polygon USDC: about $2; Ethereum: about $5; Bitcoin/Tron: about $7).** These change —
Polymarket's own docs are stale on this, and the live list is `bridge.polymarket.com/supported-assets`.
Treat the numbers here as approximate and tell the owner to trust the Deposit screen.

🔴 **Money-losing traps — say these out loud before they send:**
- **Send only to the address the Deposit screen shows.** Wrong chain or wrong address is
  **irreversible**. Suggest a small test transfer first.
- **Never send to their MetaMask/signer address.** It signs; it does not hold funds.
- **Below the minimum, funds don't bounce back** — they sit pending until later deposits push the
  total over the threshold.
- All deposits convert to **pUSD on Polygon** as trading collateral.

## 6. Relayer API key → only needed to place orders

Reads and dry-runs never need this. Get it when they're ready to actually trade.

1. Logged in on `polymarket.com`, open **Settings → the API Keys page**
   (`polymarket.com/settings?tab=relayer-api-keys`; some docs link `?tab=api-keys` — if one tab name
   isn't there, look for **API Keys** in the Settings tab list).
2. Create a **Relayer API key**.
3. It's a **36-character UUID** (e.g. `01967c03-b8c8-7000-8f68-8b8eaec6fd3d`). Paste it into the
   skill's credential settings.

Notes:
- The key is registered to the **signer EOA** — it is not derivable from the private key, which is why
  it has to be supplied.
- Don't confuse it with **Builder API** credentials (`?tab=builder`), which are a key + secret +
  passphrase trio. That's a different thing.
- Without it: reads and `--dry-run` still work, but a live submit is rejected by the CLOB with
  *"maker address not allowed, use the deposit wallet flow"*.

## 7. First live trade — gate on all three

Before the first real order in a session:
1. **Wallet resolves** — `wallet show` prints `api_wallet` + `wallet_source`. Nothing to verify by hand
   (poly won't use a guessed address). If it *fails* instead, they haven't logged in to Polymarket yet —
   step 4, then retry.
2. **Funded** — `clob balance --asset-type collateral` is non-zero. If `0`, check the Deposit screen for
   a **pending sub-minimum transfer** before saying "deposit more".
3. **Approved** — run `poly approve` once (gasless; needs the Relayer key). Without it the first
   order fails with `InsufficientAllowanceError`.

## Common failure → what to actually tell them

| Symptom | Real cause | What to say |
|---|---|---|
| `No private key configured` | signer key not in settings | "缺少签名私钥" + step 2 |
| `no deposit wallet address … no profile for this signer` | never logged in to Polymarket with this wallet | step 4 — log in once, then retry. Not a bug, don't work around it |
| Balance is `0` but they funded it | usually a **pending sub-minimum deposit** (those don't bounce back) | check the Deposit screen. The address itself is authoritative now, so this is no longer a "wrong wallet" symptom |
| They won but saw no money | winnings aren't auto-paid | step 8 — `data positions` → `redeemable: true` → `poly redeem` |
| `maker address not allowed, use the deposit wallet flow` | no Relayer key | step 6 |
| `InsufficientAllowanceError` | approvals not set | `poly approve` (step 7) |
| polymarket.com won't load | region | step 0 — say it plainly |

When something fails, **name the missing credential or the real cause and stop**. Don't silently try
other routes, don't guess, don't fabricate a balance or a status.

## 8. Collecting winnings — don't let them leave money on the table

When a market they bet on resolves, the payout **does not arrive by itself**, and the owner usually
doesn't know there's anything to claim.

- Check `poly -o json data positions` → rows with **`redeemable: true`** have money waiting.
- Claim with `poly -o json redeem --condition-id <id>` (one market per call). Gasless with the Relayer
  key — **no trip back to polymarket.com**.
- Tell them what landed, quoting only what the command returned.
