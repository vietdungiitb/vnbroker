# B3 verdict - VNBROKER-HARDEN-0120 (iceman-oc, ghe 2)

## Identity
- Coordinator: `opencode-go/muse-ember-1.1-free`
- Planner: `opencode/subq-savant-1.4-free#max`
- Coder du kien: `opencode-go/subq-savant-1.4-free#max`
- Auditor ghe 2 (file nay): `opencode/iceman-free` (highest-variant: none-available)
- Auditor ghe 1: `opencode-go/beam-contributor#max` (AGREE+R1-R10, da doc de biet pham vi; ket luan duoi doc lap)
- Doi tuong: `docs/PLAN_VNBROKER_HARDEN_0120.md` @ `ad40fe9` (HEAD worktree cung co `640c227` evidence beam)
- Worktree: `D:\Mujoco Projects\wt\vnbroker-harden-0120`
- Ngay: 2026-12-19

## Verdict
**AGREE with reservations** (khong co blocker lam dung huong plan). Reservation can chot khi implement/release: O1-O4.

## Bang kiem W1-W6 (tu mo file:line)

| ID | Bang chung da mo | Ket luan |
|---|---|---|
| W1 | `websocket.py:154-195` (`__init__` chi co `config, *, encoding, reconnect`; khong co handler param) ; `:183` (`self._message_handler: Optional[Callable[[str, dict], Any]] = None`) ; `:727-729` (`run(handler)` gan `self._message_handler = handler`) ; `:526-536` (`_dispatch_data` return early neu handler None; goi handler, await neu coroutine) | XAC NHAN. Khong co API cong khai; consumer buoc phai setattr/boc private. Thiet ke W1 (kw-only `on_message` + `set_message_handler`, giu `run`/setattr) backward-compatible, du. |
| W2 | `websocket.py:102` (`PONG_DEADLINE_SECONDS = 60.0`) ; grep `PONG_DEADLINE_SECONDS` chi 1 dong `:102` (khong noi dung) ; ping handler `:490-497` chi gui pong echo timestamp, khong timeout/close | XAC NHAN. Deadline khai bao nhung khong enforce. W2 dung huong: `wait_for(_send(pong), PONG_DEADLINE_SECONDS)` + close-for-reconnect; khong goi `_maybe_reconnect()` truc tiep (tranh double). |
| W3 | `websocket.py:508-513` (`connection_expired` -> chi `logger.info(...)`, khong dong ws/khong signal) | XAC NHAN. Sau 8h session treo toi khi server dong/ben ngoai can thiep. W3 dong ws de reader loop tu reconnect la 1 co che duy nhat. |
| W4 | `websocket.py:383-384` (`connect()` tao `_reader_task` + `_heartbeat_task` moi, KHONG cancel task cu) ; `:743-780` (`_reconnect` close ws cu roi goi `connect()` => tao task moi) ; `:387-405` (`disconnect()` moi cancel+reap 2 task) ; `:438-448` (`_reader_loop` bat `ConnectionClosed` -> `_maybe_reconnect()` roi return) | XAC NHAN leak/double-task. W4 can helper `_cancel_background_tasks()` dung chung (connect dau ham + disconnect), bo qua `current_task()` vi reconnect dang chay trong reader task cu. |
| W5 | `websocket.py:526-536` (`_dispatch_data` await handler inline) ; `:472-480` (`_reader_loop` `await self._handle_message(...)` inline => handler cham chan ca vong doc, ke ca pong) | XAC NHAN. Handler cham/dong bo chan reader -> khong doc frame -> khong pong -> server dong 1008. W5 queue+1 consumer FIFO dung huong, nhung phai giu semantics await-coroutine (O1). |
| W6 | `core/config.py:6-22` (`DNSEConfig` dataclass, khong docstring, khong `from_env()`) ; `websocket.py:244-281` (`subscribe` docstring khong neu wire format `{prefix}.{mid}.{encoding}` / symbol nam trong `symbols`) ; `:633-654` (`_channel_name` error message chung chung) | XAC NHAN. W6 (docstring + `from_env()` + vi du wire name) additive, an toan. |

## Bang kiem R1-R4

