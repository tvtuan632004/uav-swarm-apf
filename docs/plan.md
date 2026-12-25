# Kế hoạch code và thực nghiệm (bản 2.2): Claude + Codex

Cập nhật 23/12/2026 (T17): vòng tinh chỉnh 1 (D018) đã xong. Thêm S4 biến thể "closed" (tường
lối vào dài 30 m về mỗi phía ngoài đội hình; cùng seed thì cùng hành lang, điểm xuất phát và
slot), ba cột S4 trong dòng kết quả (qua hành lang / vòng qua đầu tường / không qua), file vòng 2
`configs/tuning/search2.yaml` (vòng **cuối**, seed 116–131 và kiểm định 300–331) và tiêu chí
so với B4 (D020 PROPOSED). Cả hai biến thể S4 đều được báo cáo. Người dùng chạy vòng 2. D019
vẫn dành cho T13h.

Cập nhật 23/12/2026 (T16): runner thực nghiệm (`scripts/run_experiment.py`, chạy tiếp được,
một dòng cho mỗi lượt), bộ sinh các giai đoạn tinh chỉnh cùng ngân sách (`scripts/make_tuning.py`,
D018 PROPOSED) và báo cáo thống kê (`scripts/report_experiment.py`). T16 làm trước T14; T13h dời
ra sau T16 và dùng số quyết định **D019**. Các giai đoạn tinh chỉnh do người dùng chạy (T17).

Cập nhật 23/12/2026 (T15a): baseline B4 (HOCBF-QP, OSQP, D017 PROPOSED) có code và test;
thêm phụ thuộc `osqp`. T13h dời ra sau T15a và dùng số quyết định **D018**.

Cập nhật 23/12/2026: T13c–T13g xong code (Claude viết spec, test và code theo ủy quyền
từng nhiệm vụ; **Codex cần review độc lập**), đã push lên `main` (799f5c4, 881515e, T13g).
D012–D016 vẫn PROPOSED, mặc định chưa đổi; preset "proposed" gom D012–D015. Kiểm tra:
515 test xanh trong `.venv-codex`. Tiếp theo: T13h (push_cap, dùng số quyết định D017).

Cập nhật 11/11/2026: D011 thay D008; repo có remote GitHub. T13b đã có code và 312 test
qua trên Windows, vẫn chờ review độc lập và chạy lại pilot. Các mốc bên dưới là kế hoạch cũ.
File này là nguồn chuẩn cho bảng nhiệm vụ; AGENTS.md trỏ về đây.

## 1. Tình hình hiện tại

- Repo `C:\Setup\UAV`, remote `https://github.com/tvtuan632004/uav-swarm-apf.git`
  (D011). Kiểm tra hiện tại: 312 test xanh, lint và format sạch trên Windows trong
  môi trường `.venv-codex`; `setup.cmd` của người dùng chưa chạy lại cho T13b.
- Xong trong đêm (Claude viết cả spec, test và code, **Codex cần review**):
  T11b (va chạm là kết quả), T05 (YAML, chạy một lệnh, hình, GIF), T11c (controller
  nhanh gấp 6 lần), T12 (7 chỉ số), T06 (baseline B1 Khatib, tái hiện GNRON và kẹt),
  T13 bản nháp (sinh S1–S5 theo seed), và một **pilot** APF so với B1 (168 lượt chạy).
- Đã commit `5b9e67e` (295 test xanh trên Windows).
- Q1 đã quyết: **tâm đội hình di chuyển** (D009). Thử bằng bản nháp cho thấy phải tính hệ số
  gⁿ của T1 theo **slot đích** (D010), nếu không UAV bám slot sẽ đi xuyên vật cản. Với D010:
  S1–S4, a_max = 5, APF không còn va chạm ở S2–S4; thành công S2 83 %, S3 100 %, S4 50 %
  (`docs/pilot-2026-10-11.md` §Tracking). Code và test T13b đã có, chờ pilot và review.

## 2. Vòng làm việc

