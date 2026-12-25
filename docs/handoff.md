# Nhật ký bàn giao

Mục mới nhất nằm trên cùng. Mỗi agent thêm một mục trước khi kết thúc phiên
(theo mẫu trong AGENTS.md §5).

## 2026-12-25 · T23 · Claude → Codex (review), các tác giả
- Đã làm (người dùng cho phép Claude sửa script, test, tài liệu và một đoạn của bài trong nhiệm
  vụ này). Bắt đầu từ main ở 9ac1c2c.
  - Lý do: bảng đo vòng hở của T22 không công bằng với CBF-QP.
    - Ở các trạng thái ngẫu nhiên, OSQP chạm giới hạn lặp trong 17–25% số lần gọi. Điều này
      không bao giờ xảy ra trong các lượt chính ở S1.
    - Nhảy giữa các trạng thái không liên quan làm hỏng warm start của OSQP.
    - Bảng cũ bị rút lại và D026 ghi rõ lý do.
  - `scripts/bench_methods.py` (viết lại):
    - Mỗi lượt chạy chính là `runner.simulate_job`. Chỉ `runner.simulate` được thay tạm bằng
      một hàm bọc; hàm này đưa vào `simulate` một proxy đo từng lần gọi bộ điều khiển cho cả đàn
      (`perf_counter_ns`). Vì vậy bộ điều khiển, reset, luật dừng và metric giống hệt thực
      nghiệm. `simulate` gốc được trả lại cả khi có lỗi.
    - 4 phương pháp đã chốt (kiểm tra mã băm). S1-medium, wedge, a_max 5, N = 5, 10, 20, 40,
      seed phát triển 0–4 (seed ≥ 1000 bị từ chối): 80 lượt, một luồng.
    - Bỏ 100 lần gọi đầu mỗi lượt. In outcome, số lần gọi, trung vị, p95, p99 và số lần
      solver lỗi, cho từng lượt và gộp theo (phương pháp, N).
    - Kiểm tra đồng nhất: một lượt mỗi phương pháp (N = 5, seed 0) được chạy lại không đo; hai
      dòng phải giống nhau ở mọi trường, trừ `wall_s` và `call_ms_swarm`.
    - Đã xoá toàn bộ mã trạng thái ngẫu nhiên và các test của nó.
  - `scripts/make_paper_results.py`:
    - Mặc định không mô phỏng nữa; hình trajectories chỉ được mô phỏng lại khi có
      `--trajectories`. Cờ `--skip-trajectories` đã bỏ.
    - Tôi không chạy script này trong T23; `paper/tables` và `paper/figures` không đổi.
  - `paper/icuas2027.tex`: chỉ viết lại đoạn "Controller time".
    - Đoạn mới dùng số đo vòng kín và giữ các giới hạn: Python so với OSQP viết bằng C; QP tập
      trung trên mọi cặp; QP phân tán sẽ rẻ hơn.
    - Đã bỏ số 91 ms và câu về việc OSQP không hội tụ.
    - Độ dài: 69 từ nếu mỗi số thập phân tính là một từ. Bộ đếm của `check_latex.py` cho 76, vì
      nó tách "0.29" thành hai từ.
    - Không câu nào khác phụ thuộc vào đoạn này. Câu "cheap to evaluate" ở tóm tắt nói về APF
      nói chung, nên giữ nguyên.
  - D026: thay bảng thời gian (trung vị / p95 / p99), ghi lý do rút lại bản đầu và các số đã làm
    tròn dùng trong bài.
  - Spec T21 §6: dòng T23-1 thay cho T22-4 và T22-5. Spec có thêm mục T23 (T22.3 ghi "withdrawn").
    Spec T20 có thêm một dòng về cờ `--trajectories`.
  - `plan.md`: T23 là việc này; ROS 2 + PX4 đổi thành T24.
  - Test:
    - `tests/test_t22_icuas_revision.py`: các test vòng hở được thay bằng 13 test cho script mới
      và một test cho đoạn "Controller time".
    - `tests/test_t20_paper_results.py`: bỏ `--skip-trajectories`; thêm test rằng mặc định không
      gọi `trajectory_panels` còn `--trajectories` gọi đúng một lần.
- Kết quả đo:
  - Thời gian: 23:25–23:37 ngày 25/12/2026. Tải CPU 3–7% ngay trước khi đo.
  - Máy: i9-14900K, Windows 11, CPython 3.12.14, NumPy 2.5.3, SciPy 1.18.1, OSQP 1.1.3.
  - Trung vị / p95 (ms), gộp 5 lượt, theo N = 5 / 10 / 20 / 40:
    - Proposed: 0,290/0,416; 0,296/0,433; 0,305/0,441; 0,376/0,544.
    - CBF-QP: 0,282/0,436; 0,375/0,562; 0,655/1,052; 1,781/3,217. Không lần nào solver lỗi.
    - Flocking: 0,152/0,231 đến 0,565/0,775.
    - Khatib: 0,080/0,150 đến 0,220/0,329.
  - Kiểm tra đồng nhất: OK cho cả 4 phương pháp.
  - Mỗi ô có 52745–123749 lần gọi được đo.
  - Outcome (seed phát triển, không phải kết quả của bài):
    - Proposed có 2 lượt timeout (N = 5 seed 4, N = 40 seed 1).
    - Khatib có 1, 1, 2 và 4 lượt va chạm ở N = 5, 10, 20, 40.
    - Còn lại đều thành công.
  - JSON và log nằm trong `results/bench/` (git bỏ qua, không commit).
- So với số tham khảo của người dùng (máy chậm hơn): cùng một kiểu.
  - Proposed gần như không đổi theo N.
  - CBF-QP ở N = 40 tốn khoảng 6 lần mức ở N = 5 (máy tôi 6,3, máy người dùng 5,6).
  - Cả hai máy đều không có lần nào solver lỗi.
  - Máy tôi nhanh hơn 1,4–1,8 lần với Proposed và 2,1–2,5 lần với CBF-QP.
  - Khác biệt về mức độ: ở máy tôi CBF-QP rẻ hơn tương đối.
    - Tỉ số CBF-QP/Proposed là 0,97; 1,27; 2,15; 4,7, so với 1,6; 1,6; 3,2; 5,7 ở máy người
      dùng. Ở N = 5 hai phương pháp ngang nhau trên máy tôi.
    - Tôi chưa tìm ra nguyên nhân. CPU, hệ điều hành và phiên bản thư viện có thể khác, nhưng
      tôi chưa kiểm chứng.
    - Đoạn trong bài chỉ dùng số của máy tôi.
- Tests: 883/883 xanh (`uv run --no-sync pytest -q`, `UV_PROJECT_ENVIRONMENT=.venv-codex`).
  `ruff check .` và `ruff format --check .` sạch. `check_latex.py paper/icuas2027.tex`: OK
  (tóm tắt 179, thân bài 4413).
- Vấn đề mở:
  - Codex review T23 (cùng T20–T22).
  - Tác giả xem đoạn "Controller time".
  - `results/bench/bench_methods.json` của bản T22 vẫn còn trên máy (git bỏ qua); có thể xoá.
- Tiếp theo: Codex review; tác giả biên dịch LaTeX và đọc bản nháp.

## 2026-12-25 · T22 · Claude → Codex (review), các tác giả
- Đã làm (người dùng cho phép Claude viết spec, sửa bài, script và test trong nhiệm vụ này):
  - Thêm mục T22 vào cuối `docs/specs/T21-icuas-draft.md` trước khi sửa bài. Bảng số ở §6
    được cập nhật: sửa các dòng A1, I1, P1 và thêm các dòng T22-1 đến T22-5.
  - Mười mục sửa trong `paper/icuas2027.tex`:
    1. CBF-QP: mô tả nhiễu phá deadlock trong đầu vào danh nghĩa (`hocbf.py`, hàm `nominal`):
       cộng thêm đầu vào quay 90° sang trái, trọng số 2,882 khi đứng yên (đã tinh chỉnh
       trong [0, 3]), giảm theo exp(−(‖v‖/0,3 m/s)²) (thang tốc độ không tinh chỉnh). Nhắc lại
       ở đoạn S4 mở, với câu "chúng tôi không đo nó góp bao nhiêu vào các lượt đi vòng".
    2. Đổi "must" thành "should" ở tóm tắt và C1. Câu chữ nay là "lập luận năng lượng của
       chúng tôi không còn áp dụng được", không còn "không tồn tại cận". Thêm "without
       retuning" cạnh mọi chỗ trích 95/100 và 100/100.
    3. Thêm đoạn "Size of the effect": ρ_c = 0,4677 m. Phần Results có số lượt: 88/100
       (descriptive, post hoc). Xem mục chênh lệch bên dưới.
    4. Đo thời gian bộ điều khiển bằng `scripts/bench_methods.py`; kết quả ghi trong D026 và
       đưa vào bài thành một đoạn ngắn kèm các giới hạn.
    5. Ký hiệu, mỗi ký hiệu một nghĩa:
       - bề rộng đội hình W → B; β → κ trong chứng minh MĐ 2;
       - bỏ vectơ đơn vị a đậm (viết thẳng x xᵀ/‖x‖²);
       - G vô hướng → Γ; z → ζ; vectơ t trong chứng minh → y;
       - s (tốc độ) → ν; s (smoothstep) → λ; biến tích phân → t′;
       - e_z → ẑ; x̂ (hướng cặp) → r̂; bỏ Δt (Δ chỉ còn là cú hích của reset);
       - bỏ chữ "β-agents".
    6. Tách phương trình (5) thành hai dòng (`gathered`). Table main: S3 đứng trước S4. Chỉ
       đổi thứ tự `CORE_CELLS` trong `make_paper_results.py`; chỉ `paper/tables/main.tex`
       đổi, và chỉ đổi thứ tự dòng.
    7. Thêm câu: mọi phương pháp đều đưa gia tốc tham chiếu vào trước (đã kiểm tra trong
       `khatib.py`, `olfati_saber.py`, `hocbf.py` và T_i của Proposed).
    8. Bỏ câu về code review khỏi phần Limitations (vẫn còn trong D024).
    9. Thêm mục "Code and Data Availability" với một dòng TODO.
    10. Tóm tắt 179 từ, thân bài 4469 từ (giới hạn mới 4500, đã sửa `MAX_BODY` trong
        `check_latex.py`). Không có "outperforms". Các quy tắc D025 giữ nguyên.
  - `scripts/paper_margins.py`:
    - thêm `phi_prime`, `phi_second`, `damping_ratio` và `damping_crossover`, cho hai nghiệm
      ρ_c = 0,467724 m và ρ_c′ = 2,467166 m;
    - thêm `count_below` và tùy chọn `--results DIR` (chỉ đọc `main-core.jsonl`).
  - `scripts/bench_methods.py`:
    - 4 phương pháp với tham số đã chốt (kiểm tra mã băm), dựng giống `runner.simulate_job`;
    - N = 5, 10, 20, 40; S1-medium, seed phát triển 0–4; một luồng;
    - 1 lượt khởi động, rồi 400 lần gọi được đo cho mỗi ô;
    - in CPU và phiên bản các thư viện; JSON ghi vào `results/` (git bỏ qua).
  - D026 trong `decisions.md` ghi số giao cắt, số lượt và bảng thời gian.
  - `plan.md`: T22 là việc này; ROS 2 + PX4 đổi thành T23.
  - `tests/test_t22_icuas_revision.py` có 35 test. Sửa `tests/test_t21_icuas_draft.py` theo
    các thay đổi: giới hạn 4500, ρ_c thuộc tập DERIVED, bỏ cụm "not independent", gọi
    `main([])`.
- Tests: 877/877 xanh. Lệnh: `uv run --no-sync pytest -q`, với `UV_PROJECT_ENVIRONMENT=.venv-codex`.
  `ruff check .` và `ruff format --check .` sạch. `check_latex.py` báo OK.
- Chênh lệch cần người dùng biết:
  - Người dùng ghi 89/100. Tôi tính được 88/100 ở ngưỡng chính xác ρ_c = 0,467724 m (main-core,
    apf-13, S1-medium N10 a5; main-ablation có cùng các dòng này).
    - Một lượt có min_clearance 0,46781 m, nằm ngay trên ngưỡng.
    - Ngưỡng 0,468 m cho 89 lượt; 0,47 m cho 90 lượt.
    - Bài dùng 88 và ghi ngưỡng là 0,4677 m, nên người đọc tính lại sẽ ra đúng 88.
  - Khi tạo lại bảng, `make_paper_results.py` đã chạy lại 2 lượt mô phỏng minh họa (N = 5, seed
    phát triển 32) của hình trajectories. Lẽ ra tôi phải dùng `--skip-trajectories`. Hình ra
    giống từng byte; không có dữ liệu mới nào được ghi.
- Kết quả đo thời gian (23:01 ngày 25/12/2026; tải CPU 2–6% ngay trước khi đo; i9-14900K, Windows 11,
  CPython 3.12.14, NumPy 2.5.3, SciPy 1.18.1, OSQP 1.1.3). Trung vị mỗi lần gọi cho cả đàn:
  - Proposed 0,27–0,37 ms;
  - CBF-QP 0,28–2,35 ms;
  - Flocking ≤ 0,56 ms; Khatib ≤ 0,22 ms.
  - p95 của CBF-QP lên tới 91 ms ở N = 40. Lý do: OSQP không hội tụ trong 68–100 trên 400 lần
    gọi mỗi cỡ đàn. Với các trạng thái đã kiểm tra, trạng thái OSQP là "maximum iterations
    reached" (4000).
  - Các trạng thái mở vòng này khó hơn trạng thái vòng kín: ở S1 lượt chạy chính không có lần
    giải nào thất bại. Bài nói rõ điều đó. Vì Proposed chỉ ở mức dưới 0,4 ms, tôi giữ cụm
    "cheap to evaluate".
- TODO còn mở trong bài:
  1. Tác giả, đơn vị, e-mail.
  2. Chọn tên bài.
  3. Lời cảm ơn, tài trợ.
  4. Công bố sử dụng AI theo IEEE.
  5. Tuyên bố code và dữ liệu (mới).
  6. `TODO(Chang)`.
  7. `TODO(Li)`.
  8. `TODO(Han)`, 4 chỗ.
  9. Biên dịch LaTeX. Người dùng đã thử biên dịch một lần; phương trình (5) nay đã tách, nhưng
     cần biên dịch lại để kiểm tra độ rộng, đặc biệt công thức G_ij nằm trong dòng chữ và bảng
     tham số.
- Điều tôi chưa chắc:
  - Chú thích trong `hocbf.py` gán nhiễu deadlock cho Wang và cộng sự 2017, mục VII. Tôi chưa
    kiểm tra trong bài gốc, nên bài không trích dẫn điều này.
  - Câu về lớp mỏng sát ρ0 (nghiệm thứ hai ρ_c′ ≈ 2,467 m): đúng về toán, nhưng bài không ghi
    số này.
  - Thời gian đo trên các trạng thái mở vòng, quanh quỹ đạo tham chiếu, theo đúng giao thức
    của người dùng; chưa đo trong vòng kín.
  - Thân bài đã 4469/4500 từ, nên lần sửa sau cần chỗ dư.
- Next:
  - Codex review spec mục T22, bài, các script và test.
  - Tác giả biên dịch lại, kiểm tra độ rộng phương trình và bảng, và quyết định có dùng 88
    (khuyến nghị) hay đổi ngưỡng.

## 2026-12-25 · T21 · Claude → Codex (review), các tác giả
- Đã làm (người dùng cho phép Claude viết spec, bài, script và test trong nhiệm vụ này):
  - Viết spec `docs/specs/T21-icuas-draft.md` trước. §6 là bảng "câu → nguồn" cho mọi con
    số trong bài; một test kiểm tra mọi số của bài đều có trong bảng.
  - `paper/icuas2027.tex`: bản nháp đầy đủ đầu tiên, IEEEtran `[conference]`, giả định 8 trang.
    - Tóm tắt 179 từ. Thân bài 4109 từ (giới hạn 4300; không tính công thức, float, chú
      thích, tài liệu tham khảo).
    - Float: `tables/main`, `tables/tests`, `tables/ablation`, `figures/trajectories`,
      `figures/amax`, và một bảng tham số viết trực tiếp trong bài. Số của các bảng amax,
      scale và secondary được viết thành câu.
    - Bốn đóng góp C1–C4. Mệnh đề 1 và 2 có chứng minh ngắn; phạm vi nêu ngay sau mỗi mệnh đề.
    - Ba phương án tên bài nằm trong chú thích đầu tệp.
  - `scripts/paper_margins.py`:
    - Mệnh đề 1 cho S1 N5 với bộ tham số đã chốt (kiểm tra cả hai mã băm). Chỉ sinh kịch bản ở
      seed phát triển 0–99, không mô phỏng, và từ chối seed ≥ 1000.
    - Mệnh đề 2: S, ρ*, ρ** ở a_max 2, 3, 5. Kết quả khớp D019.
  - `scripts/check_latex.py`, thay cho việc biên dịch vì máy không có LaTeX. Script kiểm tra:
    - môi trường và dấu ngoặc cân bằng;
    - mọi `\ref`, `\eqref`, `\label`, `\cite`, `\input` và `\includegraphics` đều trỏ tới thứ
      có thật;
    - số từ của tóm tắt và thân bài;
    - mọi số thập phân và mọi số nguyên ≥ 10 đều có trong tệp nguồn hoặc trong tập DERIVED.
  - `paper/references.bib`:
    - thêm `chang2003gyro`, `sabattini2017gyro`, `smaili2024daf` (arXiv 2410.02903) và
      `stellato2020osqp`;
    - thêm DOI cho các mục đã có và được trích dẫn;
    - mọi siêu dữ liệu lấy từ Crossref hoặc arXiv, có ghi chú nguồn cạnh mỗi mục.
  - `tests/test_t21_icuas_draft.py` có 34 test, gồm cả một đối chứng âm: giảm chấn vật cản
    theo vận tốc tương đối phá vỡ cận tốc độ của Mệnh đề 1.
  - `plan.md`: định nghĩa lại T21 là bản nháp ICUAS.
  - Không sửa `paper/main.tex`, `src/`, config, `paper/tables` hay `paper/figures`. Không mô
    phỏng lượt nào.
- Tests: 842/842 xanh. Lệnh: `uv run --no-sync pytest -q`, với `UV_PROJECT_ENVIRONMENT=.venv-codex`.
  `ruff check .` và `ruff format --check .` sạch. `check_latex.py paper/icuas2027.tex` báo OK.
- TODO còn mở trong bài (tác giả xử lý):
  1. Tên tác giả, đơn vị, e-mail (`\author`).
  2. Chọn một trong ba tên bài.
  3. Lời cảm ơn và nguồn tài trợ.
  4. Công bố sử dụng AI theo yêu cầu của IEEE: tên công cụ, phần nào, mức độ. Chú thích trong
     bài ghi rằng Claude Code và Codex đã viết spec, code, test, script phân tích và bản nháp.
  5. `TODO(Chang)`: câu về Chang và cộng sự 2003 viết khi chưa có tóm tắt, vì Crossref và
     Semantic Scholar đều không có. Cần đọc bài gốc.
  6. `TODO(Li)`: mô tả Li và cộng sự 2024 lấy lại từ `main.tex`, chưa đọc lại bài gốc.
  7. `TODO(Han)`, 4 chỗ: các câu về Han và cộng sự 2025 chỉ dựa vào tóm tắt (PubMed PMID
     40338705, DOI 10.1109/TCYB.2025.3565303).
  8. Chưa biên dịch LaTeX, nên chưa biết:
     - số trang thật;
     - độ rộng bảng tham số và các phương trình dài (`multline`, `aligned`);
     - `IEEEproof` và `\newtheorem{proposition}` có chạy đúng không;
     - BibTeX có cảnh báo gì không, ví dụ với mục `@misc` của arXiv.
- Điều tôi chưa chắc:
  - Mô tả Wang 2017 (CBF) và Olfati-Saber 2006 dựa vào `main.tex` và docstring trong code,
    không đọc lại bài gốc. Câu về Koren 1991 và Ge 2000 cũng vậy.
  - Tham số kịch bản (bán kính, mật độ, kích thước S4, nhiễu vị trí xuất phát) lấy từ
    `GeneratorParams` trong `generate.py`, và tôi coi đó là "config đã chốt". Các tệp
    `main-*.yaml` không ghi lại những số này.
  - Biên của Mệnh đề 1 cho S1 N5 tính trên seed phát triển 0–99, không phải seed chính
    1000–1099. Muốn tính cho seed chính thì người dùng phải cho phép sinh kịch bản (vẫn không
    mô phỏng) ở seed ≥ 1000.
  - Bài viết "the uncapped law had none in 500 runs without saturation" cho main-unsat. Đó là
    apf-13 ở a_max = ∞, trùng với Proposed vì cả hai cap đều tắt.
  - "3 runs, all of Khatib APF" kết thúc ngoài slot thật ra cùng một seed (1044, S2 N10) ở ba
    mức a_max.
  - Đơn vị: μ tính bằng m, k_g bằng m⁻¹s⁻¹, Ω = k_g(1 + μ) với "lengths in metres". Cần
    người đọc lại kiểm tra.
  - Chứng minh Mệnh đề 2, bước (b), dùng cận trị riêng `w^T H_a v̂ ≤ k_a`, và Mệnh đề 1 (ii)
    dùng lập luận Lipschitz địa phương. Tôi đã kiểm tra bằng tay, nhưng nên có người thứ hai
    đọc lại.
  - Câu so sánh với CBF-QP "each term of our law uses only graph neighbours, nearby UAVs and
    nearby obstacles": đúng với từng số hạng, nhưng mỗi UAV vẫn cần biết c(t) và slot của mình.
