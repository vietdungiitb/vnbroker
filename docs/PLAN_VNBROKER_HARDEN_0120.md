# PLAN_VNBROKER_HARDEN_0120 - Hardening WS/REST DNSE cho realtime va quota dung yeu cau

> **Lessons ap dung: [L-E01, L-E04, L-E06, L-P01, L-P03, L-P04, L-P05, L-R03]**
>
> Da doc day du: `docs/LESSONS/INDEX.md`, `evidence.md`, `process.md`, `broker-risk.md`,
> `gate-integrity.md` @ `b496ea3`. Nhom `gate-integrity` da doc nhung **khong ap dung**
> (slice nay khong viet gate moi; chi chay gate co san). MANDATORY CHECKLIST tick o §10.

- **Repo**: vnbroker · **Worktree**: `D:\Mujoco Projects\wt\vnbroker-harden-0120`
- **Branch**: `feat/vnbroker-harden-0120` (tach tu `origin/main` @ `b496ea3`)
- **Version dich**: `3.12.0` (minor: additive + sua loi; phan breaking ghi rieng o §7)
- **Coordinator**: `opencode-go/muse-ember-1.1-free`
- **Planner**: `opencode/subq-savant-1.4-free#max`
- **Coder du kien**: `opencode-go/subq-savant-1.4-free#max`
- **Auditors du kien**: `opencode/hy4-flash-free#high` + `opencode-go/beam-contributor#max`
- **Date**: 2026-12-19
- **LIMIT**: toi da 3 vong audit/fix cho moi buoc (workflow-dev-loop SKILL.md:49,77); loi ha tang
  (rate-limit/quota/model unavailable) khong tinh. Chi doc/test offline, **khong goi giao dich that**.
- **Trang thai**: DRAFT - cho B3 audit (2 auditor doc lap).

## §0 SCOPE - file du kien cham

| Nhom | File | Loai |
|---|---|---|
| WS | `vnbroker/connector/dnse/websocket.py` | sua |
| WS | `vnbroker/connector/dnse/ws_channels.py` | **moi** |
| WS | `vnbroker/connector/dnse/ws_dispatch.py` | **moi** |
| WS | `vnbroker/connector/dnse/core/config.py` | sua |
| REST/core | `vnbroker/connector/dnse/core/http_client.py` | sua |
| REST/core | `vnbroker/connector/dnse/client.py` | sua |
| REST/core | `vnbroker/core/utils/async_client.py` | sua (1 dong + comment) |
| REST/core | `vnbroker/core/utils/client.py` | docstring R3 |
| REST/core | `vnbroker/core/utils/rate_limiter.py` | docstring don vi |
| Stub | `vnbroker/explorer/dnse/company.py`, `vnbroker/explorer/dnse/finance.py` | sua |
| Test | `tests/unit/connector/dnse/ws_fakes.py` (helper) | **moi** |
| Test | `tests/unit/connector/dnse/test_ws_public_handler.py` | **moi** |
| Test | `tests/unit/connector/dnse/test_ws_lifecycle.py` | **moi** |
| Test | `tests/unit/connector/dnse/test_ws_dispatch.py` | **moi** |
| Test | `tests/unit/connector/dnse/test_ws_backward_compat.py` | **moi** |
| Test | `tests/unit/connector/dnse/test_dnse_config_helper.py` | **moi** |
| Test | `tests/unit/connector/dnse/test_http_client_session_rate_limit.py` | **moi** |
| Test | `tests/unit/core/test_async_limiter_units.py` | **moi** |
| Test | `tests/unit/core/test_sync_limiter_default.py` | **moi** |
| Test | `tests/unit/explorer/dnse/test_company.py`, `test_finance.py` | sua (R4) |
| Release | `pyproject.toml`, `README.md`, `CLAUDE.md`, `vnbroker/config.py`, `CHANGELOG.md`, `.env.example` | coordinator giu |

> File shared (release + `CHANGELOG` + `CLAUDE.md` + `README.md` + `pyproject.toml` +
> `vnbroker/config.py` + `.env.example`) chi coordinator/release owner duoc sua (L-P04).
> Plan nay nam trong `docs/` (file moi, khong trung owner khac).

## §1 Muc tieu va bang chung tu consumer