Mỗi nhiệm vụ đi qua 6 bước. Hai AI **không bao giờ làm cùng lúc** trong thư mục.

| Bước | Ai | Việc |
|---|---|---|
| 1 | Claude | Viết spec `docs/specs/Txx-*.md` và test `tests/test_txx_*.py`; kiểm test bằng bản cài đặt nháp và lỗi gài thử; chép sang máy |
| 2 | Bạn | `git add . && git commit -m "Txx spec+tests"` |
| 3 | Codex | Cài đặt trong môi trường riêng (`.venv-codex`), test xanh, ghi handoff |
| 4 | Bạn | Bấm đúp `scripts\setup.cmd`; thấy `ALL DONE` thì commit |
| 5 | Claude | Review: kéo file về, chạy test, đối chiếu `main.tex`, gài lỗi thử, ghi handoff |
| 6 | Codex → Bạn | Codex sửa theo review; bạn chạy `setup.cmd` và commit |

Khi một bên vừa viết test vừa viết code (đêm nay: T05, T06, T11b, T11c, T12, T13 đều do
Claude), bên kia **review trước khi coi là xong**, và được thêm test mới.

## 3. Bảng nhiệm vụ

Trạng thái: ✅ xong · 🔶 xong code, chờ review chéo · 📝 spec+test sẵn · ⬜ chưa làm · ❓ chờ quyết định.