- Next:
  - Codex review spec, bài, hai script và test theo spec.
  - Tác giả biên dịch trong `paper/` (pdflatex, bibtex, pdflatex ×2), kiểm tra số trang,
    điền các TODO và đọc ba bài Chang, Li, Han trước khi nộp.

## 2026-12-25 · T20 · Claude → Người dùng, Codex (review)
- Lượt chạy chính (D024) đã xong đúng một lần ở `c7b4e17`, trong `C:\Setup\UAV-tuning`: từ
  23:57 ngày 24/12 đến 02:09 ngày 25/12 (2 giờ 12 phút). Có 16000 dòng, cây sạch, 0 dòng lỗi.
- Đã làm (người dùng cho phép Claude viết spec, script và test trong nhiệm vụ này):
  - Viết spec `docs/specs/T20-paper-results.md` trước.
  - `scripts/make_paper_results.py --results DIR --out paper`. Script kiểm tra trước, và nếu có
    gì lệch thì dừng với mã thoát 1, không ghi file nào. Các điều kiện kiểm tra:
    - số dòng 4500/5000/4000/2000/500, mọi dòng là JSON hợp lệ;
    - commit `c7b4e17`, cây sạch;
    - đúng các cặp (config, ô) của tệp YAML đã chốt, mỗi cặp có đủ seed 1000–1099;
    - 13 mã băm đã chốt;
    - không trùng (config, ô, seed) trong một tệp;
    - 1000 dòng có mặt ở hai tệp giống hệt nhau, bỏ qua `experiment`, `wall_s` và
      `call_ms_swarm`;
    - mọi số nghiệm thu của spec §4.
  - Bảng trong `paper/tables/`: `main`, `tests`, `amax`, `scale`, `ablation`, `secondary`.
    Bảng dùng booktabs, `\footnotesize`, không màu. Mỗi ô là thành công/va chạm trên 100 lượt.
  - Hình trong `paper/figures/`: `amax`, `ablation` và `trajectories`. Mỗi hình là PDF vector
    rộng 3,5 in, chữ ≥ 7 pt, font STIX nhúng, màu Okabe–Ito, các phương pháp còn khác nhau
    về marker và kiểu đường. Mỗi hình có một tệp `.tex` chứa float và chú thích.
  - D025 (ACCEPTED): các con số, điều bài báo được và không được khẳng định, và những gì
    phải công bố.
  - `plan.md`: T20 là việc này; viết Results đổi thành T21; ROS 2 + PX4 đổi thành T22.
  - Không sửa `src/`, config hay `paper/main.tex`. Không chạy thực nghiệm nào. Chỉ đọc các
    tệp kết quả.
- Số nghiệm thu: tất cả khớp. Chi tiết trong D025, tóm tắt:
  - phép thử chính 88/100 so với 12/100, cặp lệch 76 và 0, p = 2,6e-23;
  - chi phí S1+S2 373/400 so với 400/400, −6,75 điểm phần trăm, CI 95% [−9,25; −4,25];
  - so sánh D021: 67 so với 12, cặp lệch 58 và 3;
  - tổng ở các ô core, a_max 2 và a_max 3 khớp; ablation và jerk (2,80 so với 4,14, thấp hơn
    ở 95/95 cặp) khớp;
  - main-unsat 0 va chạm trên 500; Proposed 0 va chạm trên 2100 lượt khác nhau.
- Ghi nhận thêm:
  - CBF-QP thắng ở S4 mở nhờ đi vòng qua đầu tường: 103/500 UAV ở N5 và 252/1000 ở N10.
    Ở S4-closed không UAV nào đi vòng.
  - Có 9 lần bộ giải QP thất bại: 3 ở S4-closed N10 và 6 ở N20.
  - Số lượt thành công kết thúc với agent ngoài slot (D024) là 3, đều là Khatib APF ở seed
    1044, S2 N10.
- Hình quỹ đạo dùng seed 32, seed phát triển thấp nhất ≥ 32 mà Proposed thành công còn CBF-QP
  hết thời gian:
  - Proposed: thành công, 5/5 UAV qua cửa. CBF-QP: hết thời gian, 4/5 qua cửa, một UAV kẹt dọc
    tường.
  - Seed 32 đạt ngay nên mỗi lần chạy script chỉ mô phỏng đúng 2 lượt này (qua `simulate_job`
    của runner). Hai lượt này đã được mô phỏng lại 3 lần: một lần xem trước và hai lần chạy
    kiểm tra.
- Tất định: chạy hai lần trên kết quả thật, cả 12 tệp ra (gồm PDF) giống từng byte.
- Đã xem cả ba hình bằng bản PNG.
- Độ rộng bảng: ước lượng bằng metric Computer Modern 8 pt, mọi bảng ≤ 242 pt, trong khi cột
  IEEE rộng 252 pt. Máy không có LaTeX nên chưa biên dịch thử.
- Kiểm thử: 808/808 đạt (785 cũ + 23 mới trong `tests/test_t20_paper_results.py`, chỉ dùng
  tệp tổng hợp). Lệnh: `uv run --no-sync pytest -q -p no:cacheprovider --basetemp
  .pytest_tmp/codex/t20-full`, với `UV_PROJECT_ENVIRONMENT=.venv-codex`. `ruff check .` sạch;
  `ruff format --check .`: 107 file đã định dạng.
- Còn mở:
  - `main.tex` chưa `\input` các bảng và hình (T21). booktabs và graphicx đã có sẵn trong
    preamble.
  - Chưa biên dịch LaTeX.
  - Hình quỹ đạo còn một ít khoảng trắng trên và dưới. Muốn cắt bớt thì phải chạy lại script,
    tức là mô phỏng lại 2 lượt seed 32.
  - Codex cần review T14, T19 và T20.
- Tiếp theo: tái tạo bảng và hình bằng lệnh
  `uv run python scripts/make_paper_results.py --results C:\Setup\UAV-tuning-results\experiments --out paper`.
  Sau đó viết Results (T21) theo D025.

## 2026-12-24 · T19 · Claude → Người dùng, Codex (review)
- Đã làm (người dùng cho phép Claude viết spec, test và config trong nhiệm vụ này):
  - Viết spec `docs/specs/T19-final-main-files.md` trước.
  - Cập nhật năm tệp `main-*.yaml`. Seed 1000–1099 và các ô giữ nguyên.

    | Tệp | Config, theo thứ tự | Lượt |
    |---|---|---:|
    | main-core | apf-13-cap, apf-13, b1-48, b2-28, b4-17 | 4500 |
    | main-amax | cùng năm config | 4000 |
    | main-scale | cùng năm config | 2000 |
    | main-ablation | apf-13-cap, apf-13, sáu biến thể cũ của apf-13, apf-13-cap-no-gyro, apf-13-cap-no-hessian-damping | 5000 |
    | main-unsat | apf-13 (tham số không đổi) | 500 |
    | Tổng | | 16000 |

  - Mô tả của main-unsat ghi rằng giới hạn tắt khi a_max không giới hạn, nên tệp này phủ cả
    apf-13 và apf-13-cap. Test T19 kiểm điều này trên controller mà runner dựng ở cả năm ô.
  - Mã băm khớp với số người dùng đưa: apf-13-cap `69716de551560b20`, b2-28
    `4129e57011f9bfcb`, apf-13-cap-no-gyro `45040d3bc0ebe958`,
    apf-13-cap-no-hessian-damping `b28064149e87ccc3`. Ba mã băm cũ không đổi (apf-13
    `c85adca1ad9f0842`, b1-48 `19de63396dc55949`, b4-17 `74667b54203b58f9`), và mã băm của sáu
    biến thể cũ cũng vậy. Digest của main-unsat, t16-trial, t17-trial, search và search2
    không đổi.
  - D024 (ACCEPTED): bộ phương pháp, tệp và số lượt cuối; kết quả tinh chỉnh B2; phép thử
    chính như D022; hai ý từ review mã. Cập nhật `plan.md`: thêm dòng T19 này; việc viết
    Results đổi tên thành T21.
  - Không sửa file nào trong `src/`.
- Sửa test cũ:
  - Được phép theo đề bài: tên, số lượt và snapshot mã băm của các tệp main trong
    `test_t18_freeze_report.py` và `test_t13h_saturation_cap.py`.
  - Ngoài phạm vi đó, Claude dừng lại và nêu tên trước khi sửa. Người dùng duyệt cả ba trong
    chat:
    1. `test_t13h_saturation_cap.py`: `CORE.configs[0]` (dòng 18–21 và 133) nay là apf-13-cap
       nên cả file lỗi khi import. Đổi thành chọn config tên "apf-13". Không đổi phép khẳng
       định nào; ruff format gộp dòng `FROZEN` thành một dòng.
    2. `test_t14_b2_olfati_saber.py::test_existing_hashes_unchanged`: snapshot mã băm của
       main-core thêm apf-13-cap và b2-28.
    3. `test_t18_freeze_report.py::test_ablation_changes_exactly_one_option`: so mỗi biến thể
       với config cha của nó (apf-13-cap-<x> với apf-13-cap, còn lại với apf-13).
- Test mới `tests/test_t19_final_main_files.py` (26 ca), kiểm:
  - thứ tự config, danh sách ô, số lượt và tổng 16000;
  - bảy mã băm trong mọi tệp;
  - năm phương pháp chính có tham số và mã băm giống nhau ở mọi tệp chứa chúng;
  - b2-28 nằm trong miền tìm kiếm;
  - mỗi biến thể khác config cha đúng một tham số;
  - khóa (config, ô, seed) không trùng trong mỗi tệp (chỉ lập kế hoạch, không chạy);
  - giới hạn tắt ở a_max vô hạn.
- Chạy thử: bản sao đổi tên của năm tệp, chỉ seed 33, `--allow-dirty`, 16 worker, thư mục kết
  quả tạm ngoài repo; không commit. Đủ 160 lượt, 0 dòng lỗi. Mỗi ô là thành công / va chạm /
  hết thời gian.

  | Config | core (9 ô) | amax (8) | scale (4) | ablation (5) | unsat (5) |
  |---|---:|---:|---:|---:|---:|
  | apf-13-cap | 6/0/3 | 8/0/0 | 3/0/1 | 5/0/0 | – |
  | apf-13 | 6/0/3 | 6/0/2 | 3/0/1 | 5/0/0 | 4/0/1 |
  | b1-48 | 4/1/4 | 3/4/1 | 2/1/1 | – | – |
  | b2-28 | 5/0/4 | 2/4/2 | 2/0/2 | – | – |
  | b4-17 | 7/0/2 | 6/0/2 | 3/0/1 | – | – |

  Các biến thể trong main-ablation: no-gyro 5/0/0, relative-gyro 1/2/2, uncapped-goal 2/1/2,
  uncapped-attraction 5/0/0, relative-obstacle-damping 1/4/0, no-hessian-damping 5/0/0,
  cap-no-gyro 5/0/0, cap-no-hessian-damping 5/0/0.

  | Tệp | Tổng | Lượt chậm nhất (s) | Tổng thời gian × 100 / 16 (h) |
  |---|---:|---|---:|
  | main-core | 28/1/16 | 17,33 (b4-17, S4-closed N10) | 0,59 |
  | main-ablation | 39/7/4 | 11,82 (apf-13-uncapped-goal, S1 N10 a5) | 0,55 |
  | main-amax | 25/8/7 | 11,86 (b4-17, S4-closed N5 a2) | 0,45 |
  | main-scale | 13/1/6 | 30,90 (b4-17, S4-closed N20) | 0,42 |
  | main-unsat | 4/0/1 | 7,51 (apf-13, S1 N5) | 0,05 |

  - B4: slack lớn nhất 0,000969, 0 lần bộ giải thất bại hoặc không chính xác (21 lượt).
  - Không lượt thành công nào kết thúc với agent ngoài slot (số đếm của D024 là 0).
- Ước lượng: tổng thời gian ở seed 33 nhân 100 là 32,9 giờ-worker, tức khoảng 2,1 giờ với 16
  worker. Thời gian đo khi 16 worker chạy song song trên máy 32 luồng. Lượt hết thời gian chạy
  lâu nhất, nên tùy tỉ lệ timeout mà lượt chính có thể mất khoảng 2–3 giờ.
- Dry run `--dry-run --final` trên năm tệp thật, cây sạch ở `c66771f`, thư mục kết quả tạm
  rỗng: 4500 + 5000 + 4000 + 2000 + 500 = 16000 lượt, 0 dòng đã lưu, không ghi file nào.
  Commit ghi mục handoff này không đổi config.
- Kiểm thử: 785/785 đạt (759 cũ + 26 mới). Lệnh: `uv run --no-sync pytest -q
  -p no:cacheprovider --basetemp .pytest_tmp/codex/t19-full`, với
  `UV_PROJECT_ENVIRONMENT=.venv-codex`. `ruff check .` sạch; `ruff format --check .`: 104 file
  đã định dạng.
- Còn mở:
  - Ghi nhận ở seed 33: b2-28 có 4 va chạm trên 8 lượt ở a_max 2 và 3. Mọi phương pháp đều chỉ
    được tinh chỉnh ở a_max 5. Không đổi gì, theo D024.
  - Codex cần review T14 và T19.
- Tiếp theo (người dùng): chạy `scripts\setup.cmd` (sync `.venv`, gồm `osqp`). Sau đó chạy năm
  tệp chính đúng một lần, cùng một commit, từ cây **sạch** và không sửa gì giữa chừng:
  ```
  $env:UAVAPF_RESULTS = "D:\UAV-results"   # thư mục ngoài repo
  foreach ($f in "main-core", "main-ablation", "main-amax", "main-scale", "main-unsat") {
      uv run python scripts/run_experiment.py "configs\experiments\$f.yaml" --workers 16 --final
  }
  uv run python scripts/report_experiment.py "$env:UAVAPF_RESULTS\experiments\main-core.jsonl" `
      --reference b4-17 --pool-config apf-13-cap --pool-cells S1-medium/N5/wedge/a5 `
      S1-medium/N10/wedge/a5 S2/N5/wedge/a5 S2/N10/wedge/a5
  ```
  Nếu bị ngắt, chạy lại đúng lệnh đó để chạy tiếp. Báo cáo thêm số lượt thành công có
  `arrived_fraction < 1` (D024).

## 2026-12-24 · T14 · Claude → Người dùng, Codex (review)
- Đã làm (người dùng cho phép Claude viết cả spec, test và code trong nhiệm vụ này):
  - Viết spec `docs/specs/T14-b2-olfati-saber.md` trước. Công thức và hằng số đã kiểm trên
    PDF bản công khai (Caltech CDS TR 2004-005): eqs. (8)–(11), (15), (24)–(27), (63)–(70),
    Lemma 3 (73)–(74). Mục 8 của bài cho ε = 0,1, a = b = 5, h = 0,2/0,9, r = 1,2d và
    c2 = 2√c1.
  - `src/uavapf/baselines/olfati_saber.py`: Algorithm 3 với bốn điều chỉnh (a)–(d) đúng như
    yêu cầu, ghi trong spec và docstring. Có các hàm thuần `alpha_term`, `beta_term`,
    `gamma_term`, `beta_agents` và `lattice_distance`. `OlfatiSaberConfig` có c1_alpha 2,
    c1_beta 50, c1_gamma 2 và d_obs 0,6 m. Không có reset hay gyro.
  - Đăng ký `b2` trong `spec.py` (METHODS = apf, b1, b2, b4; base chỉ "defaults") và trong
    `runner.py` (không reset). Mã băm của b2 mặc định là `db159baa6d77bd6c`.
  - Đã so mã băm trước và sau thay đổi, cho mọi config trong `configs/experiments/*.yaml`,
    cùng digest và file stage 1 của `search.yaml` và `search2.yaml`. Tất cả giống hệt từng
    byte. Ba mã băm đã chốt không đổi: apf-13 `c85adca1ad9f0842`, b1-48 `19de63396dc55949`,
    b4-17 `74667b54203b58f9`. Mã băm mặc định của apf, b1 và b4 cũng không đổi, và test T14
    ghim cả hai nhóm. Không sửa `main-*.yaml`.
  - Thêm `configs/tuning/search-b2.yaml` (tên `tuning-b2`) và
    `configs/experiments/t14-reproduction.yaml`.
  - D023 (ACCEPTED). Thêm dòng b2 vào spec T16 §1 và cập nhật dòng T14 trong `plan.md`.
- Tái hiện 6 lượt tham chiếu: seed 32–33, `--allow-dirty`, thư mục kết quả tạm ngoài repo.
  Cả 6 lượt đều khớp.

  | Ô | seed 32 | seed 33 |
  |---|---|---|
  | S1-medium N10 | success, clearance 0,2529 m | success, 0,2103 m |
  | S2 N5 | success, 0,4469 m | success, 0,4573 m |
  | S4-closed N5 rg | timeout, arrived 0,6 | timeout, arrived 0,6 |

- Kiểm tra hàm dựng trên S1–S5, các đội hình line/wedge/grid, N ∈ {2, 5, 10, 20}, seed 0–2,
  cả hình học cố định và ngẫu nhiên. Không ca nào bị từ chối vì có cặp slot trong
  (d, 1,2d]. d = 2 m ở mọi ca, trừ S5 swap/groups (khoảng cách vòng hoặc nhóm lớn hơn).
- Chạy thử stage 1 ở chế độ dry run: 64 config × 8 ô × 4 seed = 2048 lượt, không ghi dòng nào.
  Mỗi lượt mất khoảng 4–7 s, nên stage 1 cần khoảng 10–15 phút với 16 worker (ước lượng).
- Phát hiện khi viết test: nếu chỉ có số hạng α, hai agent bắt đầu cách nhau ≤ 1,7 m bị đẩy
  ra ngoài r = 2,4 m và không quay lại. Ngoài r, giảm chấn đồng thuận bằng 0; đây là hiện
  tượng phân mảnh của Algorithm 1 trong bài gốc. Vì vậy test dùng điểm xuất phát 1,8; 2,2 và
  2,39 m, và có thêm một test ghi lại hành vi này. Trong B2, số hạng γ giữ mỗi agent ở slot.
- Sửa test cũ (người dùng cho phép trực tiếp trong chat, chỉ một dòng):
  `tests/test_t16_runner.py::test_invalid_files_rejected` có ca
  `{"configs": [{"name": "a", "method": "b2"}]}`. Ca này khẳng định "b2" là phương pháp
  không hợp lệ, nên sẽ hỏng khi đăng ký B2 (lượt chạy đầy đủ trước khi sửa: 1 failed,
  758 passed, chỉ ca này). Claude dừng lại và nêu tên test trước khi sửa. Theo lựa chọn của
  người dùng, chỉ đổi `"b2"` thành `"not_a_method"`, một tên sẽ không bao giờ được đăng ký.
  Phép khẳng định và mọi ca khác giữ nguyên.
- Kiểm thử: 759/759 đạt, gồm 697 test cũ và 62 test T14 trong
  `tests/test_t14_b2_olfati_saber.py`. Lệnh: `uv run --no-sync pytest -q -p no:cacheprovider
  --basetemp .pytest_tmp/codex/t14-full2`, với `UV_PROJECT_ENVIRONMENT=.venv-codex`.
  `ruff check .` sạch; `ruff format --check .`: 102 file đã định dạng.
- Còn mở:
  - `.venv` của người dùng thiếu `osqp` (chưa sync). Claude chạy mọi lệnh bằng `.venv-codex`
    và không đụng `.venv`. `scripts\setup.cmd` sẽ sync lại.
  - Codex cần review T14 (lực, dấu, điều chỉnh (a)–(d)).
- Tiếp theo (người dùng): chạy tinh chỉnh B2 từ cây **sạch**, cả ba giai đoạn ở cùng một commit.
  ```
  $env:UAVAPF_RESULTS = "D:\UAV-results"   # thư mục ngoài repo
  # Giai đoạn 1: 64 config × 8 ô × 4 seed = 2048 lượt
  uv run python scripts/make_tuning.py configs/tuning/search-b2.yaml --stage 1
  uv run python scripts/run_experiment.py "$env:UAVAPF_RESULTS\tuning\tuning-b2\stage1.yaml" --workers 16
  # Giai đoạn 2: 8 config × 8 ô × 12 seed = 768 lượt
  uv run python scripts/make_tuning.py configs/tuning/search-b2.yaml --stage 2
  uv run python scripts/run_experiment.py "$env:UAVAPF_RESULTS\tuning\tuning-b2\stage2.yaml" --workers 16
  # Kiểm định: tốt nhất + b2-00 × 9 ô × 32 seed (288 lượt mỗi config)
  uv run python scripts/make_tuning.py configs/tuning/search-b2.yaml --stage validation
  uv run python scripts/run_experiment.py "$env:UAVAPF_RESULTS\tuning\tuning-b2\validation.yaml" --workers 16
  ```
  Sau đó cập nhật các tệp `main-*.yaml` cùng B2 trong một lần (D022), trước lượt đầu tiên
  dùng seed ≥ 1000.