vninvest dang phai workaround vnbroker 3.11.0 trong
`D:\Mujoco Projects\vninvest\packages\core\backend\src\market_data\dnse_ws_stream.py` (chi doc):

- `:669-688` boc `_handle_message` (private) de stamp watchdog vi khong co hook frame-level cong khai.
- `:690-699` `setattr(client, '_message_handler', _forward_message)` - comment tai
  `:690-692` noi ro day la duong DUY NHAT de data frame den service
  ("`_dispatch_data` returns early when it is None (vnbroker 3.11.0 websocket.py:526-536)").
- `:701-719` dò `on_tick`/`on_top_price`/`on_board_event` bang `hasattr` - cac attribute nay
  **khong ton tai** o 3.11.0 nen vong lap hien la no-op (dead code).
- `:5`, `:1145-1213` outer restart (client moi moi cycle), `:1045-1079` watchdog/proactive
  reconnect cua rieng vninvest.

Muc tieu slice: hardening tai **nguon** (vnbroker) de vninvest bo duoc shim private,
va de cac duong DNSE WS/REST khong con loi im lang khi gap timeout/expiry/rate-limit.

## §2 In-scope / Out-of-scope

**In-scope**: W1-W6 (WS DNSE), R1-R4 (REST DNSE + core limiter), test offline/fake, bump
version 3.12.0 + build artifact. Ghi nhan consumer o §8.

**Out-of-scope**:
- `vnbroker/broker/**`, `vnbroker/connector/dnse/trade*.py` (write/money/token paths) - chi doc
  thi truong trong slice nay.
- `vnbroker/explorer/dnse/quote.py` (da co price_depth that; khong doi).
- TCBS/KBS/VCI hanh vi ngoai cac diem R4 (fallback facade) - khong doi.
- Publish PyPI / tag / GitHub Release - coordinator duyet rieng (§7).
- Sua repo vninvest (chi ghi nhan, §8).

## §3 Bang khiem khuyet da xac minh (file:line @ b496ea3)

| ID | Vi tri da xac minh | Hien trang do duoc | Hau qua | AC |
|---|---|---|---|---|
| W1 | `websocket.py:152-185` (khong co tham so handler), `:183` (`_message_handler` private), `:727-729` (`run()` gan handler) | Khong co API cong khai; consumer phai `setattr` (`dnse_ws_stream.py:699`) | Vo khi noi bo doi ten; consumer phu thuoc private | AC-W1 |
| W2 | `websocket.py:102` | `grep PONG_DEADLINE_SECONDS` chi tra ve dung `:102` - khong noi nao dung | Ping khong duoc pong kip => server dong 1008, client khong biet ly do, khong vao reconnect | AC-W2 |
| W3 | `websocket.py:508-513` | Chi `logger.info`; khong dong ket noi, khong signal, khong reconnect | Sau 8h `connection_expired` ket noi treo cho toi khi server dong / watchdog ben ngoai | AC-W3 |
| W4 | `websocket.py:383-384` (tao task moi), `:743-780` (`_reconnect` goi `connect`), `:387-405` (chi `disconnect` cancel) | `connect()` khong cancel `_heartbeat_task`/`_reader_task` cu | Heartbeat ro (chay chong) sau reconnect; goi `connect()` ngoai luc dang chay => 2 reader | AC-W4 |
| W5 | `websocket.py:526-536` (await handler inline), `:490-497` (pong nam trong reader loop) | Handler dong bo/cham chan reader loop | Cham handler => khong doc frame => khong pong => bi dong 1008 du socket khoe | AC-W5 |
| W6 | `core/config.py:6-22`; `websocket.py:110-150`, `:244-281`, `:633-654` | `DNSEConfig` khong docstring/helper; `subscribe` docstring khong noi ro wire format | Consumer da tung nham format (theo brief; vninvest hien tai `:876-887` chi dung alias - CHUA XAC MINH literal cu) | AC-W6 |
| R1 | `core/http_client.py:146-152` (`requests.request` moi call), `:169` (chi doc `X-Request-ID` khi loi) | Moi request tao Session/pool moi; khong expose rate-limit header | Mat keep-alive/pooling; khong thay quota con lai | AC-R1 |
| R2 | `async_client.py:423-425` vs `rate_limiter.py:25-28`, `:44-49`; doi chieu `async_client.py:47-60` | `Config.RATE_LIMIT_RPM` (request/phut) truyen vao API nhan **token/giay** => bucket nhanh gap 60 lan | Limiter thuc te de hon khai bao 60x - khong con y nghia | AC-R2 |
| R3 | `core/utils/client.py:34-35`, `:38-48`, `:249-254` | Sync limiter mac dinh `None` (opt-in) | Sync path khong chan; quyet dinh phai tuong minh | AC-R3 |
| R4 | `explorer/dnse/company.py:197-285`, `finance.py:120-222`; mau dung `explorer/kbs/quote.py:761-771`; facade `common/data.py:334`, `:1361-1364` | Stub tra empty DataFrame im lang | Caller tuong "khong co du lieu" thay vi "khong ho tro" | AC-R4 |

