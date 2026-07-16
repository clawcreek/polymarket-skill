# Onboarding: walk the owner through credentials, funding, and first trade

Use this when the owner wants anything beyond public market reads and isn't set up yet — or when a
command fails for a missing credential. **Walk them one step at a time**: give the current step, wait
for them to do it, confirm, then the next. Never dump the whole page at them, and never ask them to
paste a private key into chat — it goes in the skill's credential settings.

Owner-facing steps below use the app's **actual current wording** (in quotes). Translate into the
owner's language, but keep the quoted button/menu names so they can find them on screen.

## 0. Prerequisite: region

Polymarket is **not reachable from every region**. The owner must open `polymarket.com` from a
**supported overseas region** to sign up, copy their deposit address, mint a Relayer key, and deposit.
If the site doesn't load for them, that's the reason — say so plainly and stop; don't improvise
workarounds.

## 1. What they actually need (ask only for what the task requires)

| The owner wants to… | Signer key | Deposit wallet address | Relayer API key |
|---|:---:|:---:|:---:|
| See markets / odds / a scan | — | — | — |
| See their balance, positions, orders | ✅ | ✅ | — |
| Preview an order (`--dry-run`) | ✅ | ✅ | — |
| **Actually place / cancel orders** | ✅ | ✅ | ✅ (place only) |

Don't ask for a Relayer key just to check a balance.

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

## 3. Deposit wallet address → the skill's credential settings (required, not optional)

**This is the address that actually holds their money, and it is NOT their MetaMask address.**
Polymarket keeps funds in a proxy/deposit wallet; the MetaMask account only signs.

1. Open `polymarket.com` and log in (see step 4 for login options).
2. Go to **Settings** / their profile, and **copy the deposit address shown there**.
3. Paste it into the skill's credential settings.

🔴 **Why this is required, not a nicety:** the SDK can *derive* a deposit address on its own, but the
derived one **is not always the account Polymarket actually assigned** (a known upstream bug —
`Polymarket/polymarket-cli` issue #14 — and Polymarket's own docs say the address shown in
settings/`profiles` is the only source of truth; don't rely on derivation). When it derives wrong, the
symptom is **balance reads as 0 and orders are rejected** — which looks exactly like "not funded",
so the owner tops up again, possibly to the wrong address. Pin the real address and this whole class
of failure disappears.

Verify after pinning: `poly -o json wallet show` → its `api_wallet` **must equal** the address on
polymarket.com/settings. If it doesn't, stop — do not trade or deposit.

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
1. **Right wallet** — `wallet show`'s `api_wallet` == the address on polymarket.com/settings.
2. **Funded** — `clob balance --asset-type collateral` is non-zero. A `0` here on an account they
   believe is funded means the **wrong wallet** (step 3), not "deposit more".
3. **Approved** — run `poly approve` once (gasless; needs the Relayer key). Without it the first
   order fails with `InsufficientAllowanceError`.

## Common failure → what to actually tell them

| Symptom | Real cause | What to say |
|---|---|---|
| `No private key configured` | signer key not in settings | "缺少签名私钥" + step 2 |
| Balance is `0` but they funded it | `wallet_address` not pinned / derived wrong | step 3 — **not** "deposit more" |
| `maker address not allowed, use the deposit wallet flow` | no Relayer key | step 6 |
| `InsufficientAllowanceError` | approvals not set | `poly approve` (step 7) |
| polymarket.com won't load | region | step 0 — say it plainly |

When something fails, **name the missing credential or the real cause and stop**. Don't silently try
other routes, don't guess, don't fabricate a balance or a status.