## 2026-12-24 · T13h · Codex → Người dùng
- Đã làm: viết đặc tả T13h trước, thêm giới hạn tùy chọn cho tracking và
  `saturation_cap: auto` trong runner. Ba mã băm đã chốt và toàn bộ mã băm của
  các YAML thực nghiệm/tinh chỉnh hiện hữu đều khớp. So sánh 300 lệnh khi tắt giới
  hạn với T18 cho kết quả giống từng bit. Giữ nguyên các tệp `main-*.yaml`.
- Kết quả: 120 lượt seed 36–47 khớp toàn bộ số liệu người dùng. Chạy đúng một
  lượt đánh giá 216 ca seed 48–59, không đổi code hay config sau khi xem kết quả.
  Tổng thành công / va chạm / hết thời gian: apf-13 52/4/16, apf-13-cap 64/0/8,
  b4-17 48/0/24. Ở S1, bản giới hạn thêm một lượt hết thời gian ở mỗi mức gia tốc.
  Trung vị sai số đội hình tăng ở 5/6 ô. Slack lớn nhất của B4 là 0,000888872,
  không có lỗi bộ giải. Số liệu theo ô và các cặp lệch nằm trong D019 (ACCEPTED).
- An toàn: 180 lượt tiếp cận trụ trong mô hình h cố định đều không chạm tại S đã
  tính. Trên lưới S nguyên, va chạm đầu tiên xảy ra ở S = 6, 7 và 9 m/s² tương ứng
  với a_max = 2, 3 và 5 m/s². Ngưỡng phanh chặt hơn mở rộng miền từ ρ* đến ρ**,
  cho khoảng hở bảo đảm ρ** − ρ* lần lượt là 0,027509, 0,026546 và 0,025365 m.
  Chứng minh trong `paper-notes.md` áp dụng cho một lần tiếp cận một vật cản,
  h cố định, mô hình liên tục và vận tốc lúc vào ρ** không quá S/kd.
- Kiểm thử cuối: 697/697 đạt, gồm 15 ca T13h, với `uv run --no-sync pytest -q
  -p no:cacheprovider --basetemp <thư mục tạm>`. Ca T16a lỗi ở lần trước đã
  đạt sau khi khôi phục giao diện `method_defaults`. Cả hai kiểm tra Ruff đạt.
- Tiếp tục T13h: giữ giao diện cũ của `method_defaults` bằng cách thêm khóa
  `saturation_cap` trong bước giải tham số APF. Bổ sung một test cho miền
  (ρ*, ρ**]. Giữ nguyên luật điều khiển, công thức chọn S, các kết quả đã ghi và
  các tệp `main-*.yaml`. Không chạy thử nghiệm swarm mới hay seed ≥ 1000.
  JSONL nằm trong thư mục tạm bỏ qua bởi Git.
- D022 (ACCEPTED): người dùng chọn apf-13-cap làm phương pháp chính của bài báo
  trước mọi lượt chạy seed ≥ 1000. So sánh S4-closed N5 ở a_max = 5 m/s² với b4-17
  là phép thử chính, đi kèm kết quả gộp S1+S2. So sánh bằng apf-13 của D021 là thứ cấp.
- Tiếp theo: cập nhật các tệp chính cùng B2 trong một lần, giữ apf-13 làm đối chứng
  không giới hạn trong mọi tệp.

## 2026-12-23 · T18 · Codex → Người dùng
- Đã làm: ghi kết quả vòng hai ở `daa1027`, chấp nhận D012–D018 và D020, chốt phương pháp
  và kế hoạch phân tích ở D021. S4-closed N5 có 23/32 so với 5/32 lượt thành công
  (apf-13 so với b4-17, McNemar chính xác hai phía, p thô = 0,00028). Kết quả gộp
  S1+S2 thấp hơn 6,25 điểm phần trăm, vượt ngưỡng 5 điểm. Trình bày đánh đổi, hỏi
  người hướng dẫn và không kết luận apf-13 vượt trội B4.
- Cả năm tệp chính phân tích được và chạy thử ở chế độ `--dry-run --final`, khớp 10.300
  lượt đã lên kế hoạch và ba mã băm đã chốt. Chỉ chạy mô phỏng thử trên bản sao đổi
  tên với seed 33, bốn worker và thư mục kết quả tạm. Không chạy seed ≥ 1000.
  Thứ tự trong cột kết quả là thành công / va chạm / hết thời gian / lỗi.

  | Tệp | Kết quả seed 33 | Lượt chậm nhất (s) |
  |---|---:|---:|
  | main-core | 17 / 1 / 9 / 0 | 12,67 |
  | main-ablation | 24 / 7 / 4 / 0 | 6,38 |
  | main-amax | 15 / 4 / 5 / 0 | 7,44 |
  | main-scale | 8 / 1 / 3 / 0 | 26,53 |
  | main-unsat | 4 / 0 / 1 / 0 | 6,13 |

- Báo cáo đọc JSONL vòng hai, kiểm tra mã băm đầu vào trước và sau, ghi kết quả vào
  thư mục tạm. Sáu bộ đếm S4 đều khớp. Kết quả gộp S1+S2 là −6,25 điểm phần trăm
  (CI bootstrap 95% [−10,16; −2,34]), với 0 lượt chỉ apf-13 thành công và 8 lượt
  chỉ b4-17 thành công. CI lấy lại mẫu theo seed trên cả bốn ô.
- Kiểm thử: 682/682 đạt với `uv run --no-sync pytest -q -p no:cacheprovider --basetemp <thư mục tạm>`
  (8 ca mới). Lần đầu có 39 lỗi thiết lập vì Windows từ chối truy cập thư mục tạm mặc
  định của pytest, nên chạy lại với thư mục riêng dưới `.pytest_tmp/codex`. Cả
  `ruff check .` và `ruff format --check .` đều đạt.
- Còn mở: mã và bài báo có khác biệt đã ghi từ D012, gồm Remark 2. Phiên này chỉ
  chốt thiết kế thực nghiệm và bổ sung báo cáo. Các tham số đã chốt trong D021.
- Người dùng đã xác nhận trực tiếp trong chat quyền commit và push T18 lên nhánh
  `main` của kho GitHub `tvtuan632004/uav-swarm-apf`.
- Tiếp theo: trao đổi với người hướng dẫn về đánh đổi. Có thể bổ sung T13h hoặc B2
  trước lượt đầu tiên dùng seed ≥ 1000. Chạy các tệp chính một lần ở cùng một commit.

## 2026-12-23 · T17 (chỉ tài liệu) số liệu vòng 1, các lựa chọn đã chốt · Claude → Người dùng
- Done (Đã làm): chỉ sửa `docs/decisions.md` (D020) và mục này. Không đổi code, test hay config.
- Số liệu kiểm định vòng 1 (người dùng chạy và cung cấp; Claude chỉ kiểm phép cộng và p):
  - Seed kiểm định 200–231, mỗi ô 32 lượt. Dòng kết quả ghi ở commit `efab609` (trước T16a).
    Người dùng đã tính lại xếp hạng theo luật hòa của T16a: các config được chọn không đổi.
  - Số lượt thành công, apf-13 / b4-17 / b1-59:

    | ô | apf-13 | b4-17 | b1-59 |
    |---|---|---|---|
    | S1 N5 | 32 | 32 | 30 |
    | S1 N10 | 32 | 32 | 24 |
    | S2 N5 | 31 | 32 | 32 |
    | S2 N10 | 28 | 32 | 32 |
    | S3-line N10 | 32 | 32 | 23 |
    | S4 N5 | 23 | 32 | 0 |
    | S4 N10 | 1 | 30 | 0 |
    | tổng (trên 224) | 179 | 222 | 141 |
    | va chạm | 0 | 0 | 19 |

  - S4 N5, apf-13 so với b4-17: cặp lệch 0 và 9, McNemar chính xác p = 2/2⁹ = 0,0039.
    Tổng và p khớp khi Claude tính lại.
  - Đã ghi vào D020 (thay câu "số liệu không có trong repo").
- Đã chốt (người dùng):
  - Giữ cách dựng tường closed của Claude: nối thêm trụ sau đầu tường cũ, S4 là phần đầu của
    S4-closed. Bản của người dùng dựng lại cả tường với bước trụ mới. Hai cách chỉ khác ở
    apf-13: N5 seed 0 và N10 seed 7.
  - Người dùng chạy lại thử 48 lượt ở `daa1027` và ra đúng số của Claude ở mọi ô.
  - 30 m đo từ điểm xuất phát hoặc slot xa nhất; lần cắt cuối, theo cả hai chiều, quyết định
    nhãn; số quyết định D020.
  - Tiêu chí (2) của D020 là một phép thử đặt trước, nên dùng p McNemar chính xác **thô**,
    không chỉnh Holm. Đã ghi vào D020. Trong CSV của báo cáo đó là cột `p_success`; bảng
    Markdown chỉ hiện `p_success_holm`.
- Các open issue của mục T17 bên dưới đã xong: số liệu vòng 1, cách dựng tường closed, p thô
  hay Holm, nhãn theo lần cắt cuối. Còn lại:
  - báo cáo chưa tổng hợp ba cột S4 (chỉ có trong jsonl);
  - Codex vẫn cần review T13f–T17.
- Tests: không chạy, vì không đổi code (lượt trước: 674/674 ở `407baa8`).
- Next: vòng 2 đang chạy ở `daa1027` (người dùng, ngoài repo). Sau kiểm định, so apf tốt nhất
  với b4 tốt nhất theo ba tiêu chí của D020.

## 2026-12-23 · T17 S4 closed, cột S4 qua/vòng, thiết lập vòng tinh chỉnh 2 · Claude → Người dùng, Codex (review)
- Done (Đã làm). Code ở commit `407baa8`; spec `docs/specs/T17-s4-closed-tuning2.md`; D020
  PROPOSED; `docs/plan.md` cập nhật; `docs/specs/T13-scenarios.md` thêm một dòng về biến thể.
  1. S4 biến thể "closed" (`VARIANTS["S4"] = (None, "closed")`, mặc định vẫn None):
     - rng của ("S4", "closed") dùng đúng khóa của ("S4", None). Cùng seed thì cùng hành
       lang, điểm xuất phát và slot (cả hình học cố định và ngẫu nhiên).
     - Chỉ khác ở chỗ: mỗi phía tường lối vào được nối dài đến 30 m ngoài UAV xa nhất
       (`GeneratorParams.closed_wall_extent`). Các trụ mới được nối vào **sau** danh sách
       của S4, nên danh sách vật cản của S4 là phần đầu của danh sách S4-closed, giống từng bit.
     - Đo từ UAV xa nhất chứ không từ nửa bề rộng: wedge với N chẵn lệch theo y (N = 10: slot
       từ −5,66 đến +7,07 m). Nếu đo từ nửa bề rộng thì phía rộng chỉ còn ~29,8 m, và với
       dy ≈ −1 m thì slot chỉ được che 28,8 m, trượt ngưỡng 29 m.
     - S4 mặc định không đổi bit-for-bit (digest cố định và ngẫu nhiên lấy ở `ea3e55e`).
       `pilot.py` không đổi; S4-closed chạy qua runner (`variant: closed`).
  2. `uavapf.metrics.passage` và ba cột mới `s4_through`, `s4_around`, `s4_never` trong dòng
     runner (số UAV; null cho kịch bản khác và cho dòng error). `RunMetrics` không đổi.
     - Mặt phẳng tường lối vào đọc từ vật cản: x nhỏ nhất của trụ; khe hở là khoảng trống lớn
       nhất giữa hai trục trụ kề nhau.
     - Lần cắt **cuối cùng** quyết định, theo cả hai chiều; y nội suy tuyến tính. Trong khe hở
       là "through", ngoài đầu tường là "around", không cắt lần nào là "never".
     - Cắt trong vật liệu tường ("inside") không vào cột nào. Điều này cần một bước dài
       hơn 0,3 m, vì va chạm dừng lượt chạy ngay.
  3. `configs/tuning/search2.yaml` (tên `tuning2`): chép từ `search.yaml`, chỉ khác tên, mô tả,
     ô và seed.
     - Ô stage 1–2: S1-medium, S2, S4 ngẫu nhiên, S4-closed ngẫu nhiên, mỗi ô N = 5 và 10.
       Kiểm định thêm S3-line N = 10.
     - Seed: stage 1 116–119, stage 2 120–131, kiểm định 300–331.
     - Stage 1 có đúng 192 config của vòng 1 (cùng tên, cùng hash).
     - Ngân sách mỗi phương pháp: 2048 + 768 lượt; kiểm định 288 lượt mỗi config.
     - `search.yaml` không đổi.
  4. `configs/experiments/t17-trial.yaml`: apf-13 và b4-17 đúng như stage 1 của `search.yaml`
     (test kiểm hash).
  5. D020 PROPOSED, theo đúng thứ tự yêu cầu. Dùng số **D020** vì D019 đã dành cho T13h
     (`docs/plan.md`).
- Test cũ: không sửa test nào. `tests/test_t13_generate.py::test_reproducible_and_feasible`
  duyệt `VARIANTS`, nên tự có thêm 3 ca S4-closed (một ca mỗi đội hình) và đều xanh.
- Test mới: `tests/test_t17_s4_closed.py` (63 test). Kiểm tra đột biến: 12/12 bị bắt. Trong đó
  có:
  - closed dùng rng khác;
  - đo tường từ nửa bề rộng;
  - S4 mặc định nhận tường closed (cố định và ngẫu nhiên);
  - lấy lần cắt đầu thay vì cuối;
  - bỏ nội suy (lấy mẫu trước hoặc mẫu sau);
  - khe hở hay đầu tường tính tới trục trụ thay vì bề mặt;
  - "inside" tính là "never";
  - runner không ghi cột, hoặc ghi cho mọi kịch bản.
- Tests: 674/674 passed (`uv run --offline pytest -q -p no:cacheprovider --basetemp
  .pytest_tmp/codex/t17-full`, `UV_PROJECT_ENVIRONMENT=.venv-codex`). 674 = 608 cũ + 63 mới +
  3 ca S4-closed trong test T13. `ruff check .` sạch; `ruff format --check .`: 95 file đã định
  dạng.
- Độ che của tường closed:
  - với slot và điểm xuất phát danh nghĩa: được đảm bảo, 30 m + r ± dy (|dy| < 1 m), tức
    ≥ 29,5 m tới bề mặt đầu tường;
  - với điểm xuất phát thật (có nhiễu σ = 0,2 m): nhỏ nhất 29,05 m trên seed 0–99, mọi đội
    hình, N ∈ {5, 10, 20}. Mức này không được đảm bảo tuyệt đối; nhiễu > 0,5 m cùng lúc với
    |dy| ≈ 1 m mới làm nó xuống dưới 29 m.
- Thử 48 lượt (cây sạch ở `407baa8`, `--workers 16`, 43 s, 0 lỗi; kết quả ngoài repo):

  | ô (seed 0–7) | config | s/c/t của Claude | arrived | qua/vòng/không | người dùng | khớp |
  |---|---|---|---|---|---|---|
  | S4-closed N5 | apf-13 | 6/0/2 | 38/40 | 38/0/2 | 5/0/3, 37/40 | **khác** |
  | S4-closed N5 | b4-17 | 0/0/8 | 30/40 | 30/0/10 | 0/0/8, 30/40 | khớp |
  | S4-closed N10 | apf-13 | 0/0/8 | 66/80 | 66/0/14 | 0/0/8, 67/80 | **khác** |
  | S4-closed N10 | b4-17 | 0/0/8 | 61/80 | 61/0/19 | 0/0/8, 61/80 | khớp |
  | S4 N5 | apf-13 | 6/0/2 | 38/40 | 38/0/2 | 6/0/2, 38/40, 38 qua 0 vòng | khớp |
  | S4 N5 | b4-17 | 8/0/0 | 40/40 | 30/10/0 | 8/0/0, 40/40, 30 qua 10 vòng | khớp |

  - Ở biến thể closed không UAV nào vòng qua đầu tường (0 ở cả 4 ô), giống người dùng.
  - Chỗ khác chỉ ở apf-13 closed. Với cách dựng của Claude, mọi trường của các dòng apf-13
    closed N5 giống hệt dòng S4 N5. Các trụ nối thêm cách mọi điểm xuất phát và slot ≥ 8 m,
    xa hơn rho0 = 2,72 m của apf-13, nên apf-13 không cảm nhận chúng.
  - Giả thuyết (chưa kiểm bằng lượt chạy, vì "No other run"): bản của người dùng dựng lại cả
    tường lối vào với bước trụ mới, ví dụ `wall_extent = 30`. Kiểm hình học (không mô phỏng)
    cho thấy cách đó dời các trụ trong vòng 3 m quanh khe hở tới 140 mm, đủ để đổi một seed
    của apf. Cần người dùng cho biết cách dựng để xác nhận. Không tinh chỉnh gì.
- Open issues:
  - Số liệu kiểm định của vòng 1 không có trong repo, nên D020 chỉ ghi kết quả vòng 1 bằng lời
    (đã xong, b4-17 so với apf-13, b4-17 vòng qua đầu tường). Người dùng nên bổ sung con số.
  - Chỗ khác của apf-13 closed ở trên: cần chốt cách dựng tường closed **trước** khi chạy
    stage 1 của tuning2. Đổi cách dựng thì phải viết lại stage 1.
  - Tiêu chí (2) của D020, "McNemar p < 0.05": bảng Markdown của báo cáo chỉ hiện p đã chỉnh
    Holm; CSV có cả `p_success` (thô) và `p_success_holm`. Một phép thử đặt trước thì hiểu là
    p thô; người dùng xác nhận.
  - Báo cáo chưa tổng hợp ba cột S4; hiện chúng chỉ có trong jsonl.
  - Nhãn theo lần cắt cuối, không xét chiều: UAV cuối cùng quay lại qua khe về phía xuất phát
    vẫn là "through" (đúng chữ của yêu cầu; nói nếu muốn khác).
  - Codex vẫn cần review T13f–T17.
- Next (người dùng): chốt câu hỏi cách dựng ở trên. Sau đó, từ cây **sạch** ở commit cuối của
  T17 và cả ba giai đoạn cùng một commit:
  ```
  $env:UAVAPF_RESULTS = "D:\UAV-results"   # thư mục ngoài repo
  # Giai đoạn 1: 3 × 64 config × 8 ô × 4 seed = 6144 lượt
  uv run python scripts/make_tuning.py configs/tuning/search2.yaml --stage 1
  uv run python scripts/run_experiment.py "$env:UAVAPF_RESULTS\tuning\tuning2\stage1.yaml" --workers 16
  # Giai đoạn 2: 3 × 8 × 8 ô × 12 seed = 2304 lượt
  uv run python scripts/make_tuning.py configs/tuning/search2.yaml --stage 2
  uv run python scripts/run_experiment.py "$env:UAVAPF_RESULTS\tuning\tuning2\stage2.yaml" --workers 16
  # Kiểm định: tốt nhất + mặc định mỗi phương pháp × 9 ô × 32 seed (288 lượt mỗi config)
  uv run python scripts/make_tuning.py configs/tuning/search2.yaml --stage validation
  uv run python scripts/run_experiment.py "$env:UAVAPF_RESULTS\tuning\tuning2\validation.yaml" --workers 16
  uv run python scripts/report_experiment.py "$env:UAVAPF_RESULTS\experiments\tuning2-validation.jsonl" --reference <b4 tốt nhất>
  ```

## 2026-12-23 · T16a sửa runner, xếp hạng và báo cáo trước khi tinh chỉnh · Claude → Người dùng, Codex (review)
- Done (Đã làm). Code ở commit `67f7c83`; spec cập nhật trong `docs/specs/T16-runner-tuning.md` (§2–§4 và §6 mới):
  1. Xếp hạng so sánh `round(score, 9)`, rồi median e_F thấp hơn, rồi thứ tự config
     (`tuning.py`). Điểm lưu trong file xếp hạng là điểm đã làm tròn.
  2. `rank_stage` từ chối dòng trùng (config, cell, seed), kể cả khi khác hash.
  3. Runner từ chối chạy hoặc chạy tiếp khi cây mã nguồn dirty hoặc không rõ (git lỗi), trừ khi
     có `--allow-dirty`. Nó cũng từ chối khi file kết quả đã có dòng ghi từ cây dirty, vì nếu
     không thì một lượt dirty rồi chạy tiếp trên cây sạch vẫn trộn được code. Kiểm tra commit và
     hash giữ nguyên; `--allow-dirty` không thay cho `--allow-mixed`.
  4. Báo cáo: lỗi tính là "không thành công" trong McNemar success và là arrived = 0 trong trung
     bình theo ô và trong hiệu cặp. Kiểm định collision vẫn bỏ cặp có lỗi. Số lỗi vẫn hiện trong
     cả hai bảng; `n_pairs` giờ là mọi seed chung.
  5. Test mới: mọi tham số được tinh chỉnh (và hai tùy chọn luật của apf) đến đúng controller,
     so từng trường, cho apf, b1 và b4.
  6. File giai đoạn có khóa `search_digest`. `make_tuning.py --stage 2|validation` từ chối nếu
     dòng của giai đoạn trước đến từ hơn một commit, từ cây dirty hoặc không rõ, hoặc nếu file
     giai đoạn được viết từ digest khác (hay không có digest).