**Cac provider WS khac da kiem** (khong cung benh):
`vnbroker/broker/ssi/stream.py:321-351` da co callback cong khai (`on_data`, `on_trading`,
`on_heartbeat`); `vnbroker/brokerage/tcbs/` khong co pattern `on_message`/`_message_handler`.
=> Chi `DNSEWebSocketClient` can sua WS API.
## §4 Quyet dinh thiet ke tung muc (chot trong plan - L-P03)

### W1 - API callback cong khai

- Them tham so keyword-only vao `__init__`:
  `on_message: Optional[Callable[[str, dict], Any]] = None` => gan vao `self._message_handler`.
- Them method cong khai `set_message_handler(handler)` (Google docstring; `None` = bo handler).
- Giu nguyen `run(handler)` (compat) va attribute `_message_handler` (consumer cu setattr van chay).
- KHONG them `on_tick`/`on_depth`: repo khong co bang ma `T` -> nghia (tick/depth) da xac minh
  (CHUA XAC MINH, §11); `on_message(channel, data)` tong quat la du va dung brief cho phep.
- Test compat: setattr `_message_handler`, `run(handler)` va `on_message=` deu route cung mot data frame.

### W2 - Enforce PONG_DEADLINE_SECONDS

- Trong nhanh `action == "ping"` (`websocket.py:490-497`): gui pong qua
  `await asyncio.wait_for(self._send(reply), timeout=self.PONG_DEADLINE_SECONDS)`.
- Timeout hoac loi send => `logger.error` + `await self._close_for_reconnect()`.
- `_close_for_reconnect()` = dong `self._ws` (nuot loi dong), KHONG goi `_maybe_reconnect()` truc tiep:
  reader loop thay `ConnectionClosed` o `:443-448` se tu goi `_maybe_reconnect()` => **mot co che duy nhat**,
  khong double-reconnect.
- Giu nguyen `PONG_DEADLINE_SECONDS = 60.0`; test ha tam gia tri tren instance de khong cho 60s.

### W3 - connection_expired

- Nhanh `:508-513`: giu log info, sau do `await self._close_for_reconnect()`.
- Khong phat signal rieng, khong tu reconnect trong handler (tranh double voi reader loop).
- Test: reader loop dang chay, fake server push `connection_expired` => ws bi dong + `_maybe_reconnect`
  duoc goi **dung 1 lan**.

### W4 - Vong doi task heartbeat/reader khi reconnect

- Them helper `_cancel_background_tasks()` dung chung cho `connect()` (dau ham) va `disconnect()`:
  cancel + reap `_heartbeat_task`, `_reader_task`; bo qua task dang la `asyncio.current_task()`
  (reconnect chay chinh trong reader task cu, khong tu cancel).
- Sau reconnect: dung 1 heartbeat, dung 1 reader (test dem task song).
- `disconnect()` tai su dung helper thay vi lap code hien tai.

### W5 - Dispatch qua queue, khong chan reader