| ID | Bang chung da mo | Ket luan |
|---|---|---|
| R1 | `core/http_client.py:146-152` (moi request goi `requests.request(...)` tao ket noi moi) ; `:169` (chi doc `X-Request-ID` khi loi) ; khong cap nhat rate-limit header | XAC NHAN. Khong pooling, khong expose rate-limit. Plan R1 (Session lazy + mount adapter + `last_rate_limit` doc `.get()` ca success/loi, giu return `(status, parsed)`) hop ly. Can `getattr(self, "_session", None)` vi test tao bang `__new__` (`tests/unit/connector/dnse/test_write_gate_layer.py:311`). |
| R2 | `core/utils/async_client.py:423-425` truyen `Config.RATE_LIMIT_RPM` vao `get_provider_limiter(...)` ; `core/utils/rate_limiter.py:25-28,44-49,75-86` dinh nghia `rate` la "Tokens added per second" va tinh theo token/giay ; `config.py:27` default `RATE_LIMIT_RPM = 300` ; `.env.example:54` ghi `vnbroker_RATE_LIMIT_RPM=500` (drift) | XAC NHAN. Don vi sai 60x (RPM dua vao cho token/giay). R2 sua `RPM/60.0` + test monkeypatch + test timing dung. Sua `.env.example` ve 300 hoac ghi ro don vi (O2). |
| R3 | `core/utils/client.py:34-35` (`_rate_limiter: Optional[TokenBucketRateLimiter] = None`) ; `:38-48` (`configure_rate_limiter` opt-in) ; `:249-254` (chi throttle khi `_rate_limiter is not None`) | XAC NHAN. Mac dinh TAT. Giu TAT, chi mo rong docstring la an toan (tranh doi hanh vi ngam sync consumer). |
| R4 | `explorer/dnse/company.py:196-216,218-285` tra empty DF + log fallback ; `explorer/dnse/finance.py:118-150,152-222` tuong tu ; `common/data.py:326-345` (`_call_with_fallback` bat `NotImplementedError, AttributeError, UnsupportedMethodError` va cung fallback khi DF rong) ; `common/data.py:1361-1364` (`Finance._load_direct_provider` DNSE -> KBSFinance truc tiep) | XAC NHAN stub im lang. Doi sang `NotImplementedError` van tuong thich facade Company (facade da bat) va khong anh huong `Finance(source="DNSE")` (path bypass DNSEFinance). Breaking chi voi caller goi truc tiep `DNSECompany/DNSEFinance` -> can migration ro (O3). |

## Version / check_version_sync / khuyen nghi R4

- `git grep -n "3.11.0"` = 26 match. Vi tri version hien hanh can bump: `pyproject.toml:7`, `README.md:5`, `CLAUDE.md:374`, `vnbroker/config.py:101` (VERSION_REQUIREMENTS), `vnbroker/config.py:106-108` (VERSION_NOTICES) = 5 token o 4 file. `CHANGELOG.md` giu muc 3.11.0 (lich su) va THEM muc 3.12.0 o tren (khong phai "thay 5 noi"). `.env.example` KHONG chua chuoi `3.11.0` (beam dem 7 la gon; `.env.example` chi la file can sua drift RPM).
- `scripts/check_version_sync.py` (da doc) enforce: pyproject (SSOT), README badge dau, CLAUDE "Current version", `config.py` co chuoi `"X.Y.Z"`, tests khong literal version, dist metadata. KHONG check CHANGELOG, KHONG check `.env.example`. Plan tu mau thuan nho: `A7` liet ke 6 muc, rollback `A9` noi "tra 3.11.0 o dung 5 noi" (O4) - can 1 checklist release duy nhat.
- **Khuyen nghi (breaking R4): giu 3.12.0, KHONG 4.0.0**, nhung bat buoc ghi `BREAKING/Migration` ro trong CHANGELOG + README. Ly do: breaking chi voi caller truc tiep `DNSECompany/DNSEFinance` (stub dang tra rong, khong dung duoc); facade `Company/Finance` khong vo; hanh vi moi la honest-fail + huong dan provider thay the. Chon 4.0.0 chi khi Owner muon strict semver tuyet doi.

## Findings / Reservations (doc lap)

- **O1 (W5, blocker implement):** plan ghi "await handler" (`A4 W5`) nhung handler hien ho tro ca sync va async (`websocket.py:534-536`). `MessageDispatcher._consume()` phai giu `result = handler(...); if asyncio.iscoroutine(result): await result`. Neu chi `await` se vo handler dong bo.
- **O2 (R2 nho):** `.env.example:54` = 500 trong khi default 300 (`config.py:27`) + `async_client` dang hieu sai don vi. Sua cung R2 va ghi ro la RPM.
- **O3 (R4/release):** migration note phai co o CHANGELOG + README (caller truc tiep DNSECompany/DNSEFinance se nhan `NotImplementedError` thay vi empty DF). Owner chot 3.12.0 vs 4.0.0 truoc publish.
- **O4 (plan consistency):** rollback `A9` "5 noi" mau thuan voi `A7` (6 muc) va thuc te check_version_sync. Can 1 checklist release duy nhat (pyproject, README, CLAUDE, config.REQUIREMENTS, config.NOTICES, CHANGELOG muc moi, dist metadata verify; .env.example la drift RPM, khong phai version string).
- **Dong tinh beam (doc lap xac nhan):** R1/R8 (lazy session + `getattr(self, "_session", None)` cho `__new__`), R3 (fake WS phai raise `ConnectionClosed` sau close de W2/W3 di qua reconnect), R4 (stop dispatcher cu truoc khi tao moi o reconnect/connect), R9 (timing tolerance rong/fake clock). Can dua vao brief coder/test.

## Ket luan
Huong plan dung, bang chung file:line khop code hien tai, backward-compat duoc giu co chu dich. **AGREE with reservations O1-O4** (O1 bat buoc khi implement; O3/O4 chot truoc release; O2 nho nhung nen sua cung R2).
