# B8 verdict (auditor 2) - VNBROKER-HARDEN-0120

## Identity

- Coordinator: `opencode-go/muse-ember-1.1-free`
- Planner: `opencode/subq-savant-1.4-free#max`
- Coder du kien: `opencode-go/subq-savant-1.4-free#max`
- Auditor (ghe 2, file nay): `opencode-go/beam-contributor#max`
- Auditor con lai: `opencode/iceman-free` (highest-variant: none-available)
- Doi tuong: `docs/PLAN_VNBROKER_HARDEN_0120.md` @ `ad40fe9` + code HEAD `9607b98`
- Worktree: `D:\Mujoco Projects\wt\vnbroker-harden-0120`
- Ngay: 2026-12-19
- Verdict: **AGREE + reservation** (Rsv-1 websocket.py 789 dong; Rsv-2 mypy drift moi truong). 0 blocker + 0 major. Cang publish PyPI la cong rieng cho Owner (khong tinh).

## 1. So lieu tu chay (moi lenh chay trong worktree, .venv rieng)

| Gate | Lenh | Ket qua |
|---|---|---|
| Focused (DNSE connector + core limiter + DNSE explorer) | `.venv\Scripts\python -m pytest tests/unit/connector/dnse tests/unit/core/test_async_limiter_units.py tests/unit/core/test_sync_limiter_default.py tests/unit/explorer/dnse -q` | **404 passed**, 10 warnings, 3.66s |
| Contract | `.venv\Scripts\python -m pytest tests/contract -q` | **153 passed**, 54.21s |
| Full suite | `.venv\Scripts\python -m pytest tests/ -q --timeout=300` | **1 failed, 2416 passed, 31 skipped** (235.90s). Failure duy nhat: `tests/integration/test_dnse_integration.py::TestEnvVisibility::test_the_env_is_actually_visible` (thieu `DNSE_API_SECRET` trong moi truong) |
| version-sync | `.venv\Scripts\python scripts\check_version_sync.py` | exit 0 - `version-sync OK: 3.12.0` |
| build (thu muc tam) | `.venv\Scripts\python -m build --outdir <temp>` | exit 0 - `vnbroker-3.12.0.tar.gz` + `vnbroker-3.12.0-py3-none-any.whl` |
| dist-contents | `$env:PYTHONIOENCODING='utf-8'; .venv\Scripts\python scripts\check_dist_contents.py <temp>` | exit 0 - `dist-contents OK: 1 wheel, 1 sdist` |
| mypy-baseline | `.venv\Scripts\python scripts\check_mypy_baseline.py` | FAIL (drift): 2 NEW errors (xem §5) |
| websocket.py so dong | `(Get-Content ...).Count` | 789 (ws_channels 187, ws_dispatch 113) |

## 2. Baseline 1-fail (credential env) - doi chieu

- Test that: `tests/integration/test_dnse_integration.py::TestEnvVisibility::test_the_env_is_actually_visible` ton tai tren `origin/main` (`git cat-file -e origin/main:tests/integration/test_dnse_integration.py` exit 0).
- Noi dung that: assert `os.getenv('DNSE_API_SECRET')` khong None. Môi trường hien tai khong set `DNSE_API_SECRET` (repo noi tai khoan that, khong set credential gia).
- Chay lai dung test do tren code hien tai: 1 failed voi cung AssertionError (`khong thay DNSE_API_SECRET trong moi truong`).
- Slice diff (`git diff --name-only origin/main..HEAD`, 38 file) khong cham test integration nay va khong cham credential path.
- => Failure la pre-existing tu baseline (gates.md §1 da ghi `1 failed, 2355 passed` voi cung test). Khong do slice. Khong set credential gia de tat (L-R03 / broker-risk).

## 3. Dong tung AC bang doc code + test

### W1 - on_message / set_message_handler + compat
- `websocket.py:117-168`: `__init__(..., on_message=None)` gan `self._message_handler`; `set_message_handler(handler)` public; `_message_handler` van la attribute (compat setattr).
- `run(handler)` (`:705`) van set `_message_handler`.
- `_dispatch_data` (`:557-559`) doc handler qua `_message_handler` tai thoi diem consume (compat setattr van co hieu luc).
- Test: `test_ws_public_handler.py` 8 test GREEN (on_message nhan frame, set_message_handler thay handler, setattr cu van chay, run() cu van chay, async duoc await).