- Module moi `ws_dispatch.py`: `class MessageDispatcher`
  - `handler_getter: Callable[[], Optional[Callable[[str, dict], Any]]]` (doc `_message_handler`
    tai thoi diem consume => compat setattr van co hieu luc).
  - `asyncio.Queue` FIFO bounded `DISPATCH_QUEUE_MAXSIZE = 1000`, **mot** consumer task
    => giu nguyen thu tu message cho handler mac dinh.
  - `submit(channel, data) -> bool`: `put_nowait`; `QueueFull` => tang `dropped`, log warning,
    tra `False` (khong chan reader, khong nem).
  - `_consume()`: await handler; handler loi => log exception, consumer song tiep;
    `task_done()` trong `finally`.
  - `start()`/`stop()` idempotent; `join()` chi de test.
- `_dispatch_data()`: dispatcher dang chay => `submit`; chua chay (goi truc tiep trong test hoac
  handshake) => `await` handler inline nhu cu (giu test cu xanh, khong doi ngu nghia).
- Dispatcher duoc tao/start o `connect()`, stop o `disconnect()`/dau `connect()` moi.
- Test "khoang lang": handler block bang `asyncio.Event`; trong luc block, server ping van duoc pong
  va data frame thu 2 van duoc doc; 2 frame den handler dung thu tu.

### W6 - DNSEConfig + wire-name docs

- `DNSEConfig` them docstring Google style (Attributes) + `@classmethod from_env()`:
  doc `DNSE_API_KEY`, `DNSE_API_SECRET`, optional `DNSE_BASE_URL`; thieu key => `ValueError`
  neu ro ten bien thieu. Constructor hien tai giu nguyen thu tu (`api_key`, `api_secret`, ...).
- `subscribe()` docstring: noi ro wire name = `{prefix}.{mid}.{encoding}` voi vi du that
  `tick.G1.json`, `top_price.G1.json`, `ohlc.1.json`; symbol nam trong `symbols`, KHONG nam trong
  channel name; `tick:G1:VNM` va `tick.G1.VNM` la sai.
- `_channel_name()` error message bo sung format dung.
- `CHANNEL_ALIASES` / `CHANNELS` giu nguyen gia tri.

### R1 - Session pooling + expose rate-limit headers

- `DNSEHttpClient` giu 1 `requests.Session` lazy (`_get_session()`), mount `HTTPAdapter`
  `pool_connections=10, pool_maxsize=20`; `request()` goi `self._get_session().request(...)`
  thay `requests.request(...)`.
  - Lazy de instance tao bang `__new__` trong test hien co (`test_write_gate_layer.py:311`) van chay.
  - `close()` dong session; `DNSEClient.close()` delegate.
- `last_rate_limit` property (tra ban copy dict) tren `DNSEHttpClient` va `DNSEClient`:
  doc `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset` tu `response.headers`
  bang `.get()` (L-R03 - thieu header khong KeyError, chi vang key), cap nhat ca response loi
  truoc khi raise. Kieu tra ve cua `request()` `(status, parsed)` **khong doi**.
- Docstring ghi caveat: `requests.Session` khong duoc cam ket thread-safe; neu do thay
  contention thi chuyen per-thread session o slice sau (khong lam bay gio).
- Test bang fake Session/fake response, khong mang.

### R2 - Don vi limiter async

- `async_client.py:423-425`: doi thanh
  `get_provider_limiter(urlsplit(url).netloc or "default", Config.RATE_LIMIT_RPM / 60.0)`
  + comment "registry nhan token/giay; RPM/60".
- Test don vi: monkeypatch `get_provider_limiter` trong `async_client`, stub `_send_with_retry`,
  goi `async_send_request` => assert rate == `Config.RATE_LIMIT_RPM / 60.0`.
- Test thoi gian: `TokenBucketRateLimiter(rate=50, capacity=1)`; acquire 1 tuc thi; do acquire 2
  bang `time.monotonic` => `>= 0.015s` (ky vong ~0.02s, tolerance rong de khong flaky).
- Ghi nhan drift: `.env.example:54` ghi 500 con `Config.RATE_LIMIT_RPM` default 300
  (`config.py:27`) - sua comment `.env.example` ve 300 trong cung slice (1 dong).

### R3 - Sync limiter mac dinh

- **QUYET DINH: giu mac dinh TAT** (`_rate_limiter = None`).
- Ly do: bat mac dinh la thay doi hanh vi toan bo consumer sync (300 RPM => 5 req/s) khong co
  yeu cau do dac; async path da throttle mac dinh qua provider limiter; consumer muon gioi han
  thi da co `configure_rate_limiter()` va `set_provider_limiter()` (registry dung chung).
