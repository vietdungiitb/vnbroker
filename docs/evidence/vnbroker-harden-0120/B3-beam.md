# B3 verdict (auditor 2) - VNBROKER-HARDEN-0120

## Identity

- Coordinator: `opencode-go/muse-ember-1.1-free`
- Planner: `opencode/subq-savant-1.4-free#max`
- Coder du kien: `opencode-go/subq-savant-1.4-free#max`
- Auditor (ghe 2, file nay): `opencode-go/beam-contributor#max`
- Auditor con lai: `opencode/hy4-flash-free#high`
- Doi tuong: `docs/PLAN_VNBROKER_HARDEN_0120.md` @ `ad40fe9`
- Worktree: `D:\Mujoco Projects\wt\vnbroker-harden-0120`
- Ngay: 2026-12-19
- Verdict: **AGREE with reservations** (R1..R10). Khong co blocker lam dung plan; cac reservation phai duoc xu ly khi code/test.

## 1. Tuong thich nguoc - bang doi chieu

| API cong khai bi cham | Plan giu o dau | Danh gia |
|---|---|---|
| `DNSEWebSocketClient.__init__(config, *, encoding, reconnect)` + `on_message` moi | §4 W1, keyword-only | OK, khong vo positional cu |
| `run(handler)` | §4 W1 giu nguyen | OK, van set `_message_handler` |
| `setattr(client, "_message_handler", ...)` | §4 W5 `handler_getter` doc tai thoi diem consume | OK, phai dam bao getter doc `_message_handler` moi lan consume (R1) |
| `DNSEConfig(api_key, api_secret, ...)` positional | §4 W6 constructor giu thu tu | OK |
| `subscribe(...)` / `unsubscribe(...)` | Khong doi signature | OK |
| `_channel_name`, `_wire_names`, `_validate_subscription_args`, `_normalise_symbols` | §5 giu thin delegate trong `websocket.py` | OK, test cu `test_websocket_protocol.py:167-222` khong sua |
| `CONTROL_ACTIONS`, `is_control`, `DNSEWebSocketError` | Giu tai `websocket.py` | OK |
| `DNSEHttpClient.request()` tra `(status, parsed)` | §4 R1 giu kieu tra ve | OK |
| `DNSEHttpClient.__new__` (test) | §4 R1 session lazy | OK, can `getattr` an toan (R8) |
| `DNSEClient` method cong khai | §4 R1 chi them property/close | OK |
| `async_send_request(...)` | §4 R2 chi don vi RPM/60 | OK |
| `configure_rate_limiter` / `get_rate_limiter` | §4 R3 chi docstring | OK |
| `DNSECompany` / `DNSEFinance` truc tiep | §4 R4 raise `NotImplementedError` | BREAKING co chu dich, da ghi migration (R6) |
| Facade `Company(source="DNSE")` / `Finance(source="DNSE")` | R4 fallback KBS/VCI qua `_call_with_fallback` / `_load_direct_provider` | OK |

## 2. Provider WS khac (SSI, TCBS)

Plan §3 + §9 da kiem: SSI da co callback cong khai (`broker/ssi/stream.py:316-351`),
TCBS khong co pattern `on_message`/`_message_handler`. Quyet dinh chi sua DNSE la hop ly,
co ly do ro. Khong can dong bo pattern sang SSI/TCBS trong slice nay.

## 3. Tach file websocket.py

- `websocket.py` 811 dong > 800 (L-P03); split thanh `ws_channels.py` (~190) + `ws_dispatch.py` (~110) la can thiet.
- Plan giu thin delegate va class attrs nen import cu `from vnbroker...websocket import X` khong vo.
- Can dam bao `CONTROL_ACTIONS`, `DNSEWebSocketClient`, `DNSEWebSocketError` van import duoc tu
  `websocket` (plan da giu). Khong promise module `ws_channels`/`ws_dispatch` la public contract.
- Can kiem so dong sau split: `websocket.py <= 700`, moi file <= 800 (R10).

## 4. Test va baseline

- Venv rieng trong worktree (L-P01) va lenh trong §6.4 la dung.
- Fake WS o tang frame (ws_fakes.py) phai raise `websockets.exceptions.ConnectionClosed` sau close
  de W2/W3 test `_maybe_reconnect` (R3).
- Baseline chua do, plan da ghi `CHUA DO` (L-E01) - chap nhan.
- AC-COMPAT can chay full suite lan 2 (L-E04) truoc ket luan B8.

## 5. Release

