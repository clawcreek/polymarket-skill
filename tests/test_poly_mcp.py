import os
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).parent.parent / "assets" / "poly-mcp.sh"

# Every env var resolve_endpoint() looks at. Tests clear all of them and opt
# back in to just what they're exercising — otherwise a developer machine with
# a real token exported would flip the credential gate and the assertions would
# describe that machine rather than the script.
_CRED_VARS = (
    "POLY_MCP_CONFIG",
    "POLYMARKET_MCP_URL",
    "POLYMARKET_MCP_TOKEN",
)


def _run(*args, config=None, **cred_env):
    """Run the script with a hermetic credential environment."""
    env = {k: v for k, v in os.environ.items() if k not in _CRED_VARS}
    # Point at a config file that has no polymarket entry, so the ~/.claude.json
    # fallback can never make the outcome depend on the host.
    env["POLY_MCP_CONFIG"] = str(config) if config else os.devnull
    env.update(cred_env)
    return subprocess.run(
        ["bash", str(SCRIPT), *args], env=env, capture_output=True, text=True
    )


def _out(r):
    return (r.stdout + r.stderr).lower()


def test_bare_invocation_fails_cleanly():
    # No args, no credentials: the credential gate is the very first check, so
    # it reports the missing token rather than the usage banner.
    r = _run()
    assert r.returncode == 1
    assert "no polymarket mcp token" in _out(r)


def test_errors_without_token(tmp_path):
    empty = tmp_path / "empty.json"
    empty.write_text("{}")
    r = _run("screen_markets", "{}", config=empty)
    assert r.returncode == 1
    assert "no polymarket mcp token" in _out(r)


# --- credential resolution -------------------------------------------------
#
# The property under test is only "did the credential gate let us through". Once
# it does, the script goes straight to the transport, so pointing it at a host
# that cannot resolve gives a clean, offline-safe signal: a connection error
# means resolution succeeded, a credential error means it did not.


def _resolved(r):
    """True when the credential gate passed (whatever happened afterwards)."""
    return "no polymarket mcp token" not in _out(r)


def test_runtime_injected_token_is_accepted():
    # POLYMARKET_MCP_TOKEN is what the ClawCreek runtime injects. Before this was
    # honoured the script died with "no token found" while the token sat in the
    # environment, because it only read the POLY_MCP_* spelling.
    r = _run(POLYMARKET_MCP_URL="https://unresolvable.invalid/mcp", POLYMARKET_MCP_TOKEN="tok-abc")
    assert _resolved(r)


def test_runtime_injected_token_pairs_with_default_url():
    # The runtime injects a token but not necessarily a URL, so a bare token has
    # to be enough on its own — resolve_endpoint() fills in the default endpoint.
    r = _run(POLYMARKET_MCP_TOKEN="tok-abc")
    assert _resolved(r)


def test_runtime_url_override_is_accepted():
    r = _run(POLYMARKET_MCP_URL="https://unresolvable.invalid/mcp", POLYMARKET_MCP_TOKEN="tok-abc")
    assert _resolved(r)




def test_url_without_any_token_still_fails():
    # A URL alone is not credentials; the gate must still trip.
    r = _run(POLYMARKET_MCP_URL="https://unresolvable.invalid/mcp")
    assert r.returncode == 1
    assert "no polymarket mcp token" in _out(r)


def test_only_the_declared_token_var_is_honoured():
    """POLYMARKET_MCP_TOKEN is the single credential variable.

    An older, shorter spelling (POLY_MCP_AUTH) used to be accepted too. Keeping two
    names meant the upload schema and the script could drift apart silently, so the
    script now recognises exactly the name the schema declares — anything else must
    not quietly work, or the drift comes back.
    """
    r = _run(POLY_MCP_AUTH="Bearer tok-abc", POLY_MCP_URL="https://unresolvable.invalid/mcp")
    assert r.returncode == 1
    assert "no polymarket mcp token" in _out(r)