- Khong doi code hanh vi; chi mo rong docstring `configure_rate_limiter`/`get_rate_limiter`
  ghi ro mac dinh TAT + cach bat. Test khoa quyet dinh (`_rate_limiter is None` sau import;
  sau `configure_rate_limiter(5)` thi `get_rate_limiter().rate == 5`).
- Muon bat mac dinh => slice rieng co do luong (ghi o §11).

### R4 - DNSECompany / DNSEFinance stub

- Moi method data (9 cua Company, 4 + alias cua Finance) raise `NotImplementedError` qua helper
  `_raise_unsupported(method)`; message neu provider thay the (VCI/KBS/TCBS) va ly do.
- Giu constructor validate credential (ProviderRegistry/compat).
- Xoa schema constants + `_empty_df`/`_log_fallback` (dead sau khi raise) => file ngan lai.
- `financial.py` shim van alias `Finance(DNSEFinance)`.
- Facade khong doi: `Company(source="DNSE")` fallback KBS/VCI nho `common/data.py:334` bat
  `NotImplementedError`; `Finance(source="DNSE")` von nap KBS truc tiep (`data.py:1361-1364`).
- Migration (CHANGELOG): code goi truc tiep `DNSECompany`/`DNSEFinance` gio nhan
  `NotImplementedError` thay vi empty DataFrame - bat exception hoac dung source khac.

## §5 Cau truc file va ngan sach dong

`websocket.py` hien **811 dong** (do bang `(Get-Content vnbroker/connector/dnse/websocket.py).Count`
@ b496ea3), da vuot 800 truoc khi them gi. Vi vay tach truoc khi hardening:

| File | Hien tai | Du kien | Noi dung |
|---|---|---|---|
| `connector/dnse/websocket.py` | 811 | <= 700 | class client: auth, lifecycle, heartbeat, reconnect, compat delegate |
| `connector/dnse/ws_channels.py` | - | ~190 | alias + `channel_name` + `wire_names` + `validate_subscription_args` + `normalise_symbols` (pure, docstring W6) |
| `connector/dnse/ws_dispatch.py` | - | ~110 | `MessageDispatcher` (queue, consumer, dropped counter) |
| `connector/dnse/core/http_client.py` | 181 | ~240 | R1 |
| `connector/dnse/client.py` | 785 | ~795 | R1 property/close (khong them method khac) |
| `core/utils/async_client.py` | 499 | ~505 | R2 |
| `core/utils/rate_limiter.py` | 134 | ~140 | docstring don vi |
| `core/utils/client.py` | 523 | ~535 | R3 docstring |
| `explorer/dnse/company.py` | 291 | ~180 | R4 |
| `explorer/dnse/finance.py` | 228 | ~150 | R4 |

- `websocket.py` giu thin delegate `_channel_name`, `_wire_names`, `_validate_subscription_args`,
  `_normalise_symbols`, class attrs `CHANNEL_ALIASES`/`CHANNELS` de test cu
  (`test_websocket_protocol.py:167-222`) khong phai sua.
- Khong doi `__init__.py` export (`DNSEClient`, `Trade`, `DNSEWebSocketClient` van du).
- Moi file <= 800 dong; `websocket.py` <= 700 de con headroom cho audit fix.

## §6 Test plan va ma tran truy vet AC

### §6.1 Ha tang test

- **Fake WS o tang frame** theo dung pattern hien co (`test_websocket_protocol.py:50-68`, chay bang
  `asyncio.run`, khong co pytest-asyncio): helper moi `tests/unit/connector/dnse/ws_fakes.py`
  (~60 dong) voi `sent`, `queue`, `closed`, `push()`, `recv()` raise
  `websockets.exceptions.ConnectionClosed` sau khi close. Khong mang, khong credential.
- Test file cu `test_websocket_protocol.py` va `test_subscribe_contract.py` **khong sua** (bang chung compat).
- Moi test hanh vi moi phai **DO do tren b496ea3 truoc khi sua** (fail-before, L-E06) va dan output
  vao evidence cua coder; test chi xanh truoc lan sau = bang chung 0.

