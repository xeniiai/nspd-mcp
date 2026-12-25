# nspd-mcp

MCP server for Russian National Spatial Data System (НСПД).

## Setup

```bash
pip install -e ".[dev]"
```

## Commands

```bash
ruff check src/              # lint (select=E,F,I,W, line-length=100, py310)
pytest tests/unit -v         # unit tests only
pytest -v                    # all tests
$env:NSPD_INTEGRATION_TESTS=1; pytest -v  # include live NSPD API tests
```

## Configuration

All via `PYNSPD_*` env vars — defined in `src/nspd_mcp/settings.py` (pydantic-settings).

| Transport | CLI flag | Default port |
|-----------|----------|-------------|
| stdio | (default) | — |
| sse | `--transport sse` | 8000 |
| http | `--transport http` | 8000 |

CLI flags override env vars. Host defaults to `0.0.0.0`.

## Architecture

- **FastMCP** lifespan → `NspdContext` (client + cache + layer registry)
- Entrypoint: `nspd_mcp.__main__:main` → `nspd-mcp` CLI
- Layer names are **Russian strings** (`"Земельные участки из ЕГРН"`), ~60 total — use `nspd://layers` resource to list them
- **Cache**: hishel (24h TTL at `PYNSPD_CACHE_PATH`; `stale_cache_ttl` is unused)

## Testing patterns

- Tools use `set_test_context(mock_ctx)` / `set_test_context(None)` to bypass lifespan
- Mock client via `AsyncMock`; results via `results.py` helpers: `ok()`, `empty()`, `fail()`
- FastMCP v3: handler in `.fn`, context in `server._lifespan_result`
- Integration tests are opt-in (`NSPD_INTEGRATION_TESTS=1`), skipped otherwise

## Ruff quirks

- `server.py` → `E402` suppressed (SSL patch import order)
- `errors.py` → `E501` suppressed (long user-facing error messages)

## Error handling

- `pynspd.NotFound` → empty result (not an error)
- All other `pynspd` exceptions → MCP error codes via `errors.py:format_error()`
- `BlockedIP`: configure `PYNSPD_PROXY` to rotate IP