| Mã | Nhiệm vụ | Spec+test | Code | Review | Xong khi | Trạng thái |
|---|---|---|---|---|---|---|
| T01 | Repo, uv, cấu trúc, setup.cmd | Claude | Claude | Codex | `setup.cmd` ra ALL DONE trên Windows | 🔶 |
| T02 | AGENTS.md, CLAUDE.md, handoff, D007 | Claude | Claude | Codex | Codex nêu lại đúng quy trình | ✅ |
| T03 | Mô phỏng tích phân kép, RK4, bão hòa, log | Claude | Claude | Codex | Năng lượng sai < 1e-6 (đạt 9e-11) | 🔶 |
| T04 | Vật cản cầu, trụ (có nắp): ρ, n̂, clearance | Claude | Claude | Codex | n̂ khớp gradient sai phân | 🔶 |
| T05 | Kịch bản YAML, chạy một lệnh, hình, GIF | Claude | Claude | Codex | `run_scenario.py demo_sphere.yaml` ra npz, png, gif | 🔶 |
| T06 | Baseline B1 Khatib | Claude | Claude | Codex | Tái hiện GNRON (lệch 0,44 m) và kẹt (x = −1,35 m) | 🔶 |
| T07–T11 | APF T1–T4 + reset (`control/apf.py`, `reset.py`) | Claude (test) | Codex | Claude | Gradient, PSD 10.000 trạng thái, vᵀf = 0, V không tăng | ✅ |
| T11b | Va chạm là kết quả (D005), metrics an toàn | Claude | Claude | Codex | Hoán đổi với a_max = 5 chạy hết, báo va chạm | 🔶 |
| T11c | Controller thưa (chỉ cặp đang tác động) | Claude | Claude | Codex | N=50, M=20 ≤ 1 ms (đạt 0,38–0,44 ms) | 🔶 |
| T12 | 7 chỉ số đánh giá | Claude | Claude | Codex | Khớp tính tay | 🔶 |
| T13 | Sinh S1–S5 theo seed (bản nháp v0) | Claude | Claude | Codex | Cùng seed cùng kịch bản; mỗi S có đúng khuyết tật | 🔶 ❓ tham số |
| **T13b** | **Tâm đội hình di chuyển (D009) + T1 theo slot đích (D010)** | Claude | Codex | Claude | 17 test xanh; pilot S1–S4 APF a_max = 5 không va chạm | 🔶 code/test xanh, chờ pilot + review |
| T13c | Damping vật cản theo v khi bám tâm, kết quả 3 loại (D012) | Claude | Claude | Codex | Lực đẩy ròng không hướng vào vật cản; success/collision/timeout | 🔶 799f5c4, chờ Codex review |
| T13d | Biên an toàn khi tâm di chuyển (PROPOSED), chẩn đoán kẹt | Claude | Claude | Codex | Đồng nhất thức dW/dt khớp số; 22 agent kẹt là cực tiểu thật | 🔶 799f5c4, chờ Codex review |
| T13e | goal_cap (D013), gyro khung tuyệt đối (D014), biên √W | Claude | Claude | Codex | Biên không bị vượt trên 3000 trạng thái | 🔶 799f5c4, chờ Codex review |
| T13f | attraction_cap (D015), biên năng lượng tuyến tính, rào thoát minimax | Claude | Claude | Codex | Hessian đúng; biên tốc độ không bị vượt | 🔶 881515e, chờ Codex review |
| T13g | Preset "proposed", hình học S3/S4 ngẫu nhiên (D016), cột arrived_fraction | Claude | Claude | Codex | Tắt = không đổi bit-for-bit; pilot 48 lượt có báo cáo | 🔶 chờ Codex review |
| T15a | Baseline B4: HOCBF-QP tập trung (OSQP), tùy chọn braking và k_p (D017) | Claude | Claude | Codex | Hàng ràng buộc khớp sai phân; không va chạm khi đối đầu; pilot 76 lượt | 🔶 chờ Codex review |
| T16 | Runner thực nghiệm (YAML, chạy tiếp, lưu config, hash, commit), sinh giai đoạn tinh chỉnh cùng ngân sách (D018), báo cáo Wilson/McNemar/Holm/bootstrap | Claude | Claude | Codex | Dòng giống pilot; ngắt rồi chạy tiếp ra cùng kết quả; thử 48 lượt khớp | 🔶 chờ Codex review |
| T13h | push_cap và điều kiện an toàn khi bão hòa (sau T16) | Claude | Claude | Codex | Điều kiện có chứng minh; pilot 128 lượt | ⬜ đã có prompt, dùng D019 |
| T14 | Baseline B2 Olfati-Saber (D023), `search-b2.yaml` | Claude | Claude (người dùng cho phép) | Codex | Tái hiện lưới α như bài gốc; 6 lượt tham chiếu khớp | 🔶 tinh chỉnh xong (b2-28, D024), chờ Codex review |
| T15 | B3 (Hessian đầy đủ), B5 (ORCA); B4 đã tách thành T15a | Claude | Codex | Claude | Cả hai chạy trên S1–S5 không lỗi | ⬜ |
| T17 | S4 "closed", cột S4 qua/vòng/không qua, `search2.yaml` (vòng tinh chỉnh 2, cuối; D020); người dùng chạy vòng 1 (xong) và vòng 2, chọn cấu hình cuối | Claude | Claude (code); người dùng chạy | Codex | Thử 48 lượt khớp; `configs/final.yaml` sau vòng 2 | 🔶 code xong, chờ vòng 2 và Codex review |
| T18 | Thực nghiệm chính, ablation A1–A4, quét a_max (D006) | Claude | Codex chạy | Claude | Bảng kết quả CI 95% | ✅ lượt chạy chính xong 25/12 ở c7b4e17 (16000 lượt, D025) |
| T19 | Cập nhật cuối 5 tệp `main-*.yaml`: thêm apf-13-cap, b2-28 và 2 ablation của apf-13-cap (D024) | Claude | Claude (người dùng cho phép) | Codex | 16000 lượt dự kiến, 7 mã băm; chạy thử 160 lượt seed 33 | ✅ đã chạy ở c7b4e17 (D025) |
| T20 | Bảng và hình cho bài báo từ kết quả chính (`scripts/make_paper_results.py`, D025) | Claude | Claude (người dùng cho phép) | Codex | Số nghiệm thu khớp; chạy lại ra `.tex` giống từng byte | 🔶 chờ Codex review |
| T21 | Bản nháp đầy đủ đầu tiên cho ICUAS 2027 trong tệp mới `paper/icuas2027.tex` (IEEEtran conference, ≤ 4300 từ thân bài); `scripts/paper_margins.py`, `scripts/check_latex.py`; `main.tex` không đổi | Claude | Claude (người dùng cho phép) | Codex, rồi các tác giả | `check_latex.py` OK; mọi số có nguồn trong spec §6; test và ruff xanh | 🔶 chờ Codex review và tác giả (biên dịch LaTeX chưa thử) |
| T22 | Sửa lần 1 bản nháp ICUAS: nhiễu deadlock của CBF-QP, C1 "should", khoảng cách giao cắt ρ_c và số lượt (D026), đo thời gian bộ điều khiển (`scripts/bench_methods.py`, D026), ký hiệu, tách phương trình (5), S3 trước S4 trong Table main | Claude | Claude (người dùng cho phép) | Codex, rồi các tác giả | `check_latex.py` OK, thân bài ≤ 4500 từ; test và ruff xanh | 🔶 chờ Codex review |
| T23 | Đo lại thời gian bộ điều khiển trong các lượt vòng kín (S1-medium, N = 5–40, seed phát triển 0–4; `scripts/bench_methods.py`, D026); rút lại bảng đo vòng hở của T22; viết lại đoạn "Controller time"; `make_paper_results.py` mặc định không mô phỏng | Claude | Claude (người dùng cho phép) | Codex | Kiểm tra đồng nhất OK; test, ruff, `check_latex.py` xanh | 🔶 chờ Codex review |
| T24 | ROS 2 + PX4 SITL (sau khi cài Ubuntu; trước đây ghi là T20, T22, rồi T23) | Claude | Codex | Claude | 5 UAV qua S1 trong Gazebo | ⬜ |

