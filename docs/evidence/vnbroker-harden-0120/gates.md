# Gates evidence - VNBROKER-HARDEN-0120

- Slice: `VNBROKER-HARDEN-0120` (hardening WS/REST DNSE)
- Worktree: `D:\Mujoco Projects\wt\vnbroker-harden-0120`
- Branch: `feat/vnbroker-harden-0120` (base `origin/main` @ `b496ea3`, HEAD cua lop tai `c425404`)
- Venv rieng cua worktree: `.venv` (L-P01 - khong dung venv cua checkout chinh)
- Coder: `opencode-go/subq-savant-1.4-free#max`
- Coordinator: `opencode-go/muse-ember-1.1-free` - Planner: `opencode/subq-savant-1.4-free#max`
- Ngay do: 2026-12-19
- Python: 3.13.14 (venv worktree) - websockets 17.4, pytest 9.2.0

Moi lenh duoi day chay trong worktree tren, voi `.venv\Scripts\python`.

## 1. Baseline @ dau slice (truoc khi sua) - L-E01

| Gate | Lenh | Ket qua |
|---|---|---|
| pytest full | `.venv\Scripts\python -m pytest tests/ -q --timeout=300` | `1 failed, 2355 passed, 31 skipped` - failure duy nhat `tests/integration/test_dnse_integration.py::TestEnvVisibility::test_the_env_is_actually_visible` (thieu `DNSE_API_SECRET` trong moi truong; test integration phu thuoc credential, co tu truoc slice) |
| version-sync | `.venv\Scripts\python scripts\check_version_sync.py` | exit 0 - `version-sync OK: 3.11.0` |
| lessons | `.venv\Scripts\python scripts\check_lessons.py` | exit 0 - `26/40 lesson ... sach` |
| encoding | `.venv\Scripts\python scripts\check_encoding.py` | exit 0 - `OK: 471 file, khong co mojibake` |

## 2. Fail-before (RED) - L-E06

Test moi/sua chay tren source CU (HEAD `c425404` = code `b496ea3`), luu tai
`docs/evidence/vnbroker-harden-0120/red-baseline.txt`:

```powershell
.venv\Scripts\python -m pytest tests/unit/connector/dnse/test_ws_public_handler.py tests/unit/connector/dnse/test_ws_lifecycle.py tests/unit/connector/dnse/test_ws_dispatch.py tests/unit/connector/dnse/test_ws_backward_compat.py tests/unit/connector/dnse/test_dnse_config_helper.py tests/unit/connector/dnse/test_http_client_session_rate_limit.py tests/unit/core/test_async_limiter_units.py tests/unit/core/test_sync_limiter_default.py tests/unit/explorer/dnse/test_company.py tests/unit/explorer/dnse/test_finance.py -q
```

Ket qua RED: **63 failed, 36 passed** (25.55s) - moi AC moi deu DO tren code cu:

| File | RED |
|---|---|
| `test_ws_public_handler.py` | 6 failed (`on_message` khong ton tai; set_message_handler khong ton tai) |
| `test_ws_lifecycle.py` | 6 failed (PONG deadline khong enforce; connection_expired chi log; connect 2 lan tao 2 reader/heartbeat) |
| `test_ws_dispatch.py` | 7 failed (`ws_dispatch` chua ton tai) |
| `test_dnse_config_helper.py` | 6 failed (`from_env` chua co; docstring thieu vi du wire format) |
| `test_http_client_session_rate_limit.py` | 10 failed (khong co `_get_session`/`last_rate_limit`/`close`) |
| `test_async_limiter_units.py` | 1 failed (don vi RPM truyen thang) |
| `test_company.py` | 19 failed (tra empty DataFrame thay vi raise) |
| `test_finance.py` | 10 failed (tra empty DataFrame thay vi raise) |
| `test_ws_backward_compat.py`, `test_sync_limiter_default.py` | 0 failed - day la test khoa hanh vi CU/quyet dinh san co, dung la xanh tu dau |

## 3. GREEN - sau khi sua

- Focused suite (DNSE connector + core limiter + DNSE explorer):
  `404 passed` - lenh:
  `.venv\Scripts\python -m pytest tests/unit/connector/dnse tests/unit/core/test_async_limiter_units.py tests/unit/core/test_sync_limiter_default.py tests/unit/explorer/dnse -q`
