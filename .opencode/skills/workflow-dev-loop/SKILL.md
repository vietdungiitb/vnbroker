---
name: workflow-dev-loop
description: >
  Vòng kín chuẩn cho mọi nhiệm vụ code của vnbroker: đo lường thật -> kế hoạch
  Given-When-Then -> audit độc lập -> đồng thuận -> claim -> code TDD fail-before ->
  gates 1 lệnh -> re-audit -> đóng. Kèm lớp điều phối (coordinator overlay) cho
  Mode A nhiều worker. Nạp bằng quy ước văn bản; SSOT là CLAUDE.md + docs/AGENT_PROTOCOL.md.
---

# workflow-dev-loop — Vòng kín chuẩn (vnbroker)

> **SSOT của repo:** `CLAUDE.md` + `docs/AGENT_PROTOCOL.md` (+ `docs/CLAIMS.md` cho trạng thái claim).
> Skill này chỉ là vòng lặp thao tác; chỗ nào lệch với SSOT thì **SSOT thắng**.
> Thuật ngữ Mode A / Mode B, cổng, deny-list: `docs/AGENT_PROTOCOL.md:§3-§5`.

## 0. Kích hoạt mặc định

Mọi nhiệm vụ chạm code (thêm tính năng, sửa lỗi, refactor, test, audit có sửa, mở PR —
solo hay song song) **chạy 9 bước khép kín** dưới đây.

## 1. Chi tiết 9 bước

### Bước 1 — Thu thập & đo lường thật

- `git status --short` + `git branch --show-current`; đọc `docs/CLAIMS.md`: file định chạm
  có ai giữ `in-progress` không.
- Nạp skill `project-lessons` (`.opencode/skills/project-lessons/SKILL.md`) **trước khi**
  lập plan / khai claim; plan PHẢI có dòng `Lessons áp dụng: [...]`.
- Base/integration = `main` (`origin/main`); `dev` đứng yên v3.6.0, không dùng làm base
  (`docs/AGENT_PROTOCOL.md:73-86`).
- Mọi số kèm lệnh tái hiện; chưa đo được ghi `CHƯA ĐO` / `CHƯA CHẠY` + lý do (L-E01, L-E07).

### Bước 2 — Kế hoạch

- AC viết TRƯỚC dòng code đầu, dạng Given/When/Then + lệnh tái hiện; mỗi AC phải có cơ chế
  tồn tại thật trong nguồn sự thật (L-P06: AC không thi hành được thì đổi AC, đừng bịa code).
- SCOPE = bảng file full-path từ gốc repo + Non-goals + LIMIT số vòng; tôn trọng ngân sách
  800 dòng/file (`CLAUDE.md:27`).
- Chạm tiền thật (`vnbroker/broker/**`, write, token, order) → luôn nạp `docs/LESSONS/broker-risk.md`.

### Bước 3 — Audit kế hoạch độc lập

- Auditor/model khác, **chỉ đọc**. Verdict: `PASS` | `AGREE` (+reservation) |
  `NEED_REVISION` (objection đánh số) | `REJECT`.
- Chưa `PASS`/`AGREE` → không được code.

### Bước 4 — Đồng thuận

- `NEED_REVISION` → sửa plan → audit lại, tối đa 3 vòng. Quá → ghi `blocker` + partial state, dừng.

### Bước 5 — Claim + cách ly

- Append 1 hàng vào `docs/CLAIMS.md` TRƯỚC dòng code đầu. Mode A: kiểm tập file rời nhau
  bằng script, không bằng mắt (`docs/CLAIMS.md:79-85`):
  `node "$SKILL/scripts/check-overlap.cjs" --file docs/CLAIMS.md` — exit 0 mới dispatch.
- Nhánh `feat/<ten>` từ `origin/main`; không commit thẳng `main` (`docs/AGENT_PROTOCOL.md:73-78`).
- Tôn trọng deny-list (`docs/AGENT_PROTOCOL.md:101-110`).

### Bước 6 — Code TDD

