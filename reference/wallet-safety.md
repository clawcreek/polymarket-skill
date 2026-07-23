# Wallet safety: where the money actually lives

## The three addresses (say this to the owner; they will confuse them)

| Address | What it is | Money? |
|---|---|---|
| **Agent wallet (signer EOA)** | the agent's own wallet (the injected key). Signs everything; in this skill it's **also the funding intake** — the user sends here and the agent forwards it on | ⚠️ **transiently** — only between the user's transfer and the deposit hop |
| **Deposit / proxy wallet** | the Polymarket account assigned on deploy; the pUSD collateral + approvals live here | ✅ **this is "their money"** |
| `api_wallet` (what the CLI prints) | that deposit wallet, resolved authoritatively (below). The user never sends straight to it — the agent deposits into it | ✅ same as above |

## How `poly` resolves the deposit wallet — and why it refuses to guess

One private key derives **several** on-chain addresses (the signer EOA plus multiple contract wallets).
The SDK can compute one locally, but **the computed address is not always the account Polymarket
actually assigned and funded** — a known upstream bug (`Polymarket/polymarket-cli` #14), and
Polymarket's own docs say the address in settings / from the `profiles` API is the **only** source of
truth. Getting it wrong reads as **balance 0 / orders rejected** — indistinguishable from "not funded",
which is how owners end up depositing twice.

So `poly` accepts only authoritative sources, in order:

1. **`wallet_address` pinned in `config.json`** — the owner's own value, copied from
   polymarket.com/settings. Overrides everything.
2. **Polymarket's `profiles` lookup** — asked automatically using the signer EOA. This is the
   authoritative source, so the owner does **not** need to copy anything by hand.
3. **Nothing else.** The SDK's derived guess is **never** used. If neither of the above yields an
   address, the command **fails** with a message saying so.

`wallet show` reports which one was used: `wallet_source: config.json | polymarket_profile`.

**You no longer need to hand-verify `api_wallet` against the website** — it cannot be a guess.

## What still loses money

**The user funds the *agent's wallet*, not `api_wallet`.** Give them the address from `poly wallet
address`, and have them send USDC **+ a little native gas** there; the agent then moves it into
`api_wallet` itself (`poly deposit send`). The trap is a **direct** send to `api_wallet` — it's the
*account*, not an intake, and can sit stuck/pending. Wrong chain or wrong address is **irreversible**;
suggest a small test transfer first, and make sure the gas token rides along or the agent can't forward
the funds.

## When resolution fails

`No deposit wallet address … Polymarket has no profile for this signer`

Means exactly one thing: **this signer has never logged in to Polymarket**, so no account exists yet.
Tell the owner to open polymarket.com, log in with this wallet once (that deploys their proxy wallet),
then retry. Don't try to work around it, and don't pin a guessed address.

If Polymarket *does* have a profile but the resolved address looks wrong to the owner, they can pin the
address from polymarket.com/settings as `wallet_address` — that always wins.

## The collateral is pUSD (since Polymarket's 2026-04-28 exchange upgrade)

The trading balance the CLOB reports **is the `api_wallet`'s on-chain balance of pUSD** (Polymarket
USD, `0xC011a7E1…2DFB` on Polygon, USDC-backed 1:1). Two practical consequences:

- **MetaMask shows "pUSD", not USDC** — the owner seeing "2.5 pUSD" on the agent's wallet is normal,
  not a weird token scam.
- **Bridges MINT pUSD to whatever address they're told to credit.** Given the agent-wallet address,
  the bridge mints pUSD **onto the agent's wallet** — real money that `clob balance` honestly reports
  as `0` because it never entered the account. `deposit scan` surfaces it as a `PUSD` holding, and
  `deposit send --chain polygon --token PUSD` moves it into the account as a **direct transfer**
  (pUSD is already the final collateral — no bridge, no minimum; it does need a little POL gas,
  `scan` prints `gas_needed`).

## Diagnosing a `0` balance

The address is trustworthy now, so `0` most often means the money hasn't entered the *account*. Work
the order:

1. **`poly -o json deposit scan` first** — is there a `PUSD` (or `USDC`) holding sitting on the
   agent's wallet? Then the deposit hop simply hasn't run: run it (see above; ask for POL gas if
   `sendable: false`).
2. Check the Deposit screen for a **pending** transfer — a deposit **below the minimum doesn't bounce
   back**; it sits pending until later deposits push the total over the threshold.
3. Confirm the user sent to the **agent's wallet** (`poly wallet address`), on the agreed chain, **with**
   the gas token — and that the agent's `deposit send` hop actually ran.
4. Only then: "not funded yet".