## 4. Lịch (tới mốc 31/1/2027) — đang đi trước khoảng 1,5 tuần

| Tuần | Ngày | Việc | Mốc kiểm tra |
|---|---|---|---|
| 1 | 12–18/10 | Quyết Q1–Q4; Codex review đêm 11/10; T13b nếu chọn Q1(a); chốt tham số T13 | Pilot với a_max = 5 không còn va chạm hàng loạt |
| 2–3 | 19/10–1/11 | T14 (B2), T15 phần B3 | |
| 4–5 | 2–15/11 | T15 phần B4, B5 | Đủ 5 baseline |
| 6 | 16–22/11 | T16 (Monte Carlo) | 500 lượt tái lập |
| 7–8 | 23/11–6/12 | T17 (tinh chỉnh: vòng 1 xong, vòng 2 là vòng cuối) | `configs/final.yaml` |
| 9–11 | 7–27/12 | T18 (thực nghiệm, ablation, quét a_max) | Bảng kết quả + CI 95% |
| 12–13 | 28/12–10/1 | T21 (bản nháp ICUAS 2027, `paper/icuas2027.tex`) | Bài biên dịch được, ≤ 8 trang |
| 14–16 | 11–31/1 | Vùng đệm, sửa theo góp ý thầy; mốc quyết định 31/1 | |
| sau 1/2 | | T24 PX4 trên Ubuntu dual-boot | |

Nếu trễ: cắt B5 trước, rồi thu hẹp ablation. Mốc 31/1 như đề cương.

## 5. Quyết định đã chốt (`docs/decisions.md`)

- **D004** Bão hòa theo chuẩn (norm) mỗi UAV.
- **D005** Va chạm là kết quả: controller kẹp ρ và r − d_min ở 1 mm; metrics ghi nhận.
- **D006** Hai chế độ bão hòa + quét a_max ∈ {2, 5, 10, ∞}.
- **D007** Luân phiên; Codex dùng `.venv-codex`, `.pytest_tmp/codex`.
- **D008** Quyết định cũ không dùng GitHub; đã được D011 thay thế.
- **D009** Tâm đội hình đi theo quỹ đạo tham chiếu minimum-jerk (1,5 m/s; 0,5 m/s²), luật
  Remark 2; S5 giữ slot cố định; B1 dùng cùng quỹ đạo.