- Test cũ đã sửa, chỉ chỗ mã hóa hành vi được sửa ở đây:
  - `tests/test_t16_runner.py::test_cli_dry_run_and_refusals`: thay `provenance` bằng PROV sạch.
    Trước đây test này dùng trạng thái git thật, mà cây dirty giờ bị từ chối.
  - `tests/test_t16_tuning_stats.py::test_paired_table_accounting`: `n_pairs` 3 → 4; success b/c
    1/2 → 2/2; Δ arrived tính trên 4 cặp với lỗi = 0.
  - `tests/test_t16_tuning_stats.py::test_cell_table_counts`: arrived (0.6+1+1+1)/4 →
    (0.6+0+1+1+1)/5.
  - Test mới: `tests/test_t16a_fixes.py` (12 test). Kiểm tra đột biến: 16/16 bị bắt. Trong đó
    có: bỏ làm tròn, bỏ kiểm tra trùng, bỏ kiểm tra dirty, chỉ coi True là dirty, bỏ tham số
    b1/b4, apf chỉ nhận hai cap, bỏ kiểm tra giai đoạn trước, không ghi digest, và ba thay đổi
    trong báo cáo.
- Tests: 608/608 passed (`uv run --offline pytest -q -p no:cacheprovider --basetemp
  .pytest_tmp/codex/t16a-full`, `UV_PROJECT_ENVIRONMENT=.venv-codex`); `ruff check .` sạch;
  `ruff format --check .`: 92 file đã định dạng.
- Diễn tập (chạy trên cây sạch ở `67f7c83`, kết quả trong thư mục tạm, **đã xóa**):
  - Search thu nhỏ: một ô S5-swap N = 2, apf base proposed, 2 config (apf-0, apf-1 với
    eta 0.528). Stage 1 seed 50–51, stage 2 seed 52–53, validation seed 54–55.
  - Chạy đủ: stage 1 (4 lượt, 7 s, `--workers 2`); chạy lại thì "to run 0"; stage 2 (giữ 1);
    validation; báo cáo.
  - Hai config hòa tuyệt đối: điểm 1.0 và e_F bằng nhau, vì eta chỉ tác động lên lực đẩy chướng
    ngại vật, mà S5-swap không có chướng ngại vật. Thứ tự config phân xử, giữ apf-0. Validation
    chỉ còn apf-0, vì config mặc định được gộp trùng.
  - Bảng cặp được thử trên stage 1 (apf-1 so với apf-0). Mọi dòng có `git_dirty` = false và
    commit `67f7c83`.
- B4 (mục 7, số liệu do người dùng kiểm, không phải Claude): ở a_max = 5, max slack < 0.001 m/s²,
  giới hạn đầu vào không bao giờ chạm, và giới hạn rộng hơn cho kết quả giống hệt trong 48 lượt
  chạy cặp. Vì vậy giữ nguyên slack theo agent và giới hạn đầu vào (bát giác 0.95 a_max, đứng
  0.3 a_max). **Phải kiểm lại ở a_max = 2 và 3** trước khi dùng B4 ở các mức đó.
- Open issues:
  - Barrier "braking" của B4 không hỗ trợ a_max = inf (ValueError, nên mọi lượt chạy thành
    dòng error). Cần quyết định trước thực nghiệm chính nếu B4 tốt nhất dùng braking.
  - Một `stage1.yaml` viết trước T16a không có `search_digest`, nên stage 2 sẽ từ chối. Hãy viết
    lại bằng `make_tuning.py ... --stage 1 --force` ở commit này. Hash config không đổi; tinh
    chỉnh chưa chạy nên không mất gì.
  - Nit từ review vẫn còn: file xếp hạng được ghi trước khi kiểm tra ghi đè file giai đoạn; dòng
    error ghi `dt` = null.
  - Review T13f/T13g/T15a/T16 của Claude không độc lập; Codex vẫn cần review cả T16a.
- Next (người dùng): dùng các lệnh của mục T16 bên dưới, không đổi gì. Chạy từ cây **sạch** ở
  commit cuối của T16a; runner giờ từ chối cây dirty. Không commit giữa lúc ngắt và lúc chạy
  tiếp một giai đoạn.

## 2026-12-23 · Review T13f, T13g, T15a, T16 (`git diff 799f5c4 aee880d`) · Claude (thay vai Codex) → Người dùng, Codex
- **Review này KHÔNG độc lập.** Prompt viết cho Codex nhưng được giao cho Claude, chính tác giả của
  cả bốn nhiệm vụ. Claude đọc lại diff và tự tính lại mọi thứ, không dựa vào handoff cũ. Codex vẫn
  cần review độc lập. Không sửa code, test, config hay quyết định nào; chỉ thêm mục này.
- Tests: 596/596 passed (`uv run --offline pytest -q -p no:cacheprovider --basetemp
  .pytest_tmp/codex/review-full`, với `UV_PROJECT_ENVIRONMENT=.venv-codex`); `ruff check .` sạch;
  `ruff format --check .`: 91 file đã định dạng. Không chạy pilot hay tinh chỉnh. Không dùng
  seed 100–231 hay ≥ 1000; chỉ dựng controller của S4 seed 3, không mô phỏng.
- **Có thể làm thay đổi kết quả tinh chỉnh (đọc trước):**
  1. **blocking (T16)** `src/uavapf/experiments/tuning.py:248` (điểm từ `stats.py:41`): xếp hạng so
     sánh điểm float đúng từng bit. Cùng kết quả chạy nhưng thứ tự seed khác vẫn cho điểm khác ở bit
     cuối (đã kiểm: −0.225 và −0.22499999999999998; 934 tổ hợp 4 seed cho trung bình phụ thuộc thứ
     tự). Khi đó luật hòa "median e_F thấp hơn" của D018 bị bỏ qua, và config được chọn tùy vào
     làm tròn. Ảnh hưởng 8 config giữ lại ở stage 2 và config tốt nhất ở validation; không ảnh
     hưởng các lượt chạy stage 1. Sửa: so sánh `round(score, 9)` (các điểm khác nhau cách nhau
     ≥ 1/(20·32·7) ≈ 2e-4), hoặc tính đúng bằng phân số. Phải sửa trước khi chạy
     `make_tuning.py --stage 2`. Nếu đã chạy rồi, tính lại xếp hạng từ jsonl stage 1 rồi so tập
     config được chọn; không cần chạy lại mô phỏng.
  2. **should fix (công bằng B4)** `src/uavapf/baselines/hocbf.py:318,336`: mỗi agent chỉ có một
     slack dùng chung cho mọi hàng chướng ngại vật và mọi hàng cặp. Một hàng cần slack σ sẽ nới
     mọi hàng khác của agent đó thêm σ (kể cả hàng cặp), nên B4 có thể va chạm dù slack riêng
     từng hàng đã tránh được. Đúng theo spec T15a/D017, nhưng làm B4 yếu đi. Kiểm tra rẻ: xem
     `max_slack` của các dòng b4 ở stage 1; nếu gần như luôn bằng 0 thì ảnh hưởng không đáng kể.
     Đổi sang slack riêng từng hàng là quyết định mới, và sau đó phải chạy lại tinh chỉnh B4.
  3. **should fix (ghi rõ trong bài báo)** `hocbf.py:340,345`: đầu vào của B4 bị giới hạn ≤ 0.95
     a_max theo phương ngang (0.878 a_max theo mặt bát giác) và 0.3 a_max theo phương đứng, trong
     khi APF có trọn quả cầu a_max. `input_ratio` và `vertical_ratio` không nằm trong không gian
     tinh chỉnh, nên đây là bất lợi cố định của B4.
  4. **should fix** `src/uavapf/experiments/runner.py:269`: kiểm tra trộn kết quả chỉ so commit.
     Nếu cây làm việc bị sửa (dirty) giữa lúc ngắt và lúc chạy tiếp, dòng của code khác vẫn được
     nối vào cùng file mà không bị từ chối. Chỉ nguy hiểm nếu thư mục tinh chỉnh bị sửa giữa một
     giai đoạn. Đề xuất: từ chối khi `git_dirty` (spec §2 cũng cần sửa).
- Không ảnh hưởng tinh chỉnh, nhưng nên sửa:
  - should fix, `tests/test_t16_runner.py:192`: không test nào kiểm tra tham số đã tinh chỉnh có
    đến được controller. Thử đột biến bỏ mọi tham số b1/b4 trừ những gì pilot đặt: 60/60 test T16
    không dùng pool vẫn qua. Code hiện tại đúng: đã chặn `simulate` và thấy k1, barrier, margin,
    k_track (b4), eta, ka, rho0, kd (b1) và eta, kg, kr, attraction_cap (apf) đều tới controller.
    Nhưng nếu sau này có hồi quy, 64 config b1/b4 sẽ giống hệt nhau mà không test nào báo.
  - should fix, chạy chính (không phải tinh chỉnh): `hocbf.py:158` cùng với `runner.py:146`: B4
    "braking" ở ô a_max = inf (chế độ D006) ném ValueError, nên mọi lượt chạy đều thành dòng
    error. Cần quyết định a_b cho a_max = inf trước thực nghiệm chính, nếu B4 tốt nhất là braking.
  - should fix (spec và code) `src/uavapf/experiments/report.py:102,70`: cặp có lỗi bị loại khỏi
    McNemar và bootstrap, và arrived chỉ lấy trung bình trên các lượt không lỗi. Một config hay
    lỗi vì thế trông tốt hơn thực tế. Nên tính lỗi là "không thành công" trong họ success.
  - should fix `runner.py:329` cùng với `tuning.py:221`: không có khóa file. Hai tiến trình chạy
    cùng một file sẽ ghi trùng dòng; báo cáo từ chối dòng trùng, còn `rank_stage` lặng lẽ giữ
    dòng cuối. Nên cho `rank_stage` từ chối dòng trùng như `report.index_rows`.
  - nit `scripts/make_tuning.py:49,54`: stage 2/validation không kiểm tra commit hay cờ dirty của
    giai đoạn trước, cũng không kiểm digest của file search. Ngoài ra file xếp hạng vẫn được ghi
    dù sau đó việc ghi đè file giai đoạn bị từ chối.
  - nit `runner.py:109`: dòng error ghi `dt` = null (theo ô), dòng thường ghi `sim.dt`.
  - nit `hocbf.py:304`: chỉ xét 8 chướng ngại vật gần nhất; ổn với mật độ hiện tại.
  - nit `src/uavapf/scenarios/generate.py:278,296`: sau khi dịch, không kiểm lại `keep_clear`. Hiện
    vẫn an toàn nhờ bố trí: S4 cách start và slot ≥ 2.5 m, S3 ≥ 5 m.
  - Test vẫn qua dù code sai: `tests/test_t16_tuning_stats.py:367,348` (dòng giống hệt nhau nên
    không bắt được lỗi 1); `:126` (bootstrap chỉ kiểm lo < mean < hi, sai mức tin cậy vẫn qua);
    `tests/test_t16_runner.py:326` (chỉ kiểm biến môi trường BLAS, không kiểm số luồng thật);
    `tests/test_t15a_b4_hocbf.py:285` (chỉ kiểm r > d_min, bỏ qua `pair_margin` vẫn qua);
    `tests/test_t15a_b4_hocbf.py:257` (không kiểm warm start bị đặt lại sau lần giải hỏng).
- Đã kiểm lại và đúng: lực và Hessian của lực hút có giới hạn (−k_a x/q,
  (k_a/q)(I − xxᵀ/(l²q²)), trị riêng k_a/q³ và k_a/q, đơn vị m/s²); dưới tracking, khối này nhân
  với e. Hàng HOCBF và hàng braking (kể cả số hạng độ cong (P − nnᵀ)/(ρ+R) và (‖Δv‖² − ḃ²)/r);
  giải hỏng thì phanh a_max. Thứ tự rút ngẫu nhiên S3/S4 nằm trước nhiễu start. Dòng của runner
  bằng `pilot.one_run`. Lỗi không bao giờ tính là thành công (điểm −1, success = false). Sobol
  khớp khi tính độc lập (apf-05 eta = 0.2925); mỗi chiều phủ đủ 64 tầng; ngân sách 64/64/64. Tính
  tay Wilson 12/16 = (0.50502, 0.89819), McNemar (1, 6) = 16/128, Holm [0.01, 0.04, 0.03, 0.005]
  → [0.03, 0.06, 0.06, 0.02]. Chưa xem kỹ: `scripts/diagnose_stuck.py` và chứng minh chặn năng
  lượng của T13f.
- Verdict (tự review, không thay được Codex): T13f **approve**; T13g **approve**; T15a **approve**
  (mục 2 và 3 là quyết định về công bằng, cần ghi vào bài báo hoặc đổi); T16 **changes requested**
  (mục 1 là blocking).
- Next: sửa mục 1 trước khi tạo stage 2 (một nhiệm vụ nhỏ, người dùng cho phép); người dùng quyết
  định mục 2 và 3 cho B4; Codex review độc lập cả bốn nhiệm vụ.

## 2026-12-23 · T16 runner thực nghiệm, thiết lập tinh chỉnh cùng ngân sách, báo cáo thống kê · Claude → Codex (review)
- Bước 1 (review T13f, T13g, T15a): **bỏ qua vì Claude không phải Codex**. Ba nhiệm vụ đó vẫn cần
  Codex review độc lập (`git diff 799f5c4 49ea148`, src và scripts).
- Done (Đã làm): spec `docs/specs/T16-runner-tuning.md`; gói `src/uavapf/experiments/`:
  - `spec.py`: đọc file YAML (configs × cells × seeds). Khóa lạ, tên tham số lạ, tham số sai
    phương pháp, `d_min` (cố định theo kịch bản) đều là lỗi. Tham số được ép kiểu, rồi dựng thử
    dataclass ngay khi đọc. `config_hash` = sha256 của (method, tham số đầy đủ), 16 ký tự hex.
  - `runner.py`: một lượt chạy **tái hiện đúng** `pilot.py::one_run`.
    - Mỗi dòng JSON gồm: mọi chỉ số pilot, outcome, arrived_fraction, tên config, tham số đầy
      đủ, hash, git commit và cờ dirty, phiên bản gói và numpy/scipy/osqp.
    - Ghi nối từng dòng (flush + fsync) vào `results_root()/experiments/<name>.jsonl`. Chạy
      lại thì bỏ qua dòng đã có; dòng dở cuối file (bị giết giữa chừng) bị cắt bỏ.
    - Từ chối (`MixedResultsError`) nếu commit khác hoặc hash của cùng tên config khác, trừ
      khi có `--allow-mixed`. Seed ≥ 1000 cần `--final`.
    - Lỗi Python thành dòng outcome "error" (success = false, chỉ số null), không dừng lô.
      Tiến trình con chết thì chạy lại riêng từng job đang dở; nếu vẫn chết, ghi "WorkerCrash".
    - BLAS 1 luồng (biến môi trường đặt trước khi import numpy). Pool "spawn" trên mọi OS.
  - `tuning.py`: Sobol trộn (scipy.stats.qmc, `rng = default_rng([sobol_seed, crc32(method)])`),
    `random_base2(6)`. Config k dùng điểm k; điểm 0 bỏ, config 00 = mặc định hiện tại. Giá trị
    làm tròn 4 chữ số có nghĩa. Có xếp hạng giai đoạn, chọn tốt nhất và từ chối giai đoạn chưa đủ.
  - `stats.py` (điểm, Wilson, McNemar chính xác, Holm, bootstrap cặp) và `report.py` (bảng theo
    ô, so sánh cặp, đếm cặp thiếu và cặp lỗi).
  - Script mỏng: `scripts/run_experiment.py FILE.yaml [--workers N] [--dry-run]
    [--allow-mixed] [--final]`, `scripts/make_tuning.py SEARCH --stage 1|2|validation`,
    `scripts/report_experiment.py RESULTS.jsonl --reference NAME`.
  - `configs/tuning/search.yaml`: khoảng và ô đúng như prompt; điểm cố định trước, giống nhau
    cho mọi phương pháp. `configs/experiments/t16-trial.yaml`: lượt thử bước 6.
  - D018 PROPOSED. `docs/plan.md`: T16 trước T14, T13h sau T16 dùng D019, T17 = chạy tinh chỉnh.
  - Không đổi `paper/main.tex`, test cũ, gain, mặc định, hay `scripts/pilot.py`.
- Tests (Kiểm thử): 596/596 đạt (533 cũ + 63 mới; `uv run --offline pytest -q -p
  no:cacheprovider --basetemp .pytest_tmp/codex/t16-full2`, `.venv-codex`); `ruff check .` và
  `ruff format --check .` sạch (91 file).
  - Dòng runner = `pilot.one_run` từng trường (apf preset proposed, b1, b4 k_p = 1; S4 N=5
    seed 3, dt 0,05).
  - Ngắt bằng KeyboardInterrupt sau 2 dòng, cộng một dòng dở: chạy tiếp ra cùng dòng như lô
    không ngắt.
  - Dòng lỗi (S4 ngẫu nhiên N=2: hành lang không khả thi) không dừng lô.
  - Từ chối commit khác, hash đổi, seed ≥ 1000 khi không có `--final`, khóa lạ. Kiểm cả CLI.
  - 1 worker và 2 worker cho dòng giống hệt; worker thấy biến BLAS = "1". Tiến trình con chết
    (`os._exit`) thành dòng WorkerCrash.
  - Sobol: cùng seed thì file giống từng byte, seed khác thì khác. Config 0 là mặc định. Mọi giá
    trị trong khoảng. Mỗi trục rơi vào 63 ô khác nhau (độ rộng 1/64). Config k dùng điểm k. Ngân
    sách bằng nhau.
  - Điểm, Wilson, McNemar, Holm và đếm cặp: khớp giá trị tính tay.
  - Gài lỗi thử, cả 13 lỗi đều bị bắt: điểm của lỗi; trung bình gộp thay vì theo ô; Holm thiếu
    max; McNemar một phía; tâm Wilson; Sobol lệch một điểm; bỏ tie-break e_F; đếm thiếu một phía;
    khóa resume bỏ hash; không cắt dòng dở; gyro_frame bị bỏ qua; biên seed 1000; float không ép
    kiểu.
  - Sửa sau lần chạy full đầu tiên: `test_worker_crash_becomes_an_error_row` fail 1 lần trong
    full suite. Nguyên nhân: `pool.submit` ném `BrokenProcessPool` khi pool vỡ giữa hai lần
    `wait()` (traceback chỉ `process.py:805`, trong `submit`). Đã bắt trường hợp này và mở rộng
    test lên 6 seed.
- Lượt thử bước 6 (S4 ngẫu nhiên, N=5, wedge, a_max = 5, seed 0–15, 48 lượt, 8 worker; dữ liệu
  `C:\Setup\UAV-T16-20261223\experiments\t16-trial.jsonl`). Thành công/va chạm/hết giờ:
  | config | kết quả | agent tới | dự kiến |
  |---|---|---|---|
  | proposed | 12/0/4 | 76/80 | 12/0/4, 76/80 |
  | proposed, eta = 0,5 | 11/0/5 | 75/80 | 11/0/5, 75/80 |
  | b4, deadlock_gain = 1 | 2/0/14 | 63/80 | 2/0/14, 63/80 |
  - **Khớp hoàn toàn** với lượt chạy độc lập của người dùng.
  - Seed 0–7 cũng giống hệt từng lượt (outcome, arrived, khoảng hở, e_F, J_u) với pilot T13g
    (proposed) và T15a (b4 k_p = 1).
  - Không va chạm, không lỗi; 0 lần giải thất bại ở B4. Khoảng hở nhỏ nhất: 0,662 m
    (proposed), 0,567 m (eta 0,5), 0,100 m (b4).
  - Hết giờ: proposed ở seed 0, 2, 6, 11; eta 0,5 thêm seed 9.
  - Báo cáo thử: `t16-trial_report.md`, tham chiếu proposed. b4: success b/c = 10/0, p Holm
    0,0039; Δ arrived −0,162 [−0,200, −0,125]. eta 0,5: 1/0, p = 1; Δ −0,012 [−0,037, 0].
  - Ngắt và chạy tiếp:
    - Giết tiến trình cha sau 13 dòng (18,9 s). Lưu ý: `.venv-codex\Scripts\python.exe` là
      launcher; tiến trình cha thật chết theo, nhưng **8 worker mồ côi vẫn chạy** và Claude đã
      dừng chúng theo PID. Ctrl+C trong console thì đến được mọi tiến trình.
    - Chạy lại cùng lệnh: đọc 13 dòng đã có, chạy 35 lượt còn lại trong 46 s, không trùng
      (48 khóa duy nhất).
  - Các dòng thử mang commit 49ea148 với `git_dirty = true` (code T16 chưa commit). Sau lượt
    thử chỉ sửa nhánh vỡ pool ở trên, nhánh mà lượt thử không đi qua.
