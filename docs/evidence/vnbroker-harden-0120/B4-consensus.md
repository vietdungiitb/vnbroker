# B4 Consensus — VNBROKER-HARDEN-0120

- **Coordinator:** `opencode-go/muse-ember-1.1-free`
- **Planner:** `opencode/subq-savant-1.4-free#max`
- **Coder:** `opencode-go/subq-savant-1.4-free#max`
- **B3:** `opencode-go/beam-contributor#max` AGREE+reservation R1-R10 (`B3-beam.md`, 640c227) · `opencode/iceman-free` (none-available) AGREE+reservation O1-O4 (`B3-iceman-oc.md`, dcf261c) — **0 blocker + 0 major** trên plan @ad40fe9. (hy4 chết quota giữa vòng, iceman-oc thay ghế.)
- **Plan object:** `docs/PLAN_VNBROKER_HARDEN_0120.md` @ad40fe9.

## Quyết định: PASS vào B6 (không waiver)

## Ràng buộc kèm theo cho coder

1. **Dispatcher giữ ngữ nghĩa await-nếu-coroutine** (iceman O1): handler sync chạy trực tiếp, handler async mới await — không biến mọi handler thành async bắt buộc.
2. **Fake WS phải giả lập được `ConnectionClosed`** (beam reservation): test W2/W3 dùng fake transport đóng kết nối chủ động để đi qua nhánh reconnect thật của reader loop.
3. **Version bump đúng tập do `check_version_sync.py` enforce** (iceman: 5 chỗ token version ở 4 file — `pyproject.toml`, `README.md`, `CLAUDE.md`, `vnbroker/config.py` — cộng thêm mục CHANGELOG 3.12.0; không sửa các match lịch sử "3.11.0" khác trong 26 kết quả grep).
4. **R4 breaking ghi rõ:** stub `DNSECompany`/`DNSEFinance` chuyển sang `NotImplementedError` kèm migration note trong CHANGELOG/docstring (caller trực tiếp sẽ nhận lỗi mới thay vì DataFrame rỗng lặng; facade fallback không đổi). Giữ version đích **3.12.0** theo khuyến nghị iceman-oc — quyết định semver cuối chốt lại ở cổng phát hành cùng Owner.
5. **`.env.example` RPM drift** (300 vs 500): sửa cùng chỗ trong slice này khi chạm R2.
6. **Cổng phát hành dừng:** slice chỉ build + `check_dist_contents` + `check_version_sync` trong máy; **không publish PyPI** — bước publish chờ Owner chuyển repo sang public rồi mới tiếp tục (coordinator báo Owner trước khi publish).

## Cổng tiếp theo

- B6 coder như trên trong worktree vnbroker (tạo `.venv` riêng trong worktree để chạy suite; không dùng chung venv của checkout chính; chỉ test offline/fake transport — repo nối tài khoản thật, không gọi giao dịch).
- B8: 2 auditor độc lập (khác coordinator/planner/coder) tự chạy suite + mutation các điểm W; 0 blocker + 0 major mới merge vào `main` của vnbroker, rồi mới tính bước phát hành (chờ Owner public).