- **D010** Khi tâm di chuyển, hệ số gⁿ của T1 đo tới slot đích; lực hút bám slot di chuyển.
  Cần sửa Remark 2 trong bài (đề xuất câu chữ: `docs/paper-notes.md`).
- **D011** Repo GitHub công khai `tvtuan632004/uav-swarm-apf`; agent chỉ commit/push khi
  người dùng yêu cầu tường minh.

## 6. Câu hỏi còn mở

1. ~~Q1~~ đã quyết (D009 + D010). ~~Q2~~: với tâm di chuyển, tốc độ ≤ 7 m/s, dt = 0,01 s đủ
   (riêng S5 hai nhóm vẫn cần xem lại).
2. **Q3 — B1 đẩy cặp theo r (cổ điển) hay r − d_min.**
3. **Q4 — tham số T13** (mật độ rừng, hành lang, L = 20 m).
4. **Q5 (mới) — S1 rừng và S3 chữ U**: cả hai phương pháp đều kém (UAV kẹt sau cây, 10–25
   lần reset). Chờ tinh chỉnh (T17) hay cần quy tắc thoát mạnh hơn — nên hỏi thầy.
5. **Q6 (mới) — sửa Remark 2 trong `main.tex`** theo D010 (bản đề xuất trong `docs/paper-notes.md`).

## 7. Việc của bạn

1. Bấm `scripts\setup.cmd` để xác nhận T13b trên môi trường người dùng (mong đợi 312 test qua).
2. Giao Claude review T13b; chạy lại pilot và xử lý tiêu chí va chạm S1 trước khi coi là xong.
3. Trả lời Q3–Q6 khi tiện.

## 8. Mẫu prompt cho Codex (lưu từ kế hoạch cũ)

Mở đầu chung:
```
Read AGENTS.md (especially section 5), docs/plan.md, the newest entry in
docs/handoff.md and the spec named below. Set UV_PROJECT_ENVIRONMENT=.venv-codex and
PYTEST_DEBUG_TEMPROOT=.pytest_tmp/codex before any uv or pytest command.
```

Review công việc đêm 11/10 của Claude (làm việc này trước):
```
Claude wrote spec, tests AND code for T05, T06 (B1), T11b, T11c, T12 and T13 overnight.
Review each against its spec in docs/specs/ (T05-scenarios-yaml, T06-b1-khatib,
T11b-contact, T11c-speed, T12-metrics, T13-scenarios) and paper/main.tex. Check the
Khatib FIRAS form against the original paper. You may ADD tests in new files
tests/test_*_codex.py, never edit existing ones. Findings as blocking / should fix /
nit with file:line, a verdict per task, then a handoff entry.
```

Cài đặt T13b:
```
Implement docs/specs/T13b-tracking.md exactly (D009, D010 in docs/decisions.md).
Do not edit anything under tests/. If a test looks wrong, stop and explain in
docs/handoff.md. Done means: uv run pytest -q shows 0 failed and 0 skipped, ruff clean,
and `uv run python scripts/pilot.py --seeds 3 --n 5 10` table pasted into the handoff.
```

Cài đặt việc khác (bước 3) và sửa theo review (bước 6): như bản 2 — `Implement docs/specs/<Txx>.md
exactly …` / `Fix every "blocking" and "should fix" item …`; xong = 0 failed, 0 skipped,
ruff sạch, có mục handoff.

## 9. Bài học

1. Hai AI cùng ghi một thư mục thì ghi đè lẫn nhau → luân phiên + git.
2. Sandbox của Codex làm hỏng `.venv` và thư mục tạm của bạn → D007, `setup.cmd` tự sửa.
3. Test của việc chưa làm phải tự bỏ qua (`importorskip`); xong = 0 failed, 0 skipped.
4. Kiểm công thức chưa đủ: phải chạy ca xấu nhất. Pilot cho thấy tham số trong bài
   (a_max, slot đứng yên ở xa) làm định lý không áp dụng được ở quy mô thật.