### W2 - pong deadline enforce
- `websocket.py:498-509`: nhanh `action == "ping"` dung `asyncio.wait_for(self._send(reply), timeout=self.PONG_DEADLINE_SECONDS)`; timeout/loi => log error + `_close_for_reconnect()` + return; `_pongs_sent` chi tang khi send xong.
- `PONG_DEADLINE_SECONDS = 60.0` (`:104`).
- Test lifecycle GREEN: `test_slow_pong_closes_the_socket_and_reconnects_exactly_once`, `test_failing_pong_*`, `test_a_pong_within_deadline_*`.

### W3 - connection_expired mot co che
- `websocket.py:520-529`: nhanh `connection_expired` giu log info + `await self._close_for_reconnect()`; khong phat signal rieng, khong tu reconnect trong handler. Reader loop thay `ConnectionClosed` o `:443-448` tu goi `_maybe_reconnect()` => mot co che duy nhat.
- Test: `test_connection_expired_*` GREEN.

### W4 - khong leak task (dem task truoc/sau connect 2 lan)
- `websocket.py:293-375`: `connect()` goi `_cancel_background_tasks()` dau ham; `disconnect()` tai su dung helper; helper cancel + reap `_heartbeat_task`, `_reader_task`, bo qua `asyncio.current_task()`.
- Test lifecycle GREEN: `test_second_connect_*`, `test_reconnect_from_the_reader_loop_leaves_one_reader_and_one_heartbeat`, `test_disconnect_cancels_both_background_tasks`.

### W5 - dispatcher khong chan reader + dropped dem
- `ws_dispatch.py`: `MessageDispatcher` FIFO bounded 1000, 1 consumer task; `submit()` `put_nowait`, `QueueFull` => tang `dropped`, log warning, tra False (khong chan reader, khong nem); `_consume()` await handler, handler loi => log exception, consumer song tiep; `task_done()` trong finally.
- `_dispatch_data()` (`websocket.py:345-356`): dispatcher dang chay => `submit`; chua chay (test/handshake) => await handler inline (giu test cu).
- Test dispatch 7 test GREEN, gom `test_a_blocked_handler_does_not_block_pong_or_the_next_frame`, `test_fifo_order_is_preserved`, `test_full_queue_drops_and_counts_instead_of_blocking`, `test_handler_exception_does_not_kill_the_consumer`.

### W6 - helper from_env + docstring wire format
- `core/config.py:8-50`: `DNSEConfig` docstring Google style + `@classmethod from_env()` doc `DNSE_API_KEY`, `DNSE_API_SECRET`, optional `DNSE_BASE_URL`; thieu key => `ValueError` neu ten.
- `subscribe()` docstring noi ro wire name = `{prefix}.{mid}.{encoding}` voi vi du that `tick.G1.json`, `top_price.G1.json`, `ohlc.1.json`; symbol nam trong `symbols`, khong nam trong channel name; `tick:G1:VNM` va `tick.G1.VNM` la sai.
- `_channel_name()` error message bo sung format dung.
- Test config helper 8 test GREEN.

## 4. Mutation (>= 2) - da restore sau moi mutation

(a) Bo await-neu-coroutine (ep chay sync moi handler): sua `_consume` thanh `result = handler(...)` ma khong await coroutine -> 3 test dispatch fail (`test_fifo_order_is_preserved`, `test_a_blocked_handler_does_not_block_pong_or_the_next_frame`, `test_full_queue_drops_and_counts_instead_of_blocking`). Restore -> 7 passed.

(b) Tat enforce pong deadline: sua nhanh ping thanh `await self._send(reply)` khong `wait_for` -> `test_slow_pong_closes_the_socket_and_reconnects_exactly_once` fail (TimeoutError). Restore -> 7 passed lifecycle.

Sau restore: `git diff --stat` khong co thay doi source (chi file verdict moi).

## 5. R1 / R2 / R4