### §6.2 Danh sach test moi

| File | Case chinh |
|---|---|
| `test_ws_public_handler.py` | `on_message=` nhan data frame; `set_message_handler` thay handler; setattr `_message_handler` cu van chay; `run(handler)` cu van chay; handler async duoc await |
| `test_ws_lifecycle.py` | W2: pong send tre > deadline (PONG_DEADLINE_SECONDS=0.05) => ws.closed + 1 reconnect; pong send raise => ws.closed + 1 reconnect; W3: connection_expired => ws.closed + dung 1 reconnect; W4: connect 2 lan => 1 heartbeat song, 1 reader song, task cu cancelled |
| `test_ws_dispatch.py` | W5: handler block => ping van duoc pong + frame ke tiep van doc; thu tu 2 frame giu nguyen; queue day => `dropped` tang, reader khong block; handler loi => consumer song |
| `test_ws_backward_compat.py` | AC-COMPAT: constructor `DNSEConfig(api_key, api_secret)` positional; subscribe wire payload nhu test cu; `_message_handler` setattr |
| `test_dnse_config_helper.py` | W6: `from_env()` doc dung 3 bien; thieu => ValueError neu ten; `tick:G1:VNM` bi tu choi voi message neu format |
| `test_http_client_session_rate_limit.py` | R1: 2 request dung cung 1 Session instance; `last_rate_limit` doc 3 header qua `DNSEHttpClient` va `DNSEClient`; thieu header => dict khong co key (khong KeyError); response loi van cap nhat |
| `test_async_limiter_units.py` | R2: don vi `RPM/60` (monkeypatch capture) + test thoi gian TokenBucket |
| `test_sync_limiter_default.py` | R3: mac dinh None; configure thi rate dung |
| `test_company.py` / `test_finance.py` (sua) | R4: moi method raise `NotImplementedError`; init giu nguyen; facade Company(source=DNSE) van fallback (mock KBS) |

### §6.3 Ma tran truy vet REQ -> task -> test

| REQ | Task (§4) | Test |
|---|---|---|
| AC-W1 | W1 | `test_ws_public_handler.py` |
| AC-W2 | W2 | `test_ws_lifecycle.py::test_pong_deadline_*` |
| AC-W3 | W3 | `test_ws_lifecycle.py::test_connection_expired_*` |
| AC-W4 | W4 | `test_ws_lifecycle.py::test_reconnect_cancels_old_tasks` |
| AC-W5 | W5 | `test_ws_dispatch.py` |
| AC-W6 | W6 | `test_dnse_config_helper.py` |
| AC-R1 | R1 | `test_http_client_session_rate_limit.py` |
| AC-R2 | R2 | `test_async_limiter_units.py` |
| AC-R3 | R3 | `test_sync_limiter_default.py` |
| AC-R4 | R4 | `test_company.py`, `test_finance.py` |
| AC-COMPAT | tat ca | full suite + `test_ws_backward_compat.py` |
| AC-RELEASE | §7 | `check_version_sync.py`, `build`, `check_dist_contents.py` |
| AC-CONSUMER | §8 | tai lieu (khong code vninvest) |

### §6.4 Lenh test

```powershell
# worktree, venv rieng (L-P01 - KHONG dung .venv cua checkout chinh)
python -m venv .venv
.venv\Scripts\pip install -e ".[test,lint]" build
.venv\Scripts\python -m pytest tests/unit/connector/dnse tests/unit/core tests/unit/explorer/dnse -q
.venv\Scripts\python -m pytest tests/ -q --timeout=300
.venv\Scripts\python -m pytest tests/contract -q
```

## §7 Version 3.12.0 va phat hanh

| Noi khai | Vi tri | Gia tri |
|---|---|---|
| pyproject (SSOT) | `pyproject.toml:7` | `version = "3.12.0"` |
| README badge dau tien | `README.md:5` | `> **v3.12.0** - <tom tat>` |
| CLAUDE.md | `CLAUDE.md:374` | `Current version: **3.12.0**` |
| VERSION_REQUIREMENTS | `vnbroker/config.py:101` | them `"3.12.0": {}` |
| VERSION_NOTICES | `vnbroker/config.py:106+` | them entry `"3.12.0"` |
| CHANGELOG | `CHANGELOG.md` (tren cung) | `### v3.12.0 - ...` |
| dist metadata | `.venv` cua worktree | `pip install -e .` SAU bump |

