# B8 verdict - VNBROKER-HARDEN-0120 (iceman-oc)

## Identity
- Coordinator: `opencode-go/muse-ember-1.1-free`
- Planner: `opencode/subq-savant-1.4-free#max`
- Coder: `opencode-go/subq-savant-1.4-free#max`
- Auditor ghe nay (B8): `opencode/iceman-free` (highest-variant: none-available)
- Auditor con lai (B8): `opencode-go/beam-contributor#max` (khong doc verdict slot kia truoc khi chot)
- Doi tuong: worktree `D:\Mujoco Projects\wt\vnbroker-harden-0120`, HEAD `9607b98` (feat/vnbroker-harden-0120)
- Tai lieu da doc: `CLAUDE.md`, `docs/PLAN_VNBROKER_HARDEN_0120.md`, `docs/evidence/vnbroker-harden-0120/B4-consensus.md`, `docs/evidence/vnbroker-harden-0120/gates.md`, `docs/evidence/vnbroker-harden-0120/B3-iceman-oc.md` (dcf261c)
- Ngay: 2026-12-19

## Verdict
**PASS (0 blocker, 0 major).** Co 1 reservation nho (khong chan merge): `websocket.py` 790 dong > muc tieu 700 cua plan A5 nhung <= 800 hard limit (da ghi gates.md; hanh vi dung, da tach ws_dispatch/ws_channels).

## So lieu tu chay (worktree .venv rieng, offline/fake)

| Lenh | Ket qua |
|---|---|
| `.venv\Scripts\python.exe -m pytest tests/unit/connector/dnse tests/unit/core/test_async_limiter_units.py tests/unit/core/test_sync_limiter_default.py tests/unit/explorer/dnse -q` | **404 passed, 10 warnings in 4.38s** (khop coder) |
| `.venv\Scripts\python.exe -m pytest tests/contract -q` | **153 passed in 54.63s** (khop coder) |
| `.venv\Scripts\python.exe -m pytest tests/integration/test_dnse_integration.py::TestEnvVisibility::test_the_env_is_actually_visible -q` (HEAD 9607b98) | **1 failed** (`AssertionError: khong thay DNSE_API_SECRET trong moi truong`, env-visibility test) |
| Cung test tren baseline `b496ea3` trong temp worktree (`$env:TEMP\vnbroker-b496ea3-b8`, PYTHONPATH=baseline) | **1 failed** cung loi (pre-existing, khong do slice) |
| `.venv\Scripts\python.exe scripts/check_version_sync.py` | **exit 0** (`version-sync OK: 3.12.0 (pyproject, README, CLAUDE.md, config.py, tests/, dist metadata)`) |
| `python -m build --outdir $env:TEMP\vnbroker-b8-build` + `PYTHONIOENCODING=utf-8 python scripts/check_dist_contents.py $env:TEMP\vnbroker-b8-build` | **exit 0** (`Successfully built vnbroker-3.12.0...`; `dist-contents OK: 1 wheel, 1 sdist`) |

## W1-W6 (code + test tu chay)