- Fail-before: test mới ĐỎ trên code cũ (gọi code thật + input gây lỗi thật) rồi mới XANH (L-E06).
- Không code ngoài SCOPE. Không `print(`, không log secret; offline fallback ghi rõ để CI chạy gate thật
  (`CLAUDE.md:305-314`).

### Bước 7 — Gates

- 1 lệnh: `pwsh -File scripts/check_all.ps1` (`-Quick` bỏ pytest-full; `-SelfTest` chứng minh
  script FAIL khi gate đỏ). Exit 0 sạch · 1 gate đỏ thật · 2 không chạy được (= `CHƯA CHẠY`,
  không phải xanh) — `docs/AGENT_PROTOCOL.md:23-48`.
- `mypy --strict` là NO-OP, **không ghi "strict PASS"**; gate thật là `mypy-baseline`
  (`docs/AGENT_PROTOCOL.md:68-69`).

### Bước 8 — Re-audit độc lập

- Auditor read-only trên revision mới nhất, tự đo lại mọi số (L-P05: agent báo AC đạt là
  bằng chứng yếu nhất — lỗi nặng nhất thường nằm ngoài AC).
- Cổng ra: 0 blocker + 0 major. Chưa đạt → về B6, tối đa 3 vòng.

### Bước 9 — Đóng

- Báo cáo phân biệt 3 trạng thái `PASS` / `CHƯA CHẠY` (+lý do) / `KNOWN-RED`
  (`docs/AGENT_PROTOCOL.md:133-140`); số ghi kèm nơi đo + commit (L-P01, L-E07).
- Entry `CHANGELOG.md` do coordinator giữ — worker không tự sửa deny-list, ghi đề xuất vào báo cáo.
- Đóng claim, dọn worktree (gỡ junction `.venv` bằng `rmdir` không `/s` TRƯỚC khi xoá cây — L-P02).
- **Không merge vào `main`** — mỗi merge cần tag `vX.Y.Z` của Owner (`CLAUDE.md:370-375`).
  Cấm `--no-verify`.

## 2. Lớp điều phối — Coordinator overlay (chỉ khi có subagents)

Khi session dispatch ≥1 subagent, session chính chuyển sang vai **coordinator** và từ đó
**không trực tiếp code / audit / lập plan chi tiết** — giữ 5 việc: chia lát, brief, hợp nhất,
verify độc lập, đóng wave.

### 2.1 Chia workstreams (Mode A)

- Song song chỉ khi tập file các worker **rời nhau tuyệt đối** — kiểm bằng script ở B5,
  không bằng mắt (`docs/AGENT_PROTOCOL.md:88-99`). Ngược lại chạy Mode B tuần tự.
- File barrel/export/`__init__.py` phải có chủ rõ trong bảng phân công (L-P04).

### 2.2 Brief-hợp-đồng cho mỗi worker

Mỗi brief ghi đủ: goal · SCOPE (file full-path) · AC Given/When/Then + lệnh tái hiện ·
report-format (`PASS`/`CHƯA CHẠY` + exit code + sha) · LIMIT vòng chạy · rollback/partial-state.
Worker báo "xong" = báo cáo đúng format; không tin khẳng định suông (L-P05).

### 2.3 Thay thế khi rate-limit / stall

Giữ hiện trạng (commit + push partial, note phần dở) → đổi model, tối đa 3 lần.
Quá → ghi `blocker` + partial, dừng, trả Owner.

### 2.4 Quyết định lớn — coordinator-only

Đổi base, đổi AC, chạm deny-list, mở wave/backlog mới, merge/tag/release: **không worker
nào tự quyết**; vượt quyền coordinator → xin Owner bằng văn bản.

### 2.5 Checklist đóng wave

Gates đủ exit code · claim `done` · entry `CHANGELOG.md` · worktree đã dọn (L-P02) ·
không merge khi còn `CHƯA CHẠY` chưa được chấp nhận.

### 2.6 Ngoại lệ media-input

Khi subagent không đọc được hình-ảnh (screenshot, diagram, log ảnh), coordinator đọc/phân tích
thay và trích kết quả dạng text vào brief — worker tiếp tục trên text, không tự đoán nội dung ảnh.