- `scripts/check_version_sync.py` kiem 5 nguon + metadata dist + khong literal version trong tests
  => test moi KHONG duoc viet `"3.12.0"` literal (derive tu `pyproject.toml` neu can).
- Build + check:
  ```powershell
  .venv\Scripts\python -m build
  .venv\Scripts\python scripts\check_dist_contents.py dist/
  ```
- **Publish NGOAI slice**: `.github/workflows/publish.yml` chi chay khi GitHub Release duoc publish
  hoac `workflow_dispatch` (TestPyPI/PyPI). Slice nay KHONG tag, KHONG release, KHONG publish;
  coordinator duyet rieng (AC-RELEASE chi tinh build + dist check local).
- **Phan breaking (ghi ro, khong giau)**: R4 doi hanh vi goi truc tiep `DNSECompany`/`DNSEFinance`
  (empty DF -> `NotImplementedError`). Facade `Company`/`Finance` khong doi (fallback KBS/VCI).
  Theo brief chot `3.12.0` + migration note; neu Owner muon strict semver thi phai thanh `4.0.0`
  - quyet dinh cua Owner, ghi o day de audit thay.

## §8 Ghi nhan consumer vninvest (chi doc, KHONG sua repo vninvest)

File `packages/core/backend/src/market_data/dnse_ws_stream.py` sau khi nang pin len 3.12.0:

| Shim hien tai | Vi tri | Sau 3.12.0 |
|---|---|---|
| `setattr(client, '_message_handler', _forward_message)` | `:690-699` | **BO** - dung `DNSEWebSocketClient(config, on_message=...)` hoac `set_message_handler()` |
| vong `hasattr` `on_tick`/`on_top_price`/`on_board_event` | `:701-719` | **BO** - dead code (attribute khong ton tai o 3.11.0) |
| boc `_handle_message` de stamp watchdog | `:669-688` | **GIU** - chua co hook frame-level cong khai; de xuat `on_frame` o slice sau (ngoai scope) |
| outer restart moi cycle | `:5`, `:1145-1213` | **GIU** - watchdog/proactive reconnect/gap catch-up van la trach nhiem vninvest; chi gian khi W3/W4 chung minh |
| tu dung wire names / aliases | `:876-887` | **GIU alias** (`trade`, `quote`) - docstring W6 noi ro format, khong doi API |
| watchdog/pump rieng | `:1045-1079` | **GIU** |

## §9 Rollback

- Moi thay doi nam tren 1 branch `feat/vnbroker-harden-0120`; chua publish.
- Rollback = `git revert` commit cua slice (hoac bo branch) - khong co migration DB, khong co state.
- Version bump nam cung commit release; neu revert thi tra `3.11.0` o dung 5 noi.
- Khong co giu claim/worktree mo coi: dong slice thi `git worktree remove` (go junction `.venv`
  bang `rmdir` khong `/s` neu co - L-P02).

## §10 Gate matrix va MANDATORY CHECKLIST

### §10.1 Baseline (CHUA DO - worktree chua co `.venv`; coder phai do TRUOC khi sua)

| Gate | Lenh | Baseline @ b496ea3 |
|---|---|---|
| pytest full | `.venv\Scripts\python -m pytest tests/ -q --timeout=300` | CHUA DO |
| pytest contract | `.venv\Scripts\python -m pytest tests/contract -q` | CHUA DO |
| pytest DNSE/core | `.venv\Scripts\python -m pytest tests/unit/connector/dnse tests/unit/core tests/unit/explorer/dnse -q` | CHUA DO |
| check_all | `pwsh -File scripts/check_all.ps1` | CHUA DO |
| version-sync | `.venv\Scripts\python scripts\check_version_sync.py` | CHUA DO (dang 3.11.0) |
| build + dist | `.venv\Scripts\python -m build` + `check_dist_contents.py dist/` | CHUA CHAY |

> Moi so trong bang phai duoc thay bang output that, kem commit + worktree, truoc khi B8.
> Gate do => chay lai lan 2 va ghi ca hai (L-E04).