| AC | Bang chung code | Test tu chay |
|---|---|---|
| W1 public callback | `websocket.py:133-165` them `on_message` kw-only + `self._message_handler = on_message`; `:168-183` `set_message_handler()`; `:709-717` `run(handler)` giu compat | `test_ws_public_handler.py` PASS (nam trong 404) |
| W2 PONG_DEADLINE enforce | `websocket.py:485-505` ping handler `wait_for(self._send(reply), timeout=self.PONG_DEADLINE_SECONDS)`; timeout/loi -> log + `await self._close_for_reconnect()` (khong goi _maybe_reconnect) | `test_ws_lifecycle.py::test_slow_pong_*` + `test_failing_pong_*` + `test_a_pong_within_*` PASS (7/7 file) |
| W3 connection_expired | `websocket.py:516-525` `connection_expired` log + `await self._close_for_reconnect()` | `test_ws_lifecycle.py::test_connection_expired_closes_the_socket_and_reconnects_exactly_once` PASS |
| W4 cancel task cu/reconnect 1 lan | `websocket.py:313-320` `connect()` cancel bg tasks + stop dispatcher cu (skip current_task) ; `:371-403` `_cancel_background_tasks()` shared + skip current ; `:405-419` `_close_for_reconnect()` chi dong socket ; `:739-793` reconnect dong ws cu -> `connect()` -> replay subs, reader loop la co che duy nhat (`:438-448`) | `test_ws_lifecycle.py::test_second_connect_cancels_the_first_background_tasks`, `test_reconnect_from_the_reader_loop_leaves_one_reader_and_one_heartbeat`, `test_disconnect_cancels_both_background_tasks` PASS |
| W5 dispatch queue khong chan reader | `ws_dispatch.py` bounded FIFO 1000, 1 consumer, `submit()` non-blocking/drop-count, `_consume()` giu `await neu coroutine` (B4 #1) ; `websocket.py:349-355` start dispatcher sau auth ; `:545-567` queue khi running else inline fallback | `test_ws_dispatch.py` PASS (nam trong 404) |
| W6 config/doc wire format | `core/config.py` co `from_env()`/docstring (theo plan) ; `ws_channels.py` tach helper ; `websocket.py` re-export/delegate | `test_dnse_config_helper.py` + `test_ws_backward_compat.py` PASS |

## Mutation (W4) - RED roi restore

- Dot bien: bo khoi `connect()` cancel bg tasks + stop dispatcher (`websocket.py` vung dau connect, "MUTATION: skip cancel/stop").
- Ket qua: `pytest tests/unit/connector/dnse/test_ws_lifecycle.py::test_second_connect_cancels_the_first_background_tasks tests/unit/connector/dnse/test_ws_lifecycle.py::test_reconnect_from_the_reader_loop_leaves_one_reader_and_one_heartbeat -q` => **1 failed, 1 passed** (`test_second_connect_cancels_the_first_background_tasks` FAIL: `first_reader.done()` False / task pending).
- Restore: `git restore -- vnbroker/connector/dnse/websocket.py` (status sach sau restore, chi con `?? B3-hy4.md` untracked san co).

## R1-R4

| ID | Bang chung | Kiem chung |
|---|---|---|
| R1 session pooling + last_rate_limit | `core/http_client.py:24-27,59-95` co `requests.Session` lazy pooled, mount adapter, `last_rate_limit`/`_get_session()`; expose X-RateLimit-* | `test_http_client_session_rate_limit.py` PASS (65 passed trong nhom R1-R4) |
| R2 don vi RPM/60 | `core/utils/async_client.py:423-427` `get_provider_limiter(..., Config.RATE_LIMIT_RPM / 60.0)` + comment token/giay | `test_async_limiter_units.py` PASS |
| R3 sync limiter giu TAT | mac dinh tat (plan/gates), co test khoa | `test_sync_limiter_default.py` PASS |
| R4 DNSECompany/Finance raise | `explorer/dnse/company.py` (132 dong) + `finance.py` raise `NotImplementedError` + migration docstring; facade Company fallback bat NotImplementedError/empty (data.py), Finance(DNSE) bypass KBS | `test_company.py`, `test_finance.py` PASS; facade tests PASS |

## Version / release

- `check_version_sync.py` PASS 3.12.0 (pyproject/README/CLAUDE/config/tests/dist metadata).
- `git grep "3.11.0"` = 28 match toan repo: con lai la lich su (CHANGELOG muc 3.11.0, README badge lich su dong 7, config 3.11.0 entries lich su, docs/claims/evidence/notebook) ? khong co token version hien hanh sai; dung huong B4 #3 ("khong sua cac match lich su 3.11.0 khac").
- CHANGELOG co muc `v3.12.0` + `**?? BREAKING - DNSE company/finance stubs (migration)**` (dong 45-56) ro rang. README dau co canh bao breaking. => B4 #4 OK.
- Build + dist contents (temp dir, utf-8) exit 0. Khong tag/release/publish (B4 #6).

## Danh gia

- Blocker: **0**. Major: **0**.
- Reservation nho: `websocket.py` 790 dong (> 700 muc tieu A5, <= 800 hard limit) ? khong chan merge; co the tach them neu muon headroom.
- Ghi nhan pre-existing (khong do slice): full-suite 1 fail la `TestEnvVisibility::test_the_env_is_actually_visible` thieu `DNSE_API_SECRET` (tai hien tren baseline b496ea3); mypy-baseline drift moi truong da duoc gates.md chung minh tren source cu.

## Teardown
- Da xoa temp baseline worktree `$env:TEMP\vnbroker-b496ea3-b8` (git worktree remove --force + verify `git worktree list`).
- Da xoa temp build dir `$env:TEMP\vnbroker-b8-build`.
- Khong tao venv moi (dung `.venv` san co cua worktree). Khong sua source.
