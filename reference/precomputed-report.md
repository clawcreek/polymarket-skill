# Fast path: the precomputed market report (clawcreek)

A clawcreek-private gateway runs the full opportunity scan **once an hour** and serves the
result at a single endpoint. Fetching it replaces the slow part of a scan — the ~150-call MCP
enrichment (candles/depth/stats over the top markets) — with **one HTTP call**. Prefer this for
any scan or dashboard request; fall back to the live orchestration only when it is unreachable or
the user needs fresher-than-hourly data.

## Get it

```bash
poly -o json report          # uses $POLYMARKET_REPORT_URL (set in the sandbox env)
poly -o json report --url http://<gateway>/v1/market-report   # explicit
```

`poly report` exits non-zero if the endpoint is unreachable — that is your signal to fall back to
[orchestration.md](orchestration.md).

## Shape

```json
{
  "generated_at": "2026-07-01T09:00:00+00:00",   // when the hourly scan ran
  "age_seconds": 512,
  "stale": false,                                 // true once older than ~90 min
  "report": {                                     // == build_data.py run.json (account is null)
    "universe": [ ... ],
    "opportunities": [ { ...,"gate": {...} } ],
    "enrichment": { ... },
    "account": null,
    "meta": { ... }
  }
}
```

The report is **read-only, wallet-agnostic** market data — Layers A (market data) + B (ranked
opportunities). It carries **no account** (`account: null`), because the hourly job runs keyless.

## Use it

1. **Tell the user the as-of time.** Lead with "本报告整理于 `generated_at`(约 N 分钟前)". If
   `stale` is true, say so and offer a live refresh.
2. **Scan / recommendations.** Use `report.opportunities` as the analysis base. Still run **your**
   risk gate against **your** limits — `echo '<opp>' | python3 assets/risk_gate.py decide …` — because
   the report was gated with conservative keyless defaults, not the user's `agent.json`. Never
   auto-execute off the report without re-gating and a `--dry-run` preview.
3. **Overlay the account (Layer C).** For anything account-specific (balance, positions, "can I
   afford this"), fetch the user's own data live with `poly` (`clob balance`, `data positions`,
   `data value`) and merge it — the report cannot contain it.
4. **Dashboard.** Feed `report` into `build_data.py` as the `run.json`, after setting `account` from
   the user's live reads (or leaving it `null` when no key). See [artifacts.md](artifacts.md).
5. **A single market that matters / drifted.** If the user cares about one specific market or
   `stale` is true, live-refresh **just that market** (`poly markets get`, or one MCP
   `get_order_book_depth`) instead of re-running the whole scan.

## When to fall back to a live scan

- `poly report` errors (endpoint down) → run [orchestration.md](orchestration.md) in full.
- The user explicitly wants real-time / sub-hourly freshness for the whole board.
- The report's `universe` is missing the specific market the user asked about.