### §10.2 Lessons checklist

- [x] **L-E01** - moi con so trong plan kem lenh tai hien (xem Appendix); baseline chua do ghi
      `CHUA DO`, khong suy dien.
- [x] **L-E04** - gate do se chay lai lan 2 truoc ket luan; bao cao ghi ca hai lan neu khac.
- [x] **L-E06** - test W1-W5 goi code that (`_reader_loop`, `_handle_message`, `MessageDispatcher`)
      qua fake transport; phai DO tren ban truoc khi sua.
- [x] **L-P01** - moi so do trong `wt/vnbroker-harden-0120` voi `.venv` rieng; ghi ro noi do.
- [x] **L-P03** - `websocket.py` 811 > 800 da chot split o §5.
- [x] **L-P04** - bang owner §0 + §12; `__init__.py` khong doi.
- [x] **L-P05** - B8 audit doc lap 2 auditor; coordinator tu chay gate lai, khong tin bao cao coder.
- [x] **L-R03** - header rate-limit doc bang `.get()`; co test thieu header.

## §11 CHUA XAC MINH

1. Baseline test count/exit cua worktree - chua co `.venv` rieng (L-P01), coder phai do dau tien.
2. DNSE co thuc su gui `X-RateLimit-*` khong - test offline chi chung minh plumbing; can probe live ngoai slice.
3. Sau `connection_expired` server co tu dong ket noi khong - tai lieu noi "expects reconnect" nhung chua do;
   thiet ke dong phia client van dung (khong double).
4. `PONG_DEADLINE_SECONDS` 60s la so cua server; client enforce bang `wait_for` - test dung gia tri rut gon.
5. Bang ma `T` -> tick/depth: chua co trong repo => chua them `on_tick`/`on_depth`.
6. `requests.Session` duoi tranh chap da thread - requests khong cam ket thread-safe; neu do thay loi thi chuyen per-thread.
7. R4 co the anh huong consumer ngoai repo dang dua vao empty DF - da ghi migration; chua quet het cac repo consumer.
8. DNSE company/finance that su khong co endpoint (CLAUDE.md khang dinh NotImpl) - khong probe lai trong slice nay.

## §12 Workstreams du kien (cho coordinator chia coder)

| WS | Noi dung | File | AC | Phu thuoc |
|---|---|---|---|---|
| WS1 | WS hardening | `websocket.py`, `ws_channels.py`, `ws_dispatch.py`, `ws_fakes.py`, `test_ws_*` | W1-W6, COMPAT | can §5 split |
| WS2 | REST/core | `http_client.py`, `connector/dnse/client.py`, `async_client.py`, `rate_limiter.py`, `core/utils/client.py`, `test_http_client_session_rate_limit.py`, `test_async_limiter_units.py`, `test_sync_limiter_default.py` | R1-R3 | doc lap |
| WS3 | Stub DNSE | `explorer/dnse/company.py`, `finance.py`, `test_company.py`, `test_finance.py` | R4 | doc lap |
| WS4 | Release/docs | `pyproject.toml`, `README.md`, `CLAUDE.md`, `vnbroker/config.py`, `CHANGELOG.md`, `.env.example`, plan/audit docs | RELEASE | sau WS1-WS3 |

> Hai auditor B3/B8 phai khac nhau va khac coordinator/planner/coder (AGENTS.md global). Coder
> moi WS mot model/slot theo pool round-robin; ghi model + variant vao brief/ledger.

## Appendix - lenh tai hien xac minh khiem khuyet

```powershell
(Get-Content vnbroker/connector/dnse/websocket.py).Count        # 811 @ b496ea3
git grep -n "PONG_DEADLINE_SECONDS" -- vnbroker                 # chi websocket.py:102
git grep -n "_message_handler" -- vnbroker/connector/dnse       # :183, :532-534, :729
git grep -n "requests.request" -- vnbroker/connector/dnse/core/http_client.py   # :146
git grep -n "RATE_LIMIT_RPM" -- vnbroker/core/utils/async_client.py             # :424
git grep -n "connection_expired" -- vnbroker/connector/dnse/websocket.py        # :508
git grep -n "_rate_limiter" -- vnbroker/core/utils/client.py                    # :34-35, :250-254
```