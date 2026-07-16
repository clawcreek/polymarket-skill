# Wallet safety: why the CLI's `api_wallet` can be the WRONG address

This is the single most expensive failure in this skill: acting on a derived address that isn't the
account Polymarket actually assigned. Symptom is **balance reads 0 / orders rejected**, which looks
exactly like "not funded" — so the owner deposits again, possibly into a black hole.

## The three addresses (say this to the owner; they will confuse them)

| Address | What it is | Holds money? |
|---|---|---|
| **Signer EOA** | derived from the private key; the MetaMask account | ❌ signs only |
| **Deposit / proxy wallet** | the account Polymarket assigns; funds + approvals live here | ✅ **this is "their money"** |
| What the CLI prints as `api_wallet` | the SDK's **guess** at the deposit wallet | ⚠️ may be wrong |

## Why the guess can be wrong

One private key deterministically derives **several** on-chain addresses — the signer EOA plus multiple
contract wallets (POLY_PROXY, GNOSIS_SAFE, and two variants of the type-3 deposit wallet). The SDK
computes one from the *current* factory, which is **not guaranteed** to be the wallet the account
actually deployed and funded.

This is not theoretical:
- Upstream bug: `Polymarket/polymarket-cli` **issue #14 — "derive_proxy_wallet returns wrong address"**
  (locally derived proxy address ≠ the server-assigned one, especially for Magic/social-login accounts).
- **Polymarket's own docs** say the address shown in settings / returned by `profiles` is the **only**
  source of truth, and to **not rely on derivation**.
- We have seen it live: `poly wallet show` reported one deposit wallet with 0 USDC while the funds and
  the account CLOB recognizes lived at a *different* derived address.

The CLI itself carries this warning in its output — a `note` field on `wallet show`, `wallet address`,
and `clob balance`. **Read that note; don't ignore it.**

## The four rules

1. **Deposit only via the polymarket.com "Deposit" screen.** Send USDC only to the address that screen
   shows — never to an address the CLI printed, and never to the signer EOA. Wrong chain or wrong
   address is **irreversible**. Suggest a small test transfer first.
2. **Verify before trusting the account:** `poly -o json wallet show` → `api_wallet` **must equal** the
   deposit address on polymarket.com/settings. If it doesn't, the SDK picked the wrong wallet — **do not
   trade, do not deposit**.
3. **Fix a mismatch by pinning:** set `"wallet_address": "0x…"` in `~/.config/polymarket/config.json` to
   the address polymarket.com/settings shows. The SDK then signs and trades as exactly that account.
   There is **no `--wallet` CLI flag** — this config field is the only override. (The owner supplies this
   through the skill's credential settings; it is read from `config.json` only, never from an env var.)
   Re-check `wallet show` afterwards: `api_wallet` should now match.
4. **Consistency gate before any live order:** the `wallet`/`maker` in the trade preview must be the
   funded account CLOB recognizes. If the SDK signs as address A while the balance lives on address B,
   orders are rejected for insufficient balance — **stop and fix, don't retry.**

## Diagnosing a `0` balance

Never say "deposit more" on the strength of a `0` alone. Work the order:

1. Does `api_wallet` equal the settings address? **No → that's the bug** (rule 3), not a funding issue.
2. Yes, and they funded it → check the deposit actually landed (Polymarket's Deposit screen shows
   pending/complete; sub-minimum transfers sit **pending** instead of bouncing back).
3. Only then consider "not funded yet".