### R1 - Session dung chung + rate-limit headers
- `http_client.py:61-100`: lazy `requests.Session` (`_get_session()`), mount `HTTPAdapter(pool_connections=10, pool_maxsize=20)`; `request()` goi `self._get_session().request(...)`; `last_rate_limit` property tra ban copy dict doc `X-RateLimit-Limit/Remaining/Reset` bang `.get()` (thieu header khong KeyError), cap nhat ca response loi truoc khi raise; `close()` dong session; `DNSEClient.close()` delegate.
- Test http client 10 test GREEN: 2 request dung cung 1 Session instance, last_rate_limit doc 3 header qua DNSEHttpClient va DNSEClient, thieu header => dict khong co key, response loi van cap nhat.

### R2 - don vi RPM/60
- `async_client.py:423-425`: `get_provider_limiter(urlsplit(url).netloc or "default", Config.RATE_LIMIT_RPM / 60.0)` + comment.
- Test async limiter 2 test GREEN: monkeypatch capture rate == `Config.RATE_LIMIT_RPM / 60.0`; TokenBucket timing >= 0.015s.

### R4 - stub raise + facade fallback
- `explorer/dnse/company.py`, `finance.py`: moi method data raise `NotImplementedError` qua `_raise_unsupported`; constructor van validate credential.
- Facade khong doi: `Company(source="DNSE")` fallback KBS/VCI (`common/data.py:334` bat NotImplementedError); `Finance(source="DNSE")` nap KBS truc tiep (`data.py:1361-1364`).
- Test company/finance 50 test GREEN (moi method raise NotImplementedError, init giu nguyen, facade fallback).

## 6. Cổng repo

- `check_version_sync.py`: exit 0 - `version-sync OK: 3.12.0`.
- build: exit 0 (wheel + sdist 3.12.0).
- `check_dist_contents.py` (PYTHONIOENCODING=utf-8): exit 0 - `dist-contents OK`.
- `check_all.ps1` (gates.md): ruff-src PASS, version-sync PASS, lessons PASS, tcbs-coverage PASS, tcbs-bodies PASS, provider-consistency PASS, encoding PASS, pytest-contract PASS (153), pytest-full FAIL (1 integration credential, pre-existing), mypy-baseline FAIL (drift moi truong, khong do slice).
- websocket.py: 789 dong (duoi tran 800, vuot muc tieu 700) - xem §7.

## 7. websocket.py 789 dong - reservation hay major?

Danh gia: **reservation (minor)**, khong major/blocker.
- Ly do: repo hard limit 800 dong (CLAUDE.md) duoc tuan thu (789). Functionality va test xanh. Plan muc tieu 700 la de con headroom audit fix, khong phai gate cung.
- Tach them (module thu 3) khong can trong slice nay: se tang rui ro regress compat (thin delegate, class attrs) va khong them gia tri functional. Chi nen lam o slice sau neu can them handler/logic moi.
- Ghi nhan: chi 11 dong headroom; moi sua tiep deu phai tach. Khong tao loi ruff/mypy baseline moi (ruff-src PASS).

## 8. mypy-baseline drift (2 loi) - tu kiem chung

- `check_mypy_baseline.py` tren code moi: 2 NEW errors:
  - `vnbroker/connector/dnse/trade.py` :: `Returning Any from function declared to return "str | None" [no-any-return]`
  - `vnbroker/core/utils/user_agent.py` :: `Argument 1 to "dict" has incompatible type "str | dict[Any, Any]"; expected "SupportsKeysAndGetItem[Any, Any]" [arg-type]`
- Tu kiem chung: `git diff --name-only origin/main..HEAD` (38 file) khong chua `trade.py` hoac `user_agent.py` (grep exit 1). Hai file nay khong bi slice cham.
- gates.md §5 da chay gate tren source cu (stash) va cung 2 loi do tren code `origin/main` voi venv moi (mypy 2.5.0 + stub moi hon baseline da commit). Tong loi code moi 1105 < baseline 1107 (4 loi cu duoc fixed). Baseline file khong bi sua trong slice.
- => Drift moi truong, khong do slice. Khong sua baseline trong slice nay (quyet dinh coordinator/Owner).

## 9. Ket luan

**AGREE + reservation** - 0 blocker + 0 major. Focused 404 + contract 153 + full 2416 passed (1 fail pre-existing credential). Mutation 2/2 lam test fail dung muc tieu va da restore. W1-W6, R1, R2, R4 dong bang code + test. websocket.py 789 dong la reservation (khong major). mypy drift la moi truong (2 file khong thuoc diff). Cong publish PyPI la cong rieng cho Owner (khong tinh vao gate nay).