- Thời gian (đo khi 8 worker chạy song song): proposed 8,3 s/lượt, eta 0,5 8,9 s, b4 10,4 s
  (S4 N=5). Thông lượng phần chạy tiếp: 35 lượt / 46 s.
  - Ước lượng các ô khác: lấy `wall_s` của pilot cũ (4 worker) nhân hệ số chậm 4 → 8 worker đo
    được (1,31 cho apf, 1,27 cho b4).
  - Giả định chưa kiểm: B1 ≈ 3,5 s/lượt (pilot cũ 0,8–2,8 s nhưng hay va chạm sớm); B4 ở S2
    lấy bằng S1; E-core ≈ 0,6 P-core, nên 16 worker ≈ 1,6× và 20 worker ≈ 1,9× so với 8; hiệu
    suất pool 0,93.
  | giai đoạn | lượt | giờ-worker | 8 worker | 16 worker | 20 worker |
  |---|---|---|---|---|---|
  | 1 (seed 100–103) | 4608 | 8,8 | ~71 phút | ~44 phút | ~37 phút |
  | 2 (seed 104–115) | 1728 | 3,3 | ~27 phút | ~17 phút | ~14 phút |
  | kiểm định (seed 200–231) | 1344 (6 config) | 2,5 | ~20 phút | ~12 phút | ~10 phút |
  | tổng | 7680 | 14,5 | ~2,0 giờ | ~1,2 giờ | ~1,0 giờ |
  Sai số có thể −25 %/+35 % (config xấu hết giờ nhiều thì chạy lâu hơn). Chưa chạy giai đoạn nào.
- Lệnh cho người dùng (PowerShell, từ thư mục repo, cây git sạch, **cả ba giai đoạn cùng một
  commit**):
  ```
  $env:UAVAPF_RESULTS = "D:\UAV-results"   # thư mục ngoài repo
  uv sync
  # Giai đoạn 1: 3 × 64 config × 6 ô × 4 seed = 4608 lượt
  uv run python scripts/make_tuning.py configs/tuning/search.yaml --stage 1
  uv run python scripts/run_experiment.py "$env:UAVAPF_RESULTS\tuning\tuning\stage1.yaml" --dry-run
  uv run python scripts/run_experiment.py "$env:UAVAPF_RESULTS\tuning\tuning\stage1.yaml" --workers 16
  # Giai đoạn 2: 8 config tốt nhất mỗi phương pháp × 6 ô × 12 seed = 1728 lượt
  uv run python scripts/make_tuning.py configs/tuning/search.yaml --stage 2
  uv run python scripts/run_experiment.py "$env:UAVAPF_RESULTS\tuning\tuning\stage2.yaml" --workers 16
  # Kiểm định: tốt nhất + mặc định mỗi phương pháp × 7 ô × 32 seed
  uv run python scripts/make_tuning.py configs/tuning/search.yaml --stage validation
  uv run python scripts/run_experiment.py "$env:UAVAPF_RESULTS\tuning\tuning\validation.yaml" --workers 16
  uv run python scripts/report_experiment.py "$env:UAVAPF_RESULTS\experiments\tuning-validation.jsonl" --reference apf-00
  ```
  - Bị ngắt (Ctrl+C) thì chạy lại đúng lệnh đó.
  - Bảng xếp hạng: `ranking-stage1.csv`, `ranking-stage2.csv` cạnh các file giai đoạn.
  - Không commit giữa lúc ngắt và lúc chạy tiếp (runner sẽ từ chối vì commit khác).
- Open issues:
  - Diff 2738 dòng thêm (src 1350, test 750, script 230, docs và config 410 kể cả mục này),
    vượt xa mục tiêu ~400 của AGENTS.md. Nên review theo file.
  - `paper/main.tex` §"Ablation and statistics" ghi kiểm định Wilcoxon có dấu, kèm Holm và
    bootstrap trung bình. T16 dùng McNemar chính xác (success, collision) và bootstrap cặp cho
    arrived_fraction theo prompt. Paper cần sửa khi chốt (không sửa ở đây).
  - Ước lượng thời gian dựa trên giả định ở trên (B1, B4-S2, E-core). Nên xem dòng tiến độ của
    vài trăm lượt đầu ở giai đoạn 1.
  - Giết tiến trình cha (Task Manager) để lại worker chạy tới hết lượt hiện tại (thấy khi thử).
    Ctrl+C không bị vấn đề này.
  - `--allow-mixed` khi hash đổi sẽ để lại dòng cũ và dòng mới cùng (config, cell, seed); report
    báo lỗi trùng. Config đổi tham số nên đổi tên.
  - D012–D018 đều PROPOSED; code vẫn khác `paper/main.tex` ở D012–D017.
- Commit: T16 là commit chứa mục này: "T16 Add experiment runner, tuning setup and statistics
  report".
- Next: Codex review T13f, T13g, T15a, T16. Người dùng xác nhận D018 rồi chạy giai đoạn 1 (lệnh
  ở trên). Sau đó T13h (D019), T14 (B2), T15 (B3, B5).

## 2026-12-23 · T15a baseline B4: HOCBF-QP tập trung (OSQP) · Claude → Codex (review)
- Lưu ý: T13f, T13g và T15a đều do Claude viết, nên review dưới đây không thật sự độc lập.
- Bước 1, review T13f + T13g (`git diff 799f5c4 1971ada`, chỉ src và scripts, AGENTS.md §7):
  - blocking: không có. should fix: không có.
  - nit: `scripts/pilot.py:68-69` (bản 1971ada) job là tuple vị trí 14 phần tử (nay 16), dễ
    nhầm thứ tự; nên đổi sang dict hoặc dataclass.
  - nit: `scripts/pilot.py:71` (bản 1971ada) với `--static`, cột preset vẫn ghi "proposed"
    nhưng obstacle_damping và gyro_frame không được dùng (APF tĩnh). Nên ghi rõ trong docstring.
  - nit (đã biết): `src/uavapf/scenarios/generate.py:291` chặn theo điểm xuất phát danh nghĩa
    (3/5400 trường hợp không chặn từ điểm thực); `scripts/diagnose_stuck.py:105` chỉ tìm rào
    trên mặt ngang.
  - Dấu và đơn vị: lực trần −k_a x/q và khối Hessian (k_a/q)(I − xxᵀ/(l²q²)) đúng (đã tính lại
    ở T13g). Verdict: **approve**.
- Kiểm bài báo: đọc PDF Wang, Ames, Egerstedt 2017 (T-RO 33(3)), dùng pypdf trong môi trường
  tạm, không thêm vào repo.
  - Eq. (6): h_ij = √(2(α_i + α_j)(‖Δp_ij‖ − D_s)) + Δp_ijᵀΔv_ij/‖Δp_ij‖.
  - Eq. (3): ḣ + γh³ ≥ 0 (κ = γh³).
  - Eq. (7) là cùng hàng đó nhân với ‖Δp‖ (đã tự suy lại). Vật cản dùng 2α_i. Vậy a_b cho vật
    cản và 2a_b cho cặp là đúng như prompt.
  - Khác biệt cần biết: bài báo dùng ‖u_i‖_∞ ≤ α_i (mặt phẳng); ở đây a_b = 0,85 a_max nhỏ hơn
    bán kính nội tiếp hình bát giác (0,878 a_max).
  - Mục VII (deadlock): δ⊥ = k_δ [0 1; −1 0] û_i và được gọi là "nhiễu pháp tuyến về bên trái".
    Đọc theo hàng, ma trận này quay û sang **phải**; chữ trong bài và câu "chuyển động theo
    chiều kim đồng hồ" lại nghĩa là trái. Code dùng trái, (−u_y, u_x), như prompt.
- Done (Đã làm): spec `docs/specs/T15a-b4-hocbf.md`; `src/uavapf/baselines/hocbf.py`:
  - `HOCBFConfig`: mọi hệ số là trường cấu hình. `HOCBFController(slots, obstacles, config,
    path, a_max=...)`, có `nominal`, `build_qp`, `solve` và các bộ đếm calls, failures,
    inaccurate, max_slack, call_time.
  - Nominal: c̈ − ∇U_a (attraction trần, k_a 1, F 2) − 1,6(v − ċ), cộng nhiễu trái trơn
    k_p·exp(−(|v|/0,3)²) khi k_p > 0.
  - QP một lần cho cả đội, đúng hàm mục tiêu và các hàng trong prompt: 8 vật cản gần nhất, mọi
    cặp, slack s_i (cặp dùng s_i + s_j), "hocbf" mặc định với k1 = 1, k2 = 2, có số hạng cong
    vᵀ∇²ρ v; tùy chọn "braking".
  - Giới hạn đầu vào: bát giác 0,95 cos(π/8) a_max và |u_z| ≤ 0,3 a_max, nên
    ‖u‖ ≤ 0,9962 a_max.
  - Một mẫu thưa cố định (giữ số 0 cấu trúc), cập nhật giá trị, warm start; OSQP 1.1.3,
    eps 1e-5, max_iter 4000, polishing tắt.
  - Giải thất bại (trạng thái khác solved / solved inaccurate, hoặc nghiệm không hữu hạn): hãm
    −a_max v/|v| và đặt lại warm start. Không có reset.
  - Từ chối trụ có nắp như APF.
  - `uv add osqp` (pyproject, uv.lock).
  - `scripts/pilot.py`: method `b4`, `--deadlock-gain`, `--barrier`; cột `deadlock_gain`,
    `barrier`, `solver_failures`, `solver_inaccurate`, `max_slack`, `call_ms_swarm` (thời
    gian trung bình **một lần gọi controller cho cả đội**, ms). Bảng tóm tắt in theo các
    method được chọn.
  - D017 PROPOSED; `docs/plan.md`: thêm T15a, T13h dời sau T15a và dùng D018.
- Tests (Kiểm thử): 533/533 đạt, 0 skip (`uv run --offline pytest -q -p no:cacheprovider
  --basetemp .pytest_tmp/codex/t15a-full`, `.venv-codex`); `ruff check .` và `ruff format
  --check .` sạch (79 file). 18 test mới:
  - Xa mọi thứ thì u = u_nom. Mỗi hàng chắn (cầu, trụ, cặp; cả hocbf và braking) khớp b̈, ḃ
    sai phân trên khoảng hở thật, rtol 1e-5.
  - KKT tương đối < 1e-4 và khớp SciPy SLSQP (1e-3) trên trạng thái vừa phải.
  - ‖u‖ ≤ a_max và có chạm giới hạn. Giải thất bại thì hãm.
  - Đối đầu cầu và đối đầu cặp với a_max 2 và 5, cả hai loại chắn: không va chạm, 0 lần thất
    bại. Hai lần chạy mới cho kết quả giống hệt. Kiểm cột pilot.
  - Gài lỗi thử (đều bị bắt): đổi dấu số hạng cong (2 fail); hệ số cặp trên u_j sai dấu
    (6 fail); braking cho cặp dùng a_b thay 2a_b (1 fail); nhiễu deadlock quay phải (1 fail).