- Full suite (trong `check_all-final.txt`): `1 failed, 2416 passed, 31 skipped` - failure duy nhat la test integration credential o §1 (co tu truoc, khong do slice nay). Baseline 2355 + 61 test moi = 2416 passed.
- Contract: `153 passed`.

## 4. check_all.ps1 (gate matrix cua repo) - `check_all-final.txt`

Lenh: `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/check_all.ps1`
(`pwsh` khong co tren may nay - chay bang Windows PowerShell 5.1; script khong phu thuoc pwsh).

| Gate | Status | Exit | Ghi chu |
|---|---|---|---|
| ruff-src | PASS | 0 | `All checks passed!` (gom file moi) |
| ruff-tests-all | KNOWN-RED | 1 | 13 loi F401/F841 co san o HEAD (khong tang) |
| version-sync | PASS | 0 | `version-sync OK: 3.12.0 (... dist metadata)` |
| lessons | PASS | 0 | 26/40 lesson, sach |
| tcbs-coverage | PASS | 0 | spec sha256 KHOOP |
| tcbs-bodies | PASS | 0 | baseline 0 |
| provider-consistency | PASS | 0 | khong vi pham |
| mypy-baseline | FAIL | 1 | 2 loi MOI do moi truong (xem §5) - khong do slice |
| encoding | PASS | 0 | 482 file, khong mojibake |
| pytest-contract | PASS | 0 | 153 passed |
| pytest-full | FAIL | 1 | 1 failed (integration credential, co tu truoc) + 2416 passed |

## 5. mypy-baseline - 2 loi moi la drift moi truong, khong do slice

`check_mypy_baseline.py` tren code MOI:

```
FAIL: 2 NEW mypy --strict errors (baseline 1107, now 1105, fixed 4):
  + vnbroker/connector/dnse/trade.py :: Returning Any from function declared to return "str | None" [no-any-return]
  + vnbroker/core/utils/user_agent.py :: Argument 1 to "dict" has incompatible type "str | dict[Any, Any]"; expected "SupportsKeysAndGetItem[Any, Any]" [arg-type]
```

Hai file nay KHONG bi slice nay cham. Chung minh bang cach chay gate tren source CU
(da `git stash` thay doi cua slice) - `mypy-baseline-old-source.txt`:

```
FAIL: 2 NEW mypy --strict errors (baseline 1107, now 1107, fixed 2):
  + vnbroker/connector/dnse/trade.py :: ...
  + vnbroker/core/utils/user_agent.py :: ...
```

=> cung 2 loi do tren code `origin/main` voi venv moi (mypy 2.5.0 + stub moi hon baseline da commit).
Tong loi tren code moi la 1105 < baseline 1107 (4 loi cu duoc fixed, gom cac annotation `dict` moi
duoc type day du). Baseline file KHONG bi sua trong slice.

## 6. Release (AC-RELEASE)

| Gate | Lenh | Ket qua |
|---|---|---|
| version-sync | `.venv\Scripts\python scripts\check_version_sync.py` | exit 0 - `version-sync OK: 3.12.0 (pyproject, README, CLAUDE.md, config.py, tests/, dist metadata)` |
| build | `.venv\Scripts\python -m build` | exit 0 - `vnbroker-3.12.0.tar.gz` + `vnbroker-3.12.0-py3-none-any.whl` |
| dist-contents (lan 1) | `.venv\Scripts\python scripts\check_dist_contents.py dist/` | exit 1 - `UnicodeEncodeError` khi in tieng Viet tren console cp1252 (khong phai loi noi dung) |
| dist-contents (lan 2) | `$env:PYTHONIOENCODING='utf-8'; ... check_dist_contents.py dist/` | exit 0 - `dist-contents OK: 1 wheel, 1 sdist - khong co top-level la, khong co file bi cam` |

