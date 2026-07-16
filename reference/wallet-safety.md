# Wallet safety: where the money actually lives

## The three addresses (say this to the owner; they will confuse them)

| Address | What it is | Holds money? |
|---|---|---|
| **Signer EOA** | derived from the private key; their MetaMask account | ❌ signs only |
| **Deposit / proxy wallet** | the account Polymarket assigns; funds + approvals live here | ✅ **this is "their money"** |
| `api_wallet` (what the CLI prints) | the deposit wallet, resolved authoritatively (below) | ✅ same as above |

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

**Never send funds to `api_wallet`** (or to the signer EOA). It is the *account*, not a deposit target.
Funding goes **only** through polymarket.com's Deposit screen, to the address that screen shows. Wrong
chain or wrong address is **irreversible**; suggest a small test transfer first.

## When resolution fails

`No deposit wallet address … Polymarket has no profile for this signer`

Means exactly one thing: **this signer has never logged in to Polymarket**, so no account exists yet.
Tell the owner to open polymarket.com, log in with this wallet once (that deploys their proxy wallet),
then retry. Don't try to work around it, and don't pin a guessed address.

If Polymarket *does* have a profile but the resolved address looks wrong to the owner, they can pin the
address from polymarket.com/settings as `wallet_address` — that always wins.

## Diagnosing a `0` balance

The address is trustworthy now, so `0` most often means genuinely unfunded. Still, work the order:

1. Check the Deposit screen for a **pending** transfer — a deposit **below the minimum doesn't bounce
   back**; it sits pending until later deposits push the total over the threshold.
2. Confirm they deposited to the address that screen showed (not to their MetaMask/signer address).
3. Only then: "not funded yet".