- Bump 3.12.0: plan liet ke `pyproject.toml`, `README.md`, `CLAUDE.md`, `vnbroker/config.py`
  (VERSION_REQUIREMENTS + VERSION_NOTICES), `CHANGELOG.md`, `.env.example`. `check_version_sync.py`
  chi kiem 4 nguon + metadata dist; `.env.example` khong trong gate (R5).
- `publish.yml` chi chay khi GitHub Release published hoac `workflow_dispatch` (TestPyPI/PyPI) -
  dung plan §7. Slice khong tag/release/publish.
- `check_dist_contents.py` chan file la trong wheel (tests/docs/scripts) - dung.

## 6. Lessons / file size / mypy / ruff

- `check_lessons.py` (C1/C2/DRIFT) chay trong `check_all.ps1`; plan khong them lesson moi - OK.
- File size max 800; plan da chot split truoc (L-P03) - OK.
- mypy baseline/ruff trong `check_all` - plan khong thay doi baseline; can dam bao code moi khong
  tao loi ruff F401/F821/B006.

## 7. Consumer vninvest

- Plan §8 ghi nhan bo shim `setattr` va vong `hasattr` dead code, giu `_handle_message` wrapping
  (watchdog) va outer restart - du. `on_frame` de xuat slice sau - chap nhan (out of scope).
- Luu y: sau W5 dispatch qua queue, thoi diem stamp watchdog co the dich so voi frame handling;
  giu `_handle_message` wrapping la dung (R7).

## Findings (reservations)

- **R1** `plan §4 W5` (dong ~146): `_consume()` viet "await handler" se vo voi handler dong bo
  (test `test_data_messages_reach_the_handler_with_T_as_the_channel`, `test_async_handlers_are_awaited`).
  Yeu cau implementation goi handler va chi `await` neu la coroutine, giong `_dispatch_data` hien tai
  (`websocket.py:534-536`).
- **R2** `plan §5`: can ghi ro import compat contract cho `CONTROL_ACTIONS`, `DNSEWebSocketClient`,
  `DNSEWebSocketError` tu `websocket` (khong chi "thin delegate" chung chung). Neu channel logic chuyen
  hoan toan sang `ws_channels`, van phai re-export.
- **R3** `plan §6.1`: `ws_fakes.py` phai mo phong `recv()` raise `ConnectionClosed` sau close,
  neu khong W2/W3 se khong kich hoat `_maybe_reconnect` dung 1 lan.
- **R4** `plan §4 W4/W5`: khi reconnect, phai stop dispatcher cu (neu co) truoc khi tao moi,
  tranh 2 consumer task; can ghi ro trong plan.
- **R5** `plan §7` (dong 339): "tra 3.11.0 o dung 5 noi" sai lech thuc te: co 7 nguon
  (pyproject, README, CLAUDE, config VERSION_REQUIREMENTS, config VERSION_NOTICES, CHANGELOG,
  .env.example). `check_version_sync` chi kiem 4 + metadata. Checklist release phai liet ke day du
  va dam bao sua `.env.example` 500 -> 300 (R2).
- **R6** `plan §4 R4` / §7: breaking change (empty DF -> NotImplementedError) nam trong minor 3.12.0.
  Plan da de xuat Owner quyet dinh 4.0.0 - can Owner chot truoc release; neu giu 3.12.0 thi
  migration note bat buoc.
- **R7** `plan §8`: sau W5, stamp watchdog co the dich; giu `_handle_message` wrapping la dung,
  nhung can ghi ro trong consumer note (khong them `on_frame` trong slice nay).
- **R8** `plan §4 R1`: `_get_session()` phai dung `getattr(self, "_session", None)` de tuong thich
  voi instance tao bang `__new__` (test `test_write_gate_layer.py:311`).
- **R9** `plan §4 R2`: tolerance `>= 0.015s` cho TokenBucket timing co the flaky tren CI cham;
  nen giu tolerance rong hoac dung fake clock.
- **R10** `plan §5`: can verify so dong thuc te sau split (websocket.py <= 700, moi file <= 800)
  va khong tao loi ruff/mypy baseline moi.

## Ket luan

Plan duoc thiet ke tot, tuong thich nguoc duoc giu co chu dich, split bat buoc de tuan thu
ngan sach dong, release va consumer duoc ghi nhan day du. **AGREE** - coder co the bat dau,
nhung phai xu ly R1, R3, R4, R8 trong luc implement; R5, R6 can coordinator/Owner chot truoc
release.