- Pilot (b4, random geometry, a_max = 5, wedge; dữ liệu `C:\Setup\UAV-T15a-20261223\pilot\`).
  Thành công/va chạm/hết giờ, số agent tới slot:
  | ô | k_p = 0 | k_p = 1 |
  |---|---|---|
  | S1-medium N=5 / N=10 (seed 16–23) | 8/0/0 · 8/0/0 | 8/0/0 · 8/0/0 |
  | S3-line N=5 / N=10 (seed 0–2) | 3/0/0 · 3/0/0 | 3/0/0 · 3/0/0 |
  | S4 N=5 (seed 0–7) | 0/0/8, tới 28/40 | 0/0/8, tới 30/40 |
  | S4 N=10 (seed 0–7) | 0/0/8, tới 56/80 | 0/0/8, tới 61/80 |
  - **Khớp hoàn toàn** với nguyên mẫu của người dùng (S1 16/0/0, S3-line 6/0/0, S4 0/0/16;
    số agent tới ở S4 khớp cả bốn).
  - Không va chạm: khoảng hở nhỏ nhất 0,100 m (đúng lề), khoảng cách cặp nhỏ nhất 0,638 m,
    bão hòa 0 %.
  - Giải thất bại: 1 lần gọi (k_p = 0, S4 N=10 seed 5), 0 ở k_p = 1; không có "inaccurate";
    slack lớn nhất 6,0e-4.
  - Thời gian một lần gọi cho cả đội: trung bình 0,34 ms (N=5), 0,43–0,46 ms (N=10), tối đa
    0,52 ms. Đo khi 4 tiến trình chạy song song.
  - Thay đổi theo cặp k_p 0 → 1 (chỉ ở S4, đều vẫn hết giờ): tốt lên ở 8 lượt; **xấu đi ở
    1 lượt: S4 N=5 seed 6, 4 → 3 agent tới**.
- Hồi quy và điểm xấu: không có hồi quy với code cũ (B4 là method mới; method cũ không đổi,
  533 test cũ và mới đều đạt). B4 cũng kẹt ở S4 (0/16 thành công) như APF.
- Open issues:
  - Trên trạng thái ngẫu nhiên khắc nghiệt (tốc độ 1,5 m/s, cách vật cản 0,25 m), OSQP đạt
    max_iter = 4000 ở khoảng 15 % (hocbf) và 6 % (braking) số QP. Đó đều là QP có slack hoạt
    động (rào không thỏa được trong giới hạn đầu vào); giải nguội thì hội tụ sau
    4000–17 000 vòng.
  - Trên trạng thái vừa phải: 1/200 mỗi loại chắn. Trong vòng kín: 0 lần thất bại ở 6 lượt
    thử (N = 10); pilot 76 lượt tổng cộng 1 lần gọi thất bại (mỗi lượt 1–2·10⁴ lần gọi).
  - Đổi biến slack σ = √w s (cùng QP) không giúp. Đã giữ đúng eps và max_iter theo prompt,
    không chỉnh.
  - Tùy chọn braking chưa chạy trong pilot (không có trong prompt).
  - Code vẫn khác `paper/main.tex` ở D012–D017 (đều PROPOSED). main.tex §B4 chỉ nói "HOCBF-QP
    lọc formation attraction"; chi tiết (lề, k1, k2, bát giác) cần được đưa vào paper khi chốt.
- Commit: T15a là commit chứa mục này: "T15a Add baseline B4 centralised HOCBF-QP".
- Next: Codex review T13f, T13g, T15a. Người dùng xác nhận D012–D017. Sau đó T13h (D018)
  hoặc B2, B3, B5.

## 2026-12-23 · T13g review T13f, preset "proposed", hình học S3/S4 ngẫu nhiên · Claude → Codex (review)
- Lưu ý: T13f do chính Claude viết, nên review dưới đây **không thật sự độc lập**; Codex nên
  review lại T13f và T13g.
- Bước 1, review T13f (`git diff 799f5c4 881515e`, AGENTS.md §7):
  - Tự tính lại: ∇U_a = k_a x/q, ∇²U_a = (k_a/q)(I − xxᵀ/(l²q²)), trị riêng k_a/q³ (dọc x) và
    k_a/q (ngang), nằm trong (0, k_a]; |lực| = F|x|/√(l² + |x|²) < F. Code `apf.py` khớp, dấu
    và đơn vị đúng. Đồng nhất thức dW/dt đúng (D_pair e = D_pair v vì khối cặp chỉ thấy
    v_i − v_j; U_r dùng slot cuối nên không phụ thuộc t). Bước 2 và 3 đúng, hằng số
    1,4017 và 1,3167 m²/s³ đúng với k_d = 1,5, k_r = 0,1, k_a = 1. Tính compact đúng:
    U_a ≥ F(|x| − l), h(g) tăng nên h(g) ≥ h(g_min) > 0 giữ rào vật cản. Đã tính lại độc lập
    W̄ và lề S1: khớp, trừ một chỗ làm tròn (dưới).
  - blocking: không có.
  - should fix: `docs/decisions.md:9-10` (D015, bản 881515e) gán việc giảm va chạm 5 → 1 và 3 → 0 cho
    attraction_cap, nhưng (c) đổi cùng lúc goal_cap 3 → 1,5 và cap ∞ → 2, nên chưa tách được
    tác dụng của cap. **Đã sửa câu chữ** ở T13g.
  - nit: `docs/paper-notes.md:247` lề vật cản N = 5, R = 1,5 là 0,0944 m nhưng ghi 0,095 (cận
    dưới bị làm tròn lên). Đã sửa thành 0,094; mục T13f trong handoff giữ số cũ, đính chính ở đây.
  - nit: `scripts/diagnose_stuck.py:105` rào thoát chỉ tìm trên mặt ngang. Đúng cho S1 (trụ
    đứng), có thể quá lớn với cầu (S2, S3-line) nếu sau này dùng ở đó.
  - nit: `scripts/pilot.py` `--dt` cũng làm dày mẫu quỹ đạo lưu (log_every tính theo bước), nên
    các lượt dt = 0,0025 ở bước 6 của T13f kiểm va chạm dày gấp 4. Không đổi kết luận.
  - Verdict: **approve**.
- Done (Đã làm): spec `docs/specs/T13g-preset-random-geometry.md`.
  - `src/uavapf/control/presets.py` (chỗ duy nhất định nghĩa preset): `LawPreset`, `PRESETS`
    (chỉ đọc), `law_preset()`. "proposed" = goal_cap 1,5, attraction_cap 2,0, obstacle_damping
    và gyro_frame "absolute". Export từ `uavapf.control`. Mặc định không đổi.
  - `GeneratorParams.random_geometry` (mặc định False) và các khoảng `rg_*`. Rút từ rng của kịch
    bản, trước nhiễu điểm xuất phát, đúng thứ tự trong prompt; dựng bằng `_s3`/`_s4` cũ rồi dịch
    (dx, dy). `_s4` có thêm tham số `corridor` (None = như cũ). S3 rút lại tối đa 200 lần đến khi
    một đường thẳng từ điểm xuất phát danh nghĩa bị chặn; S4 báo ValueError nếu
    0,8 W ≤ max(3, 0,5 W).
  - `scripts/pilot.py`: `--preset proposed` (dùng chung với `--goal-cap`, `--attraction-cap`,
    `--obstacle-damping` hoặc `--gyro-frame` thì lỗi argparse, mã 2), `--random-geometry`; cột
    `preset`, `random_geometry`, `arrived_fraction` (≤ EPS_P như success; RunMetrics không đổi).
    Không có cờ mới thì lượt chạy như cũ; tên file thêm `_proposed`, `_randgeo`.
  - D016 PROPOSED; `docs/plan.md` thêm dòng T13c–T13h. D012–D016 vẫn PROPOSED.
- Tests (Kiểm thử): 515/515 đạt, 0 skip (`uv run --offline pytest -q -p no:cacheprovider
  --basetemp .pytest_tmp/codex/t13g-full`, `.venv-codex`); `ruff check .` và `ruff format
  --check .` sạch (76 file). 102 test mới:
  - Digest vàng của 23 tổ hợp (kịch bản, biến thể, đội hình) × N 5, 10 × seed 0, 3, 7, chụp ở
    881515e, được tái tạo khi tắt. Khi bật, S1, S2, S5 không đổi còn S3, S4 đổi.
  - 200 seed × wedge/line/grid × N 5, 10, 20 cho S3-line, S3-u, S4: vật cản khác nhau giữa các
    seed, điểm xuất phát và slot cách vật cản ≥ 1 m, giá trị rút nằm trong khoảng, hành lang
    S4 hẹp hơn đội hình.
  - Tái lập độc lập thứ tự rút, kể cả p0 ngay sau đó. Preset cho cùng lệnh điều khiển với tùy
    chọn tường minh (tracking và tĩnh). Kiểm CLI và arrived_fraction.
  - Gài lỗi thử (mỗi lỗi làm ít nhất một test fail): đảo thứ tự dx/dy; sai dấu khi dịch; thêm
    một lần rút ở S1 khi bật; preset gyro "relative".
- Pilot (preset proposed, random geometry, APF, a_max = 5, seed 0–7, wedge; dữ liệu
  `C:\Setup\UAV-T13g-20261223\pilot\pilot_proposed_randgeo.csv`). Thành công/va chạm/hết giờ:
  | ô | N = 5 | N = 10 | số agent tới slot |
  |---|---|---|---|
  | S3-line | 8/0/0 | 8/0/0 | 40/40 · 80/80 |
  | S3-u | 0/0/8 | 0/0/8 | 0/40 · 0/80 |
  | S4 | 5/0/3 | 0/0/8 | **37/40 · 67/80** |
  **Khớp hoàn toàn** với lượt chạy độc lập của người dùng (cả số agent tới ở S4). Không va chạm:
  khoảng hở nhỏ nhất 0,638 m, khoảng cách cặp nhỏ nhất 0,904 m, bão hòa tối đa 1,2 % thời gian,
  tốc độ tối đa 2,80 m/s. S4 hết giờ: seed N = 5 là 0, 2, 6 (4/5 agent tới); N = 10 cả 8 seed
  (8–9/10 tới). S3-u: không agent nào tới, đúng như bẫy lõm dự kiến.
- Hồi quy và điểm xấu: không có hồi quy (mặc định giữ bit-for-bit, kiểm bằng digest vàng).
  Điểm yếu đã biết: S3-u 0 % và S4 N = 10 0 % thành công với preset; trần attraction không gỡ
  được bẫy lõm.
- Open issues:
  - Từ điểm xuất phát **thực** (có nhiễu 0,2 m), một va chạm sượt có thể không còn chặn: 3/5400
    trường hợp, đều là S3-line đội hình line (seed 60, 8, 168 với N = 5, 10, 20). Generator chặn
    theo điểm danh nghĩa như prompt. Nếu muốn chặn theo điểm thực thì cần thêm biên an toàn khi
    kiểm (người dùng quyết). Pilot wedge seed 0–7 không gặp.
  - T13h (prompt trước) xin "D016" cho push_cap, nhưng D016 nay là hình học ngẫu nhiên; T13h
    nên dùng **D017**.
  - Code vẫn khác `paper/main.tex` ở D012–D016 (đều PROPOSED).
- Commit: T13g là commit chứa mục này: "T13g Review T13f, add proposed preset and random
  S3/S4 geometry".
- Next: Codex review T13f và T13g. Người dùng xác nhận D012–D016. Sau đó làm T13h, xuất phát
  từ commit T13g.

## 2026-12-23 · T13f attraction có trần, biên năng lượng tuyến tính, rào thoát đúng · Claude → Codex (review)
- Lưu ý: Claude viết và tự review T13c–T13f; Codex nên review độc lập, nhất là T13f.
- Bước 0, review T13c–T13e (AGENTS.md §7):
  - blocking: không có.
  - should fix: `scripts/diagnose_stuck.py` (bản T13d/T13e) dùng `line_barrier_*` = max ΔU
    trên nửa đường, không phải rào thoát. **Đã sửa ở T13f bước 4** (rào minimax trên lưới).
  - nit: `src/uavapf/control/tracking.py:18` import hàm riêng `_cross` từ `apf.py`.
  - nit: `src/uavapf/control/apf.py:116` docstring `goal_factor` chỉ nói trường hợp n = 3 tại
    g = 0; với n = 4 thì b(0) = n(n−2) hữu hạn (code đúng, chỉ thiếu tài liệu).
  - nit: `scripts/diagnose_stuck.py:195` `slots_at(t_end)` khác "slot cuối" của spec khi lượt
    dừng trước T; `docs/paper-notes.md:120` đoạn reset T13d vẫn mơ hồ ("built from").
  - nit cũ còn nguyên (xem mục T13e): `src/uavapf/scenarios/run.py:121`, tên file pilot
    static/relative, `tests/test_t13c_damping_frame.py:247` `importorskip("yaml")` thừa.
  - Dấu/đơn vị: kiểm lại, đúng. Verdict: **approve**.
  - Đã chạy 393/393 test, ruff check, ruff format --check: sạch. Đã commit riêng
    `799f5c4` "T13c-T13e Fix tracking damping, add safety bound and goal cap" và push
    (`7562281..799f5c4 main -> main`, remote đã kiểm đúng `tvtuan632004/uav-swarm-apf`, nhánh main).
- Done (Đã làm): spec `docs/specs/T13f-capped-attraction.md`; `APFConfig.attraction_cap = F`
  (m/s², mặc định inf): U_a = k_a l²(√(1 + |x|²/l²) − 1), l = F/k_a, lực −k_a x/q, khối
  attraction của D là Hessian đúng (k_a/q)(I − xxᵀ/(l²q²)); F = inf chạy đúng nhánh code cũ
  (bit-for-bit). `diagnose_stuck.py`: rào thoát minimax thật (lưới ngang 4 cm, ±5 m, agent khác
  cố định, Dijkstra nút cổ chai tới ô đầu tiên có U < U0; lưới được đối chiếu với `potential()`
  tại 8 điểm, sai lệch tương đối ≤ 1e-7, không thì dừng). `pilot.py`: `--attraction-cap`,
  `--seed-start`, `--dt`, cột `attraction_cap`, `dt`. Biên PROPOSED và ghi chú "safety-first"
  trong `docs/paper-notes.md`; D015 PROPOSED; ghi chú thay thế trong spec T13d. Không đổi mặc
  định, gain, reset, test cũ, `paper/main.tex`.
- Toán (bước 2): bất đẳng thức W(t) ≤ W(0) + N((K_d + K_r k_a)v̄ + ā)²/(4K_d)·t + N F L(t)
  **đúng** (F hữu hạn, obstacle_damping = gyro_frame = "absolute", không bão hòa); mọi bước và
  dấu đã kiểm, dùng 0 ⪯ ∇²U_a ⪯ k_a I và dU_a/dt = ∇U_a·(v − ċ), |∇U_a| < F. Có cách chặn chặt
  hơn (1,317 thay 1,402 m²/s³ mỗi agent, gain mặc định) ghi trong paper-notes, không dùng. Tính compact: U_a
  giờ chỉ tăng tuyến tính, U_a ≥ F(|x| − l), nên |x_i| ≤ l + W̄/F, tập mức vẫn bị chặn; kết luận
  giữ nguyên. Lề S1 (F = 2): N = 5 W̄ ≈ 429 m²/s², cặp ≥ 0,566 m, vật cản ≥ 0,121–0,249 m
  (R = ∞) / 0,095–0,111 m (R = 1,5); N = 10 W̄ ≈ 1,02e3, cặp ≥ 0,551 m, vật cản ≥ 0,098–0,182 m
  / 0,074–0,084 m. (T13e không trần: 2,48e3 / 6,67e3.)
- Tests (Kiểm thử): 413/413 đạt, 0 skip (`uv run --offline pytest -q -p no:cacheprovider
  --basetemp .pytest_tmp/codex/t13f-full`, với `.venv-codex`); `ruff check .`, `ruff format
  --check .` sạch (73 file). 20 test mới: gradient/Hessian vs sai phân trung tâm, |lực| < F,
  trị riêng Hessian trong [0, k_a], cực tiểu duy nhất tại slot, gần slot = k_a x, F lớn → bậc
  hai. Biên tốc độ (bước 3, 3000 trạng thái, tới 21 m sau slot, vận tốc xấu nhất chính xác):
  không vượt ở trạng thái nào, đạt 78–85 % biên (R = ∞ và 1,5). Gài lỗi thử: damping attraction
  = k_a v → 3 test fail; lực không trần → 12 test fail.
- Chẩn đoán (bước 4; S1, n = 5 và 10, seed 0–2, mặc định; dữ liệu
  `C:\Setup\UAV-T13f-20261223\diagnose_stuck\`): 22 agent kẹt, rào thoát **0,340–44,778
  m²/s², trung vị 4,191**, đúng như dự kiến (0,34–44,8, trung vị 4,2). Điểm thấp hơn đầu tiên
  cách 0,63–4,24 m (trung vị 1,22 m); cả 22 đều tìm thấy trong ±5 m. kick_energy = 0,125 m²/s²
  nhỏ hơn rào ở 22/22 agent (2,7–358 lần, trung vị ~34 lần), nên reset không thể đẩy agent qua
  rào. Các câu rút lại ở mục T13e giờ đã có số đúng.
- Pilot (bước 5; APF; dữ liệu `C:\Setup\UAV-T13f-20261223\pilot\`). (b) goal_cap = 3 + gyro
  absolute, không trần; (c) goal_cap = 1,5 + gyro absolute + attraction_cap = 2.
  Thành công/va chạm/hết giờ:
  | ô | (b) | (c) |
  |---|---|---|
  | S1 a_max=3 N=5 seed 16–31 | 9/2/5 | 11/0/5 |
  | S1 a_max=3 N=10 seed 16–31 | 7/3/6 | 11/1/4 |
  | S1 a_max=5 N=5 seed 16–31 | 9/1/6 | 11/0/5 |
  | S1 a_max=5 N=10 seed 16–31 | 7/2/7 | 11/0/5 |
  | S2 N=5 / N=10 (seed 0–2, a_max=5) | 2/0/1 · 3/0/0 | 2/0/1 · 3/0/0 |
  | S3-line N=5 / N=10 | 3/0/0 · 3/0/0 | 3/0/0 · 3/0/0 |
  | S3-u N=5 / N=10 | 0/0/3 · 0/0/3 | 0/0/3 · 0/0/3 |
  | S4 N=5 / N=10 | 3/0/0 · 0/0/3 | 3/0/0 · 0/0/3 |
  | Tổng S1 a_max=3 (32) | 16/5/11 | **22/1/9** |
  | Tổng S1 a_max=5 (32) | 16/3/13 | **22/0/10** |
  | Tổng S2–S4 (24) | 14/0/10 | 14/0/10 (giống từng lượt) |
  Va chạm (b), S1 (hở = khoảng hở vật cản, cặp = khoảng cách cặp nhỏ nhất, bh = tỉ lệ bão hòa):
  a_max=3 N=5 seed 21 (hở +0,561, **cặp 0,4889**, bh 0,055); a_max=5 N=5 seed 24 (hở −0,0182,
  cặp 1,471, bh 0,018); a_max=3 N=5 seed 31 (hở −0,0014, cặp 1,389, bh 0,084); a_max=5 N=10
  seed 16 (hở −0,0071, cặp 0,933, bh 0,024); a_max=3 N=10 seed 21 (hở −0,0037, cặp 1,124, bh
  0,018); a_max=5 N=10 seed 23 (hở −0,0120, cặp 1,092, bh 0,012); a_max=3 N=10 seed 29 (hở
  +0,231, **cặp 0,4991**, bh 0,059); a_max=3 N=10 seed 31 (hở −0,0114, cặp 0,836, bh 0,073).
  Va chạm (c): a_max=3 N=10 seed 25 (hở −0,0013, cặp 0,764, bh 0,055).
  (b) → (c) ở S1: 10 hết giờ → thành công, 4 va chạm → thành công, 4 va chạm → hết giờ,
  1 thành công → hết giờ, 1 thành công → va chạm.
- Bước 6 (năm ca va chạm của T13e):
  | ca | a_max = ∞, dt = 0,01 | a_max = 5, dt = 0,0025 |
  |---|---|---|
  | (a) N=5 seed 13 | hết giờ (hở 0,909, cặp 0,818) | va chạm (hở −0,0059) |
  | (a) N=10 seed 12 | hết giờ (hở 1,009, cặp 0,907) | va chạm (cặp 0,4984) |
  | (a) N=10 seed 13 | hết giờ (hở 1,004, cặp 0,820) | va chạm (cặp 0,4989) |
  | (b) N=5 seed 15 | hết giờ (hở 0,643, cặp 1,029) | va chạm (cặp 0,4953) |
  | (b) N=10 seed 0 | hết giờ (hở 0,629, cặp 1,425) | va chạm (hở −0,0018) |
  Kết luận: **nguyên nhân là bão hòa**, không phải bước tích phân. Bỏ a_max thì cả 5 ca hết va
  chạm, nhưng cả 5 vẫn hết giờ. dt nhỏ hơn chỉ làm độ xâm phạm nông hơn (vd −0,0374 → −0,0059 m)
  mà không cứu được ca nào. Lưu ý: a_max = ∞ đổi cả quỹ đạo, nên đây là "bão hòa là điều kiện
  cần" chứ không chỉ ra bước bão hòa nào gây ra.
- Bước 7: đã ghi vào paper-notes rằng phân bổ "safety-first" làm tăng va chạm từ 8 lên 18/32
  ở a_max = 3. Đây là **số người dùng báo**, Claude không tái lập, không có code trong repo.
- Hồi quy và điểm xấu (báo đủ):
  - (c) so với (b): S1 a_max=3 N=10 seed 25 **thành công → va chạm**; S1 a_max=3 N=5 seed 24
    thành công → hết giờ.
  - (c) đến chậm hơn. Thời gian hoàn thành trung bình trên các lượt thành công ở cả hai:
    S1 28,2 → 30,2 s (30 lượt), S2 33,7 → 37,3 s, S3-line 27,9 → 33,5 s, S4 N=5 28,2 → 39,8 s.
  - (b) trên seed 16–31 tệ hơn nhiều so với seed 0–15 ở T13e (a_max=5: 16/3/13 so với 27/2/3),
    nên kết quả T13e của (b) là lạc quan do seed. a_max = 3 làm (b) tệ thêm (5 va chạm).
  - S3-u (cả hai N) và S4 N=10 vẫn hết giờ ở cả (b) lẫn (c); trần attraction không giúp.
  - Lượt (b) thành công ở S1 có khoảng hở nhỏ nhất chỉ 0,013 m; ở (c) là 0,087 m.
  - Biên năng lượng chỉ áp dụng khi không bão hòa, mà mọi va chạm đều cần bão hòa (bước 6).
- Commit: bước 0 là `799f5c4` (đã push). T13f là commit chứa mục này: "T13f Add capped
  attraction and linear energy bound".
- Open issues: code khác `paper/main.tex` ở D012–D015 (đều PROPOSED, mặc định chưa đổi). Chưa
  có luật nào an toàn khi bão hòa. B2–B5 chưa có.
- Next: Codex review độc lập T13f (bắt đầu từ dấu/đơn vị của lực và khối Hessian attraction).
  Người dùng quyết mặc định cho D013–D015. Chỉ chạy lớn hơn sau khi quyết, và cần xử lý bão hòa
  (ví dụ giới hạn tốc độ tiếp cận) trước khi viết lại định lý an toàn trong paper.

## 2026-12-23 · T13e goal_cap, gyro khung tuyệt đối, biên năng lượng dùng được · Claude → Codex (review)
- Lưu ý: Claude viết T13c, T13d, T13e và tự review ở đây; Codex nên review độc lập cả ba.
- Review T13c + T13d (AGENTS.md §7):
  - blocking: không có.
  - should fix: `scripts/diagnose_stuck.py:86` (và dòng 87) `line_barrier_minus/plus` là max
    ΔU trên cả nửa đường, không phải rào tới điểm thấp hơn gần nhất; vì vậy câu trong mục T13d
    (`docs/handoff.md:56`) "rào thế rẻ nhất 12,9–1,1e3 m²/s², ≥ 100 lần cú hích" và "18/22 …
    phải vượt rào đó" **không được chứng minh** (phía "rẻ nhất" có thể không dẫn tới điểm thấp
    hơn; max có thể nằm sau điểm thấp). Rút lại hai câu đó; cần thêm cột rào tới điểm thấp đầu
    tiên mỗi phía rồi chạy lại chẩn đoán (chưa làm).
  - should fix: `docs/handoff.md:69` và D012 nói "va chạm chỉ hết ở S1–S4": chỉ đúng với seed
    0–2. Đã đính chính ở mục ngay dưới, xác nhận bằng pilot T13e.
  - nit: `scripts/diagnose_stuck.py:120` dùng `slots_at(t_end)`, spec nói "slot cuối"; chỉ khác
    khi lượt dừng trước T (va chạm sớm).
  - nit: `docs/paper-notes.md:119` đoạn reset của mệnh đề T13d mơ hồ ("built from"); dạng
    chính xác ở mục T13e (cộng tổng bước nhảy vào W(0) + At).
  - nit (từ T13d, còn nguyên): `src/uavapf/scenarios/run.py:121` kiểu Optional;
    `scripts/pilot.py` tên `pilot_static_relative.csv`; `importorskip("yaml")` thừa.
  - Dấu/đơn vị: kiểm lại; −K_r D(·), v chỉ vào khối vật cản, đồng nhất thức dW/dt T13d đúng.
  - Verdict: **approve** (kèm hai should-fix tài liệu ở trên).
- Done (Đã làm): spec `docs/specs/T13e-goal-cap-gyro.md`; `APFConfig.goal_cap` (mặc định inf)
  với h(g) = gⁿ/(1 + (g/R)ⁿ) trong thế, lực và Hessian đầy đủ (cả h''), hàm
  `uavapf.control.apf.goal_factor`; R = inf chạy đúng nhánh code cũ (bit-for-bit);
  `TrackingController(..., gyro_frame="relative" | "absolute")` (mặc định relative, ω không đổi);
  pilot thêm `--goal-cap --gyro-frame --scenarios --methods --a-max --tag` và cột `goal_cap`,
  `gyro_frame`; refinement PROPOSED trong `docs/paper-notes.md`; D013, D014 PROPOSED. Không đổi
  mặc định, gain, reset, test cũ, `paper/main.tex`. Không commit/push.
- Toán (bước 4 prompt): cả hai bất đẳng thức **đúng**, mọi bước đã kiểm:
  dW/dt ≤ A + |ċ|√(2Nk_aW), A = N(Kv̄ + ā)²/(4K); √W(t) ≤ √(W(0) + At) + √(Nk_a/2)·L(t)
  (so sánh chặt bằng ε). Với S1 (W(0) thật 0,4–1,5): W̄ ≈ 2,48e3 (N=5), 6,67e3 (N=10) m²/s²
  thay cho e^{340}; khoảng cách cặp ≥ 0,538 / 0,528 m; khoảng hở vật cản ≥ 0,072–0,130 /
  0,055–0,083 m (R = ∞) và 0,065–0,090 / 0,049–0,062 m (R = 3). goal_cap làm biên vật cản
  **nhỏ hơn** (h ≤ gⁿ). Chỉ đúng khi **không bão hòa**; pilot dùng a_max = 5 nên không áp dụng.
- Tests (Kiểm thử): 393/393 đạt, 0 skip (`uv run --offline pytest -q -p no:cacheprovider
  --basetemp .pytest_tmp/codex/t13e-4`); `ruff check .`, `ruff format --check .` sạch. Gài lỗi
  thử: bỏ số hạng h'' → 8 test fail; sai h' → 16 fail. Biên năng lượng (3000 trạng thái, khoảng
  hở 1,0–1,95 m, sau slot tới ~20 m): "absolute" không vượt ở trạng thái nào (R = ∞ và 3);
  "relative" vượt ở 216/3000 (R = ∞) và 2831/3000 (R = 3) tại vận tốc xấu nhất; vận tốc ngẫu
  nhiên chỉ 0/3000 và 5/3000 (đúng như prompt: ngẫu nhiên không tách được hai luật).
- Pilot (APF, a_max = 5; dữ liệu `C:\Setup\UAV-T13e-pilot-20261223\pilot\`). (a) mặc định,
  (b) goal_cap = 3 + gyro absolute. Thành công/va chạm/hết giờ:
  | ô | (a) | (b) |
  |---|---|---|
  | S1 N=5 seed 0–7 | 2/0/6 | 7/0/1 |
  | S1 N=5 seed 8–15 | 3/1/4 | 7/1/0 |
  | S1 N=10 seed 0–7 | 2/0/6 | 5/1/2 |
  | S1 N=10 seed 8–15 | 1/2/5 | 8/0/0 |
  | S2 N=5 / N=10 (0–2) | 2/0/1 · 3/0/0 | 2/0/1 · 3/0/0 |
  | S3-line N=5 / N=10 | 3/0/0 · 3/0/0 | 3/0/0 · 3/0/0 |
  | S3-u N=5 / N=10 | 0/0/3 · 0/0/3 | 0/0/3 · 0/0/3 |
  | S4 N=5 / N=10 | 3/0/0 · 0/0/3 | 3/0/0 · 0/0/3 |
  | Tổng S1 (32) | 8/3/21 | **27/2/3** |
  | Tổng S2–S4 (24) | 14/0/10 | 14/0/10 |
  Va chạm (a): S1 N=5 seed 13 (khoảng hở −0,0374 m, cặp 1,182 m); N=10 seed 12 (hở 1,220,
  **cặp 0,4761 m < d_min**); N=10 seed 13 (hở 0,990, **cặp 0,4938 m**). Va chạm (b): S1 N=5
  seed 15 (hở 0,283, **cặp 0,4959 m**); N=10 seed 0 (**hở −0,0142 m**, cặp 1,426). Mọi lượt va
  chạm đều có bão hòa hoạt động 1,2–6 % thời gian.
- **Thoái lui của (b) so với (a):** S1 N=5 seed 15 hết giờ → **va chạm** (cặp); S1 N=10 seed 0
  hết giờ → **va chạm** (vật cản, chính là ca va chạm T13b cũ); S1 N=10 seed 4 thành công →
  **hết giờ**. Cải thiện: 17 hết giờ → thành công, 3 va chạm → thành công. S2–S4: outcome giữ
  nguyên nhưng 24/24 quỹ đạo khác; S3-u vẫn 0/6, S4 N=10 vẫn 0/3.
- Open issues (Vấn đề còn mở): (1) va chạm còn lại đều có bão hòa: chưa biết do bão hòa hay do
  RK4; nên chạy lại riêng S1 N=10 seed 0 với a_max = ∞ (chưa làm, ngoài phạm vi prompt). (2)
  Chưa có kết quả an toàn nào khi bão hòa. (3) Biên √W chưa qua chủ paper. (4) D012–D014
  PROPOSED; mặc định chưa đổi. (5) Thanh barrier của chẩn đoán T13d cần sửa (should fix trên).
- Next (Tiếp theo): Codex review T13c–T13e; người dùng chạy `scripts\setup.cmd` (mong đợi 393
  test) rồi commit; quyết D013/D014 và bước kiểm tra bão hòa trước khi đổi mặc định.

## 2026-12-23 · Đính chính: "không va chạm ở S1–S4" · Claude
- "Không va chạm ở S1–S4" (mục T13c, đính chính T13c, D012) chỉ đúng với các seed đã chạy
  (0–2). Với luật T13c (mặc định hiện tại), S1-medium, a_max = 5, N = 5 và 10, seed 8–15 cho
  **3 va chạm / 16 lượt**: đã xác nhận ở pilot T13e (N=5 seed 13; N=10 seed 12, 13).
- Rút lại hai câu về rào thế trong mục T13d (xem review ở mục trên).

## 2026-12-23 · T13d review T13c, an toàn khi tracking, chẩn đoán kẹt · Claude → Codex (review)
- Lưu ý: Claude vừa viết T13c vừa review nó ở đây (tự review); Codex nên review độc lập
  cả T13c lẫn T13d.
- Review T13c theo spec (AGENTS.md §7):
  - blocking: không có.
  - should fix: `docs/handoff.md:34` (mục T13c) "Chỉ S1 đổi; B1, S2–S5 giống hệt từng lượt"
    sai: so mọi cột CSV (trừ wall_s), 48/48 lượt APF ở S1–S4 khác nhau; chỉ B1 và S5 giống
    hệt. Đã đính chính ở mục ngay dưới.
  - should fix: `docs/handoff.md:55` "S5 N=10 vẫn va chạm" thiếu: S5-swap N=5 cũng va chạm
    (2 lượt, a_max=5). Đã đính chính.
  - nit: `src/uavapf/scenarios/run.py:121` `run_outcome(result.metrics)` nhận kiểu
    `RunMetrics | None` (luôn có giá trị khi chạy, chỉ là kiểu chưa chặt).
  - nit: `scripts/pilot.py:120` `--static --obstacle-damping relative` ghi
    `pilot_static_relative.csv` dù kịch bản tĩnh bỏ qua công tắc (kết quả giống absolute).
  - nit: `tests/test_t13c_damping_frame.py:247` `importorskip("yaml")` thừa (yaml là
    dependency).
  - Dấu và đơn vị: damping vào với −K_r; chỉ khối vật cản nhận v (m/s); khối hút nhận e,
    khối cặp bất biến với ċ chung. Đúng spec.
  - Verdict: **approve** (hai lỗi tài liệu đã đính chính trong lượt này).
- Done (Đã làm): spec `docs/specs/T13d-tracking-safety.md`; mệnh đề PROPOSED "Safety under
  a moving centre" trong `docs/paper-notes.md`; test `tests/test_t13d_tracking_energy.py`
  (7 test); script `scripts/diagnose_stuck.py`. Không đổi controller, gain, reset, test cũ,
  `paper/main.tex`. Không commit/push.
- Mệnh đề: công thức dW/dt trong prompt **đúng, mọi dấu đã kiểm** (tay + số). Bound
  dW/dt ≤ a + bW với a, b ghi trong paper-notes; b = 2 + 3,3K với gain mặc định
  (K = số vật cản cùng lúc trong ρ0). Kết luận W hữu hạn trên [0, T] ⇒ không va chạm, rồi
  Theorem 1 cho t ≥ T (W(T) = V(T)). Giả thiết: không bão hòa, không kẹp contact_eps (luật
  liên tục chính xác), slot CUỐI hợp lệ, T hữu hạn, vật cản tĩnh, reset hữu hạn. Hạn chế
  (mâu thuẫn ngầm với kỳ vọng "an toàn có biên"): biên chỉ định tính, e^{bT} ≈ e^{340} với
  K = 3, T = 28,5 s; biên dùng được chỉ là hậu nghiệm với c = W(T). Luật "relative" hỏng ở
  bước Grönwall: số dư (K_r v̄²/4)‖[Q]_+‖ ~ W^{5/3}, siêu tuyến tính.
- Tests (Kiểm thử): 346/346 đạt, 0 skip (`uv run --offline pytest -q -p no:cacheprovider
  --basetemp .pytest_tmp/codex/t13d-2`, `.venv-codex`); `ruff check .`, `ruff format
  --check .` sạch. Đồng nhất thức khớp sai phân trung tâm trên 3000 trạng thái, sai số tương
  đối lớn nhất 1,7e-7 (ngưỡng 1e-6); đảo dấu bất kỳ một số hạng bị phát hiện ở
  2099–3000/3000 trạng thái. Luật mới không vượt bound ở trạng thái nào; luật relative
  vượt ở 172/3000, lớn nhất 3,1e7 m²/s³.
- Chẩn đoán (chỉ S1-medium, N = 5 và 10, seed 0–2, a_max = 5; dữ liệu ngoài repo
  `C:\Setup\UAV-T13d-diagnose-20261223\diagnose_stuck\S1-medium_amax5_absolute.csv`):
  - 22 UAV kẹt trong 6 ca (N=5: 3, 1, 2; N=10: 3, 5, 8), cách slot cuối 6,8–21,8 m
    (trung vị 16,3 m). Không ca nào va chạm.
  - Đều là cân bằng thật: tốc độ ≤ 3e-8 m/s, ‖∇U‖ ≤ 1,8e-7 m/s²; trị riêng Hessian 3×3 đều
    dương (nhỏ nhất 1,05–12,2 1/s²) ⇒ cực tiểu địa phương chặt theo tọa độ của UAV đó.
  - Khoảng hở 1,05–1,32 m, 2–3 cây trong ρ0. Ước lượng một trụ: cân bằng φ′(ρ)g² = k_a g
    cho ρ* = 1,09 / 1,16 / 1,24 / 1,29 m với g = 7 / 10 / 16 / 22 m, khớp số đo. **Giả
    thuyết (chưa kiểm khe giữa các cây):** hệ số g^n của T1, đo tới slot cuối (D010),
    phóng to bán kính hiệu dụng của cây khi UAV còn xa đích, nên khe hẹp thành tường.
  - Reset: cả 22 UAV dùng hết 5 lần, cách nhau ~2 s (dwell), lần đầu ở 12,1–30,8 s;
    13/22 dùng hết trước khi quỹ đạo tham chiếu dừng. Dịch chuyển trong 1,9 s sau reset
    0,036–0,204 m (trung vị 0,050): UAV quay về đúng cực tiểu cũ. Năng lượng cú hích
    ½Δ² = 0,125 m²/s²; rào thế rẻ nhất dọc đường ngang ⟂ pháp tuyến (±3 m) 12,9–1,1e3
    (trung vị 36,2) m²/s², tức ≥ 100 lần cú hích (chỉ dọc một đường, là cận trên của rào
    thật). 18/22 có điểm U thấp hơn trong ±3 m nhưng phải vượt rào đó.
- Open issues (Vấn đề còn mở): (1) mệnh đề chưa qua chủ paper; có bão hòa thì không còn
  đúng. (2) Kẹt S1 là cực tiểu của U, reset hiện tại quá yếu và dùng hết quá sớm; kiểm giả
  thuyết g^n bằng đo khe giữa cây hoặc chạy ablation n/g, chưa làm. (3) Chẩn đoán chưa chạy
  a_max = ∞ (prompt không yêu cầu). (4) D012 vẫn PROPOSED.
- Next (Tiếp theo): Codex review T13c + T13d; người dùng chạy `scripts\setup.cmd` (mong
  đợi 346 test) rồi commit; sau đó quyết Q5 (quy tắc thoát kẹt) dựa trên chẩn đoán này.

## 2026-12-23 · Đính chính mục T13c · Claude
- Chỉ B1 và S5 giống hệt từng lượt giữa luật cũ và mới (so mọi cột CSV trừ wall_s). Quỹ
  đạo APF ở S2–S4 đã đổi (48/48 lượt APF S1–S4 khác số liệu); chỉ outcome của S2–S4 giữ nguyên.
- Va chạm chỉ hết ở S1–S4. S5 vẫn có 8 lượt APF va chạm ở a_max = 5 (S5-groups N=10: 3;
  S5-swap N=5: 2; S5-swap N=10: 3) và 3 ở a_max = ∞ (S5-groups N=10); không đổi so với luật cũ.
- "S1 0/12" là 6 ca khác nhau (N ∈ {5, 10} × seed 0–2), mỗi ca chạy ở hai mức a_max.

## 2026-12-23 · T13c damping theo khung tuyệt đối · Claude → Codex (review)
- Done (Đã làm): theo ủy quyền riêng của người dùng cho T13c, Claude viết cả spec
  `docs/specs/T13c-damping-frame.md`, test `tests/test_t13c_damping_frame.py` (27 test) và
  code. Khối vật cản [Q_ik]_+ của D giờ nhân với v (vật cản đứng yên); khối hút và khối cặp
  vẫn dùng e = v − ċ, gyro vẫn ω × e. API: `APFController.components(..., v_obstacle=None)`
  và `TrackingController(..., obstacle_damping="absolute" | "relative")`; luật cũ còn
  lại làm ablation `"relative"`. Thêm `metrics.run_outcome` (success | collision | timeout,
  success chỉ xét vị trí so với slot CUỐI); CSV pilot có cột `outcome`, pilot có
  `--obstacle-damping`; CLI `run_scenario` in `outcome` và trả 0/1/2. Không đổi gain, T1,
  gyro, reset, B1. Không commit/push.
- **Khác paper (cố ý):** code khác Remark "Moving formation" (`paper/main.tex:789`), vốn
  nhân cả D với e. Không sửa paper; câu chữ đề xuất ở `docs/paper-notes.md`; D012 ghi
  PROPOSED trong `docs/decisions.md`.
- Bằng chứng lỗi (code trước T13c): một UAV đứng yên trước cầu R = 1 m, slot (20,0,5),
  ċ = (1,5; 0; 0), gain mặc định. Gia tốc vật cản thuần (có cầu trừ không cầu) theo pháp
  tuyến hướng ra: 0,8 m → +5,32; **0,7 m → −61,60; 0,6 m → −352,03; 0,5 m → −1596,71;
  0,3 m → −46794,76 m/s²** (âm = bị đẩy VÀO vật cản). Lực đẩy tương ứng: 411,6 / 817,0 /
  1741,1 / 4111,9 / 40145,0 m/s²; số hạng cũ +K_r[Q]_+ċ: 406,2 / 878,6 / 2093,2 / 5708,6 /
  86939,8 m/s². Luật mới: thành phần pháp tuyến bằng đúng lực đẩy (> 0 ở cả 5 khoảng hở).
- Tests (Kiểm thử): 339/339 đạt, 0 skip (`uv run --offline pytest -q -p no:cacheprovider
  --basetemp .pytest_tmp/codex/t13c-4`, `.venv-codex`); `ruff check .` và `ruff format
  --check .` sạch. Test cũ duy nhất được sửa: `test_t13b_tracking.py::test_remark2_assembly`
  (chỉ giá trị kỳ vọng, giữ rtol/atol 1e-12); nó fail trên code mới trước khi sửa, đúng như
  dự kiến; không test nào khác đổi hay fail. Gài lỗi thử: đặt mặc định về `"relative"` →
  `test_default_is_absolute` và `test_remark2_assembly` fail; cho khối hút dùng v → hai test
  khối hút/cặp fail.
- Pilot nhỏ (`scripts/pilot.py --seeds 3 --n 5 10`, 168 lượt mỗi luật; dữ liệu ngoài repo
  `C:\Setup\UAV-T13c-pilot-20261223\pilot\pilot.csv` và `pilot_relative.csv`). Thành
  công/va chạm/hết giờ, cũ → mới. Chỉ S1 đổi; B1, S2–S5 giống hệt từng lượt:
  | ô | cũ s/c/t | mới s/c/t |
  |---|---|---|
  | S1 a_max=5, APF N=5 | 1/0/2 | **0/0/3** |
  | S1 a_max=5, APF N=10 | 0/1/2 | **0/0/3** |
  | S1 a_max=∞, APF N=5 | 1/0/2 | **0/0/3** |
  | S1 a_max=∞, APF N=10 | 0/0/3 | 0/0/3 |
  | Tổng APF a_max=5 | 19/9/14 | 18/8/16 |
  | Tổng APF a_max=∞ | 24/3/15 | 23/3/16 |
  | Tổng B1 (cả hai) | 19/29/36 | 19/29/36 |
  Bảng đầy đủ 56 ô: `C:\Setup\UAV-T13c-pilot-20261223\old.txt`, `new.txt`.
- **Cải thiện:** ca va chạm T13b (S1, N=10, seed=0, a_max=5) hết va chạm: khoảng hở nhỏ
  nhất −0,004 → +0,383 m, nhưng **vẫn hết giờ**, không tới đích.
- **Thoái lui (regression):** S1, N=5, seed=1 từ success → **timeout** ở cả a_max=5 và ∞.
  Chẩn đoán một lượt (a_max=5): UAV 1 kẹt cách slot 8,0 m, vận tốc 0, đã dùng hết 5 lần
  reset (`max_resets`); luật cũ tới đích lúc 26,6 s, không reset. Diễn giải: số hạng cũ
  +K_r[Q]_+ċ vừa đẩy vào vật cản vừa "kéo" UAV vòng qua cây; bỏ nó thì cực tiểu địa phương
  lộ ra. APF S1 giờ 0 % thành công trong pilot nhỏ này.
- Open issues (Vấn đề còn mở): (1) S1 0/12 thành công, S3-U 0/12, S4 N=10 0/6 – cần
  chính sách thoát kẹt (Q5), không phải bằng một số hạng damping sai vật lý. (2) ω × e
  không bảo toàn công theo v gần vật cản (không đổi theo yêu cầu; ghi trong paper-notes).
  (3) S5 N=10 vẫn va chạm (không liên quan T13c). (4) D012 chờ người dùng chốt.
- Next (Tiếp theo): Codex review T13c theo spec (dấu, đơn vị, v chỉ vào khối vật cản);
  người dùng chạy `scripts\setup.cmd` (mong đợi 339 test) rồi commit; sau đó điều tra
  kẹt S1 (UAV 1, seed=1) và quyết định quy tắc thoát kẹt trước T17.

## 2026-12-03 · Báo cáo đọc lại repo · Codex → Claude
- Done (Đã làm): viết `docs/repo-onboarding-report.md` bằng tiếng Việt từ code,
  paper, spec, plan và các báo cáo; phân biệt kết quả hiện tại với pilot lịch sử,
  nêu mâu thuẫn D010/paper và hai sơ đồ pipeline/lộ trình. Không sửa code,
  tests, dependency hay công thức paper; không commit/push.
- Tests (Kiểm thử): 312/312 đạt trên HEAD `c144707` với `uv run --offline
  --locked pytest -q --basetemp .pytest_tmp/codex/onboarding-20261203
  -p no:cacheprovider`; không chạy pilot. Kiểm tra tài liệu bằng `git diff --check`.
- Open issues (Vấn đề còn mở): dữ liệu CSV pilot nằm ngoài repo nên chưa kiểm toán
  lại; T13b còn một ca S1 va chạm, S3-U không hoàn thành, và D010 chưa khớp paper.
  Chưa đọc toàn văn năm tài liệu gốc để thẩm định tính mới/baseline.
- Next (Tiếp theo): người dùng đọc báo cáo, cùng chốt công thức tracking,
  định nghĩa thành công và thứ tự kiểm chứng trước khi triển khai tiếp.

## 2026-12-03 · T13b đưa công việc hiện có lên GitHub · Codex → Claude
- Done (Đã làm): rà soát mã nguồn, nhật ký và ba báo cáo T13b chưa commit;
  chuẩn bị đưa toàn bộ thay đổi hiện có lên GitHub theo yêu cầu người dùng.
- Tests (Kiểm thử): lần kiểm tra gần nhất trong cùng ngày đạt 312/312 bài test,
  Ruff lint và định dạng; `git diff --check` đạt. Không chạy lại vì từ đó chỉ
  sửa tài liệu bàn giao.
- Open issues (Vấn đề còn mở): T13b chưa đạt nghiệm thu do một ca S1 va chạm;
  tính hội tụ chưa xác nhận và D010 vẫn mâu thuẫn với `paper/main.tex`.
- Next (Tiếp theo): sau khi đẩy commit, tiếp tục điều tra T13b và thống nhất
  công thức với chủ bài báo trước khi coi nhiệm vụ hoàn tất.

## 2026-12-03 · T13b bàn giao tiếng Việt · Codex → Claude
- Done (Đã làm): chuyển phần giới thiệu và mục trạng thái mới nhất của nhật ký
  sang tiếng Việt để người dùng đọc trực tiếp; không sửa mã nguồn hay bài test.
- Tests (Kiểm thử): không chạy lại vì chỉ sửa tài liệu; `git diff --check` đạt.
- Open issues (Vấn đề còn mở): T13b và các thay đổi chưa commit vẫn như mục ngay dưới.
- Next (Tiếp theo): rà soát mục trạng thái T13b bên dưới trước khi tiếp tục công việc.

## 2026-12-03 · T13b kiểm tra tiếp tục · Codex → Claude
- Done (Đã làm): đọc các thay đổi T13b chưa commit, đặc tả, kế hoạch và báo cáo
  kiểm chứng RK4. Không sửa mã nguồn hay bài test. Thư mục làm việc đã có thay
  đổi từ đầu phiên, nên cần rà soát phần việc đó trước khi triển khai tiếp.
- Tests (Kiểm thử): 312/312 bài test đạt (`uv run --offline --locked pytest -q
  --basetemp .pytest_tmp/codex/resume-20261203`); kiểm tra Ruff và định dạng
  đều đạt. Đã dùng `.venv-codex`, `.pytest_tmp/codex` và `.uv-cache-codex`.
  Pytest cảnh báo không truy cập được `.pytest_cache`.
- Open issues (Vấn đề còn mở): pilot T13b trước đó ghi nhận một vụ va chạm ở
  S1 với a_max=5 m/s². Chưa xác nhận được tính hội tụ; D010 vẫn mâu thuẫn với
  `paper/main.tex`. Các thay đổi hiện có chưa được commit.
- Next (Tiếp theo): người dùng rà soát và commit phần việc hiện có; sau đó
  tiếp tục điều tra an toàn/hội tụ của T13b và giải quyết mâu thuẫn với bài báo.

## 2026-11-17 · T13b RK4 validation · Codex → Claude
- Done: instrumented RK4 stages and compared S1 at dt=0.01, 0.005, 0.0025 and
  0.00125, plus a pre-reset window at dt=0.000625. Fixed `sim/core.py` so `stop`
  is called on the final step as T03 specifies; this does not explain S1 collision.
  Full evidence in `docs/t13b-rk4-validation-report.md`, data outside the repo in
  `C:\Setup\UAV-RK4-validation-20261116` and `C:\Setup\UAV-RK4-refined-20261117`.
- Tests: T03 35/35, T13b 17/17, full suite 312/312, no skips; Ruff check and
  format passed. Independent stage/stop check failed before fix and passed after.
  Pytest warned that `.pytest_cache` was inaccessible; isolated basetemps worked.
- Pilot: 168 unique runs after fix in `C:\Setup\UAV-RK4-pilot-20261117\pilot`;
  APF S1–S4 at a_max=5 has 1 collision (S1-medium N=10 seed=0), 15 arrivals
  independently checked with speed, and 14 timeouts. S3-U has no arrivals.
- Open issues: T13b remains below acceptance; stage observations and smaller dt
  do not establish continuous-time safety or full convergence. S5 unsaturated
  groups N=10 exhibit numerical blow-up. D010 and paper Remark 2 remain inconsistent.
- Next: further event-aware convergence and saturation feasibility study, then
  independent review and a justified numerical/controller proposal; resolve paper.

## 2026-11-16 · T13b conclusion review · Codex → Claude
- Done: rechecked the recorded six S1 runs, scenario-demo outcomes and T13b acceptance;
  summarized safety, task completion, numerical sensitivity and next investigation.
- Tests: not rerun (review of existing results); previous run passed 312/312 and lint.
- Open issues: S1 pilot collision violates acceptance; cause and convergence remain
  unresolved, as does the D010/paper discrepancy. The S3-U example does not finish.
- Next: measure RK4 stages and convergence, assess saturation and resets, then rerun
  acceptance under unchanged criteria after an evidence-supported fix.

## 2026-11-16 · T13 scenario animations · Codex → Claude
- Done: generated and rendered one APF run for each of the nine S1–S5 variants
  (N=5, seed=0, a_max=5), with symbolic drone icons and colored trajectory trails.
  Gallery, GIFs, PNGs, scenarios and trajectories are in
  `C:\Setup\UAV-T13b-S1-analysis-20261116\all-scenarios-demo-20261116-b`.
  Display is a top-down projection; icons do not represent simulated attitude.
- Tests: visual outputs checked; no test suite run (no product-code changes).
- Open issues: examples show their actual outcomes, including collisions and timeouts;
  T13b safety and paper discrepancy remain unresolved.
- Next: continue the investigation in the preceding handoff.

## 2026-11-16 · T13b S1 drone visualization · Codex → Claude
- Done: rendered the recorded S1 capped trajectory with symbolic quadcopter icons and
  colored trails for all UAVs in `C:\Setup\UAV-T13b-S1-analysis-20261116\drone-demo-20261116`.
  Icons have fixed orientation because the simulated model does not provide attitude.
- Tests: no suite run (visualization only); GIF checked separately. No simulation or
  product-code changes.
- Open issues: T13b safety, convergence, completion and paper discrepancy unchanged.
- Next: continue the investigation in the preceding handoff.

## 2026-11-16 · T13b S1 demo opening · Codex → Claude
- Done: requested Windows open the existing S1 comparison GIF for the user; the
  file exists. No simulation or product-code changes.
- Tests: not run (opening an existing visualization only).
- Open issues: T13b validation findings remain unchanged; display in the user's
  associated image application has not been independently confirmed.
- Next: continue the investigation in the preceding handoff.

## 2026-11-16 · T13b S1 visual demo · Codex → Claude
- Done: rendered synchronized S1 comparison and full uncapped GIFs from the previously
  recorded dt=0.01 trajectories, under `C:\Setup\UAV-T13b-S1-analysis-20261116\visual-demo-20261116`.
  No new simulation or product-code changes.
- Tests: no test suite run (visualization only); GIF output checked separately.
- Open issues: T13b remains incomplete; the collision, dt sensitivity, mission failure,
  and D010/Remark 2 discrepancy remain as in the preceding handoff.
- Next: investigate convergence, saturation and reset behavior as previously recorded.

## 2026-11-16 · T13b S1 diagnosis · Codex → Claude
- Done: reproduced S1-medium APF N=10 seed=0 with and without a_max=5 at dt=0.01,
  0.005, 0.0025, log_every=1; recorded reset events, forces and requested/applied
  commands, trajectories and plots. Details in `docs/t13b-s1-analysis-report.md`;
  data in `C:\Setup\UAV-T13b-S1-analysis-20261116\run-20261116`.
- Tests: 17/17 tracking and 312/312 full suite passed, 0 skipped, with distinct
  `--basetemp` directories; `uv run --locked ruff check .` and
  `uv run --locked ruff format --check .` passed.
- Open issues: at dt=0.01 the capped run hits obstacle 7 with UAV 9 at 22.19 s;
  at dt=0.005 and 0.0025 no sampled collision but the mission still times out. All
  three uncapped runs also time out. Safety is dt-sensitive; causality and convergence
  remain unresolved. T13b is not complete. `paper/main.tex:412,789–797` versus
  D010/spec/`control/apf.py:235` remains an unresolved moving-slot/final-slot formula
  conflict; no related formula or paper was changed.
- Next: inspect RK4 stages and convergence, assess saturation feasibility and reset
  counterfactuals in separate work; obtain paper-owner resolution of D010 vs Remark 2.

## 2026-11-16 · T13b validation · Codex → Claude
- Done: checked tracking, D009/D010, reset, B1, YAML, generator and metrics against
  the spec; wired `run_scenario` to tracking metrics and supplied actual final slots
  for completion metrics in the runner and pilot. Reproduced the S1 collision; details,
  full APF/B1 table and artifacts are in `docs/t13b-validation-report.md`.
- Tests: 17/17 tracking and 312/312 full suite passed, 0 skipped; `uv sync --locked`,
  `uv run --locked ruff check .` and `uv run --locked ruff format --check .` passed.
  The initial sandbox run had 18 temp-directory permission errors; approved rerun passed.
- Pilot: 168 unique runs, `uv run --locked python scripts/pilot.py --seeds 3 --n 5 10
  --workers 2`; CSV in `C:\Setup\UAV-T13b-validation-final-20261116\pilot\pilot.csv`.
  Each cell has 6 runs; below are success / collision rates (APF, B1):

  | Scenario | a_max | APF success / collision | B1 success / collision |
  |---|---:|---:|---:|
  | S1-medium | 5 | 1/6 / 1/6 | 2/6 / 4/6 |
  | S1-medium | ∞ | 1/6 / 0/6 | 2/6 / 4/6 |
  | S2 | 5 | 5/6 / 0/6 | 0/6 / 0/6 |
  | S2 | ∞ | 5/6 / 0/6 | 0/6 / 0/6 |
  | S3-line | 5 | 6/6 / 0/6 | 4/6 / 2/6 |
  | S3-line | ∞ | 6/6 / 0/6 | 5/6 / 1/6 |
  | S3-u | 5 | 0/6 / 0/6 | 0/6 / 0/6 |
  | S3-u | ∞ | 0/6 / 0/6 | 0/6 / 0/6 |
  | S4 | 5 | 3/6 / 0/6 | 0/6 / 0/6 |
  | S4 | ∞ | 3/6 / 0/6 | 0/6 / 0/6 |
  | S5-groups | 5 | 3/6 / 3/6 | 3/6 / 3/6 |
  | S5-groups | ∞ | 3/6 / 3/6 | 3/6 / 3/6 |
  | S5-swap | 5 | 1/6 / 5/6 | 0/6 / 6/6 |
  | S5-swap | ∞ | 6/6 / 0/6 | 0/6 / 6/6 |

- Open issues: T13b is **not complete**: S1-medium APF N=10 seed=0 hits an obstacle
  at 5 m/s²; S3-u does not complete despite no collisions. S5-groups unsaturated
  APF N=10 has numerical blow-ups. Paper `main.tex:412,789–797` uses moving p* in
  g and its moving-U_r cross term, while D010, spec and `control/apf.py:235` use the
  final slot; the formula discrepancy is unresolved and was not edited.
- Next: reconcile the paper with D010, investigate the saturated S1 failure without
  weakening the pilot, and have Claude independently review the implementation.

## 2026-11-16 · status vs base demo · Codex → Claude
- Done: compared the current project with `scripts/base_demo.py` for the user's status
  question; no source or test changes.
- Tests: 312/312 green (`uv run --locked pytest -q`); `uv run --locked ruff check .`
  and `uv run --locked ruff format --check .` passed in the isolated Codex environment.
- Open issues: T13b still needs an independent review and a fresh tracking pilot; S1 pilot
  collision and S3-U failures remain. B2–B5 and main experiments are not implemented.
- Next: review T13b, rerun the pilot, then continue with baseline and experiment tasks.

## 2026-11-11 · local verification · Codex → Claude
- Done: checked the current project on Windows using the isolated Codex environment and temporary directory; no source or test changes.
- Tests: 312/312 green (uv run --locked pytest -q); uv run --locked ruff check . and uv run --locked ruff format --check . passed.
- Open issues: GitHub Actions jobs were blocked by account billing; T13b still needs independent review and a fresh pilot, including the S1 acceptance discrepancy and paper wording.
- Next: continue the T13b review and pilot; the account owner can address GitHub billing separately.


## 2026-11-11 · T01 CI diagnosis · Codex → Claude
- Done: inspected GitHub Actions run 43057213509 for commit 1c2df31; both Windows and Ubuntu jobs were blocked before starting by an account billing issue, according to GitHub annotations.
- Tests: CI did not start; no local tests run during diagnosis.
- Open issues: the account owner must resolve the GitHub billing restriction; this run does not establish whether CI tests pass.
- Next: after billing is resolved, rerun failed jobs and inspect the results.


## 2026-11-11 · Git error inquiry · Codex → Claude
- Done: checked local Git status and diff; only the previous status-check handoff is modified and Git reported no local status error.
- Tests: not run (Git status check only); git diff --check passed.
- Open issues: the user's actual Git error and triggering command are not yet known.
- Next: inspect the exact error and command supplied by the user.


## 2026-11-11 · GitHub status · Codex → Claude
- Done: checked local Git remote, branch status, and running Git processes for the user.
- Tests: not run (status check only).
- Open issues: remote-tracking information reflects the last local update; no network check was made.
- Next: continue T13b verification and review as in the preceding handoff.


## 2026-11-11 · T13b GitHub upload · Codex → Claude
- Done: on the user's explicit request, committed the current T13b working tree and
  documentation, added the public `tvtuan632004/uav-swarm-apf` remote (D011), and
  pushed `main`. No source or test edits were made during the upload.
- Tests: 312/312 green (`uv run --locked pytest -q` in `.venv-codex`);
  `uv run --locked ruff check .`, `uv run --locked ruff format --check .`, and
  `git diff --check` passed.
- Open issues: T13b still needs independent review and a fresh tracking pilot. The
  documented S1 pilot has 17% collision at a_max = 5, while T13b asks for zero;
  D010 also needs to be reconciled with Remark 2 in `paper/main.tex`.
- Next: run `scripts\setup.cmd` on the user's Windows environment, review T13b
  against the spec and paper, rerun the pilot, then resolve S1 and Remark 2.

## 2026-11-11 · status summary · Codex → Claude
- Done: read-only project status summary for the user; no code or test changes.
- Tests: not run (status summary only).
- Open issues: working tree contains uncommitted T13b changes; T13b still needs verification and review, and the documented S1 pilot collision rate conflicts with its acceptance criterion.
- Next: verify and review the existing changes, then reconcile the S1 criterion and paper wording.


## 2026-11-11 · T13b status audit · Codex → Claude
- Done: read-only project status audit for the user; found T13b implementation and tests
  present but uncommitted in the working tree. No code or test changes.
- Tests: not run (`uv` default cache denied access; isolated offline cache lacks numpy).
  `git diff --check` passed.
- Open issues: T13b implementation has no verified Windows test/pilot result or independent
  review. Documented tracking pilot reports 17% S1 collision at a_max = 5, while the T13b
  acceptance text asks for no collisions across S1–S4.
- Next: run `scripts\setup.cmd` on Windows, review T13b against its spec and main.tex,
  then rerun the tracking pilot and reconcile S1 acceptance and the paper remark.

## 2026-10-12 · T13b spec + tests, D009, D010 · Claude → Codex
- Done: user chose Q1 = moving formation centre (D009). Wrote `docs/specs/T13b-tracking.md`
  and `tests/test_t13b_tracking.py` (17 tests, skipped until `uavapf.control.reference`
  exists). A throwaway prototype (not in the repo) showed that with the T1 goal factor on
  the *moving* slot agents ride their slot through obstacles or blow up; the user chose
  D010 (T1 factor on the final slot). Prototype with D010: 312/312 green; the two D010
  tests fail under the old rule (checked). Pilot with tracking in
  `docs/pilot-2026-10-11.md` §Tracking. Proposed Remark-2 wording in `docs/paper-notes.md`.
- Tests: repo code unchanged → 295 passed + 1 skipped file (T13b) expected.
- Open issues: S1 forest and S3-U still fail for both methods (Q5); Remark 2 edit (Q6).
- Next: Codex reviews the night-11/10 work, then implements T13b (prompt in plan §8).

## 2026-10-11 (night) · T05, T06, T11b, T11c, T12, T13-draft, pilot · Claude → Codex (review)
- Context: the user went to sleep and asked Claude to do as much as possible; Codex was
  not running, so Claude wrote spec, tests AND code for every task below. **Each needs
  Codex's independent review** (prompt in docs/plan.md §8); add tests in new files only.
- Done:
  - T11b `metrics/safety.py` (min_clearance, min_separation, collision_mask,
    collision_stop), `APFConfig.contact_eps`, clamp in `components`, public
    `validate_state`, `ObstacleSet.clearance` (+ tests/test_t04_clearance.py).
  - T05 `scenarios/io.py` (strict YAML v1), `scenarios/run.py` (+ CLI
    `scripts/run_scenario.py`), `viz.py` (plots, GIF with time stamp).
  - T11c sparse controller (active pairs only, bincount scatter): N=50, M=20
    2.4 → 0.38–0.44 ms/call; equals the frozen dense version (tests/test_t11c_speed.py).
    Benchmark: `scripts/bench_controller.py`.
  - T12 `metrics/run.py`: evaluate_run (9 fields) + controller_cost.
  - T06 B1 `baselines/khatib.py`: GNRON offset 0.435 m (APF 0.000), symmetric trap
    stalls at x = −1.35 m (APF escapes by gyro alone, t = 12.3 s).
  - T13 draft `scenarios/generate.py`: S1–S5 with variants, formations line/wedge/grid,
    `GeneratorParams`; all 240 combinations (×3 seeds) generate and validate.
  - Pilot `scripts/pilot.py` + `docs/pilot-2026-10-11.md` (168 runs).
  - Docs: plan v2.1, D008 (no GitHub), AGENTS.md rules 1 and 5 for local git, README.
- Tests: 295/295 green (`uv run pytest -q`, Linux), ruff check + format clean. Every new
  test file was mutation-checked (injected bugs fail it). Not yet run on Windows.
- Open issues (need the user, see plan §6): Q1 approach speed — with static far slots the
  swarm reaches ~10 m/s and with a_max = 5 almost every run collides (both methods); Q2
  RK4 dt vs the stiff barrier (S5 groups unsaturated blew up numerically); Q3 B1 pair
  repulsion on r vs r − d_min; Q4 T13 geometry parameters. Khatib FIRAS form should be
  checked against the original paper (cited by name, no equation number).
- Next: user runs setup.cmd (expect 295 passed) and commits; Codex reviews the night's
  work; user answers Q1–Q4; then T13b (moving centre) if Q1(a).

## 2026-10-11 · Plan v2, T11b + T05 specs · Claude → Codex
- Done: rewrote the plan as `docs/plan.md` (task table with status, schedule to
  31/1/2027, roles, prompts). Decisions D005 (contact is an outcome), D006 (two
  saturation regimes + a_max sweep), D007 (turn-taking, Codex in `.venv-codex` and
  `.pytest_tmp/codex`); AGENTS.md updated (rule 9, section 5). Specs + tests:
  `docs/specs/T11b-contact.md` + `tests/test_t11b_contact.py` (15 tests),
  `docs/specs/T05-scenarios-yaml.md` + `tests/test_t05_scenarios.py` (41 tests) +
  fixture `configs/scenarios/demo_sphere.yaml`. T06 PSD test raised to 10,000 states.
- Tests: on the current code 111 passed, 2 files skipped (new modules missing). Both
  new suites were validated on Linux against a throwaway implementation that is NOT
  in the repo (56/56 green) and catch the obvious mutations (e.g. missing clamp).
- Open issues: none blocking. T11b must land before T05 (T05 uses collision_stop).
- Next: Codex implements T11b, then T05 (prompts in docs/plan.md section 8). Done =
  0 failed, 0 skipped. Then Claude reviews.

## 2026-10-11 · T06 S1 fix · Claude → Codex (review)
- Done: Codex had stopped, so on the user's request Claude fixed S1 in
  `src/uavapf/control/apf.py` (edge validation): indices go through `operator.index`,
  so `int` and NumPy integers are accepted; floats, bools and pairs of the wrong
  length are still rejected with `ValueError`. No other code or test changed.
- Tests: 111/111 green, ruff check + format clean (Linux). User's Windows run
  before the fix: 110/111 (only S1 red).
- Open issues: S2 (contact raises inside RK4) and S3 (a_max vs Proposition 2) are
  still open and wait for the user's decision. Codex should review this small fix
  (Claude wrote the test and the fix, so it is not cross-checked yet).
- Next: user runs scripts/setup.cmd → expect 111/111 and "ALL DONE".

## 2026-10-11 · T06 review · Claude → Codex
- Done: independent review of `src/uavapf/control/` against
  `docs/specs/T06-base-controller.md` and `paper/main.tex` (4)–(16), plus
  `tests/test_t06_apf.py` (30 tests, written from a loop-based reference transcribed
  from main.tex, not from the implementation). Mutation-checked: 12/12 injected bugs
  (Hessian cross terms, phi'' coefficient, projection, signs, activation, barrier
  scope, reset direction/dwell/count/stall clock) make the suite fail.
  Restored Claude's `scripts/setup.ps1` health check and README rows that were
  overwritten while both agents wrote to this folder at 00:29–00:30.
- Tests: 110/111 green (`uv run pytest -q`, Linux). The red one is finding S1.
  Verified: potential = reference; force = −FD gradient (rtol 1e-6); D·v = numerically
  differentiated local Hessians, PSD-projected (rtol 2e-4); vᵀDv ≥ 0 on 2000 states;
  gyro does no work; V = ½|v|² + U nonincreasing on the unsaturated demo.
- Review findings:
  - blocking: none. Signs, units and every formula in (4)–(16) match main.tex.
  - should fix S1 `src/uavapf/control/apf.py:121` — edges given as NumPy integers
    are rejected (`isinstance(i, int)`); use `operator.index`. Test:
    `test_numpy_integer_edges_accepted`.
  - should fix S2 `src/uavapf/control/apf.py:179,232` — contact raises `ValueError`
    inside RK4 stages, so one colliding run aborts a Monte-Carlo batch. Reproduced:
    head-on swap of 2 UAVs with a_max = 5 m/s² (Table 4 value) raises at t≈2 s.
    Proposal (needs user OK, then D005): contact is an outcome, not an exception —
    `components` clamps rho and r − d_min at a small epsilon and stays finite, and a
    `collision` stop/metric records it (T12/T16). Keep the strict check in `__init__`.
  - should fix S3 (paper, not code) — Proposition 2 needs a_max ≥ ū(c̄); the head-on
    case shows Table 4's a_max = 5 m/s² can violate it. Either report saturation as
    an ablation or state ū for the tested scenarios.
  - nit N1 `apf.py:215` — eigh runs on all N×M pairs, including inactive (rho > rho0)
    ones; mask active pairs first. N=50, M=20: 2.6 ms/call ≈ 63 s per 60 s run.
  - nit N2 `apf.py:250` — `np.add.at` is slow; `np.bincount`/`np.subtract.at` on
    flattened indices or a dense (N,N) accumulation is faster.
  - nit N3 `apf.py:203` — Hessian of rho is not an equation in main.tex; cite it as
    "derived from eq. (2)" or add it to the appendix.
  - nit N4 `src/uavapf/control/reset.py:72` — uses private `controller._state`;
    make a public `validate_state`.
- Verdict: changes requested (S1 required; S2 before T16; S3 for the paper).
- Open issues: two agents wrote to the same folder concurrently (README.md and
  setup.ps1 were overwritten). Proposal: Codex uses `UV_PROJECT_ENVIRONMENT=.venv-codex`
  and agents take turns; git init before the next task so overwrites show in diffs.
- Next: Codex fixes S1 (and S2 if the user approves the proposal), runs
  `uv run pytest -q` until 111/111, adds a handoff entry. Then T05 scenarios.

## 2026-10-11 · T06 base · Codex → Claude (review)
- Done: restored `paper/main.tex` and bibliography from the research ZIP; reconciled
  eq. (1) and Proposition 2 to per-agent norm saturation (user-delegated choice);
  implemented the stationary-slot T1–T4 controller (eqs. 4–15), sampled reset
  (eq. 16), simulator reset hook, and `scripts/base_demo.py`. Moved CI to
  `.github/workflows/ci.yml`; updated README and D004.
- Tests: 81/81 green (`uv run pytest -q --tb=short`, with
  `PYTEST_DEBUG_TEMPROOT=C:\Setup\UAV\results` because the host's default pytest
  temp directory denies access); `uv run ruff check .` and
  `uv run ruff format --check .` green. Manual gradient error 2.3e-8 near the
  pair barrier, gyroscopic work ~0, PSD damping power nonnegative; demo final
  max slot error 0.042 m, minimum obstacle clearance 0.872 m, minimum pair
  distance 1.520 m, and strictly decreasing logged energy.
- Open issues: this directory has no `.git`, so no task branch, PR, or two-OS CI
  run exists yet. New controller/reset code has no independent committed tests
  (implementer must not edit `tests/`). Capped-cylinder geometry in T04 is an
  extension beyond the paper's sphere/infinite-cylinder Hessian, so the controller
  rejects capped cylinders. Active acceleration saturation can invalidate the
  paper's safety conditions; a 5 m/s² cap caused contact in a direct-crossing
  trial. The supplied PDF still has the old elementwise wording; the corrected
  `paper/main.tex` is now the formula source.
- Next: independent review against `docs/specs/T06-base-controller.md` and
  `paper/main.tex`, add new tests for T1–T4 and reset, then create a Git repository
  and PR once a remote is available. Follow with T05 scenarios and metrics.

## 2026-10-11 · T01, T03, T04 · Claude → Codex (review)
- Done: on the user's request Claude implemented T01 (repo, uv, CI, paths.py),
  T03 (src/uavapf/sim: RK4, saturation, Trajectory .npz I/O) and T04
  (src/uavapf/geometry: sphere/capped-cylinder rho and n-hat), each with spec and
  tests; plus README.md, scripts/setup.ps1, scripts/setup.cmd, scripts/demo.py,
  decisions D002–D003.
- Tests: 81/81 green, ruff clean (uv run pytest -q, Linux). Energy drift 9e-11
  (criterion 1e-6). Every test file was mutation-checked: deliberate bugs make it fail.
- Open issues: roles swapped vs. the plan (Claude wrote code AND tests), so Codex
  must review with fresh eyes and may ADD tests (not edit/delete existing ones).
  `paper/main.tex` still missing: eq. labels (M1), (M2), (G1), (G2) live in the specs
  until the paper defines them.
- Next: Codex reviews T01, T03, T04 against their specs (format: AGENTS.md §6).
  Then Claude writes spec + tests for T05/T06.

## 2026-10-11 · T01 · Claude → Codex
- Done: AGENTS.md, CLAUDE.md, docs/specs/T01-repo-setup.md, docs/specs/_template.md,
  docs/decisions.md, tests/test_t01_repo.py (26 tests).
- Tests: checked against a throwaway reference implementation on Linux, all green.
  Not run on Windows yet.
- Open issues: none. `paper/main.tex` not in the repo yet (needed from T03 on).
- Next: Codex implements T01 on branch `T01-repo-setup` and opens a PR.