Khong tag, khong GitHub Release, khong publish PyPI/TestPyPI (B4 #6 - cho Owner chuyen repo public).

## 7. Ma tran AC -> test

| AC | Test dong | Trang thai |
|---|---|---|
| AC-W1 | `tests/unit/connector/dnse/test_ws_public_handler.py` (8 test) | GREEN |
| AC-W2 | `test_ws_lifecycle.py::test_slow_pong_*`, `::test_failing_pong_*`, `::test_a_pong_within_*` | GREEN |
| AC-W3 | `test_ws_lifecycle.py::test_connection_expired_*` | GREEN |
| AC-W4 | `test_ws_lifecycle.py::test_second_connect_*`, `::test_reconnect_from_the_reader_loop_*`, `::test_disconnect_*` | GREEN |
| AC-W5 | `tests/unit/connector/dnse/test_ws_dispatch.py` (7 test) | GREEN |
| AC-W6 | `tests/unit/connector/dnse/test_dnse_config_helper.py` (8 test) | GREEN |
| AC-R1 | `tests/unit/connector/dnse/test_http_client_session_rate_limit.py` (10 test) | GREEN |
| AC-R2 | `tests/unit/core/test_async_limiter_units.py` (2 test) | GREEN |
| AC-R3 | `tests/unit/core/test_sync_limiter_default.py` (3 test) | GREEN |
| AC-R4 | `tests/unit/explorer/dnse/test_company.py`, `test_finance.py` | GREEN |
| AC-COMPAT | full suite + `test_ws_backward_compat.py` | GREEN (tru integration credential o §1) |
| AC-RELEASE | `check_version_sync.py`, build, `check_dist_contents.py` | GREEN (§6) |

## 8. Rang buoc B4 (6) - dong bang gi

| # | Rang buoc | Dong bang |
|---|---|---|
| 1 | Dispatcher giu await-neu-coroutine | `ws_dispatch.py::MessageDispatcher._consume` (`iscoroutine` check) + `test_ws_dispatch.py::test_sync_handler_is_called_without_being_awaited` |
| 2 | Fake WS gia lap `ConnectionClosed` | `tests/unit/connector/dnse/ws_fakes.py::FakeWS.recv` raise sau `close()`; `test_ws_lifecycle.py` di qua nhanh reconnect that cua `_reader_loop` |
| 3 | Version bump dung tap `check_version_sync` | `pyproject.toml:7`, `README.md:5`, `CLAUDE.md` (Current version), `vnbroker/config.py` (VERSION_REQUIREMENTS + VERSION_NOTICES), `CHANGELOG.md` muc 3.12.0; gate version-sync exit 0; dist metadata 3.12.0 |
| 4 | R4 breaking ghi ro + migration | `CHANGELOG.md` muc v3.12.0 ("BREAKING - migration"), docstring `DNSECompany`/`DNSEFinance`, canh bao Breaking trong `README.md` |
| 5 | `.env.example` RPM drift 300 | `.env.example:54` = `300` kem comment "requests per minute" |
| 6 | Cang phat hanh: khong publish | Chi build + `check_dist_contents` + `check_version_sync`; khong tag/release/publish |

## 9. CHUA CHAY / lech

- `pwsh` khong co tren may - `check_all.ps1` chay bang `powershell` (Windows PowerShell 5.1).
- `flake8`: repo khong dung trong `check_all.ps1` (lint la ruff + mypy-baseline); khong chay.
- `mypy-baseline` do 2 loi drift moi truong o file khong bi cham (§5) - khong sua baseline trong slice nay (quyet dinh cua coordinator/Owner).
- `tests/integration/test_dnse_integration.py::TestEnvVisibility::test_the_env_is_actually_visible`: do tu truoc slice khi thieu credential DNSE trong moi truong (integration, khong phai unit). Khong set credential gia de tat.
- `websocket.py` sau khi tach: **790 dong** - duoi tran cung 800 cua repo nhung **vuot muc tieu 700** cua plan §5 (muc tieu de con headroom audit fix). W1-W5 them ~120 dong; de cat them 90 dong se phai tach module thu 3 ngoai §0 plan. Ghi de coordinator/B8 quyet.
- `CLAUDE.md:300` van ghi `vnbroker_RATE_LIMIT_RPM` default 500 - drift cung loai voi `.env.example`, ngoai pham vi plan §4 R2 (chi sua `.env.example`); ghi nhan cho slice sau.
