# Đọc lại dự án uav-swarm-apf

**Kiểm tra ngày 03/12/2026.** HEAD: `c1447077a75bace2eab54c1adc0ce28cba6190ac`; working tree sạch trước khi viết báo cáo. Tôi đọc code, cấu hình, test, manuscript và bibliography trong checkout này. Không có `docs/project-roadmap.md`, `configs/final.yaml`, mã ROS 2/PX4/Gazebo hay dữ liệu CSV pilot trong repo. Các CSV/trajectory lịch sử được báo cáo ở ổ đĩa ngoài repo, nên ở đây chỉ có thể đối chiếu **báo cáo đã lưu**, không kiểm toán lại dữ liệu gốc. Trên HEAD này, tôi vừa chạy `uv run --offline --locked pytest -q --basetemp .pytest_tmp/codex/onboarding-20261203 -p no:cacheprovider`: **312/312 đạt**, không bỏ qua; chưa chạy lại pilot. `docs/plan.md` và README ghi trạng thái của tháng 11, cần đọc cùng kết quả kiểm tra mới này.

## 1. Dự án đang làm gì?

Hãy hình dung ba UAV bắt đầu ở x = −5 m, độ cao 2 m, tại y = −2, 0, 2 m; chúng cần tới ba vị trí tương ứng ở x = 5 m. Một quả cầu nằm giữa đường đi (đúng kịch bản `configs/scenarios/demo_sphere.yaml`). Mỗi UAV nhận **slot** (vị trí được giao trong đội hình) của mình, phải tránh mặt cầu, tránh UAV khác và giữ khoảng cách đội hình. Bộ điều khiển tính lệnh gia tốc ba chiều `u_i` (m/s²). Mô phỏng biến gia tốc thành vận tốc và vị trí; không tính lực đẩy động cơ, góc nghiêng hay khí động học.

Trong kịch bản tổng quát, bộ APF (artificial potential field, trường thế nhân tạo) kết hợp lực hút tới slot, thế đẩy vật cản, ràng buộc khoảng cách giữa UAV, giảm chấn và lực giúp lệch khỏi hướng kẹt. Với **tracking**, tâm đội hình đi theo quỹ đạo tham chiếu; trong demo YAML trên, không có `reference` nên slot đứng yên. Va chạm được phát hiện tại mẫu mô phỏng nếu khoảng hở vật cản ≤ 0 hoặc hai UAV cách nhau ≤ `d_min`. `run_scenario` dừng khi va chạm hoặc hết thời gian; CLI trả mã 0 nếu **không va chạm**, kể cả khi chưa tới đích (`src/uavapf/scenarios/run.py:102`). Pilot còn dừng sớm khi mọi UAV cách **slot cuối** ≤ 0,3 m và tốc độ < 0,05 m/s (`scripts/pilot.py:56`). Chỉ số `success` hiện kiểm tra vị trí và không va chạm, **không kiểm tra tốc độ** (`src/uavapf/metrics/run.py:116`).

Đây là **mô phỏng toán học điểm khối lượng** trong Python. PX4/ROS 2/Gazebo, mô hình sáu bậc tự do, gió và trễ truyền thông nằm trong kế hoạch T20 và giao thức của paper; checkout không có mã hay kết quả SITL (software-in-the-loop: phần mềm điều khiển chạy trong vòng mô phỏng) tương ứng. Không nên đọc mô tả Layer 2 trong paper như một thực nghiệm đã hoàn thành.

## 2. Một lượt chạy đi qua code thế nào?

Lệnh demo có sẵn trong README: `uv run python scripts/run_scenario.py configs/scenarios/demo_sphere.yaml`. Script chuyển tới `uavapf.scenarios.run.main`; `load_scenario` đọc YAML, kiểm tra hình dạng `(N,3)`, slot, cạnh đội hình, vật cản, trạng thái đầu và `SimConfig` (`src/uavapf/scenarios/io.py:240,330`). Input chính là vị trí/vận tốc đầu, slot cuối, đồ thị cạnh, cầu/trụ, `dt`, thời hạn, giới hạn gia tốc và các gain. Có thể dùng `make_scenario(id, n, seed, ...)` để sinh S1–S5; cùng tham số và seed cho cùng kịch bản (`scenarios/generate.py:258`).

`Scenario.build_controller` tạo `APFController` nếu không có `reference`, hoặc `TrackingController` nếu có (`scenarios/io.py:94`). `run_scenario` tạo thêm `StallReset` và hàm dừng do va chạm, rồi gọi `simulate` (`scenarios/run.py:47`). Tại mỗi bước RK4, controller nhận cả mảng vị trí/vận tốc, trả lệnh gia tốc; `simulate` giới hạn chuẩn gia tốc tại **từng stage**, tích phân, áp reset vận tốc nếu đủ điều kiện, tùy chọn chiếu giới hạn tốc độ, tính lại lệnh, gọi `stop`, rồi ghi mẫu theo `log_every` (và luôn ghi mẫu cuối; `sim/core.py:212–293`). Đầu ra `Trajectory` chứa thời gian `t`, vị trí `p`, vận tốc `v`, gia tốc đã giới hạn `u`.

Đường chạy YAML lưu `trajectory.npz`, `xy.png`, và mặc định `anim.gif`; đồng thời trả `RunResult.metrics` với chỉ số trên các mẫu đã log (`scenarios/run.py:47–99`). Mặc định file nằm ở `UAVAPF_RESULTS/scenarios/<tên-kịch-bản>/`; nếu biến môi trường trống, dưới `./results/` (được Git bỏ qua; `paths.py:16`). `--out` đổi thư mục, `--no-anim` bỏ GIF. Khác với đường YAML, `scripts/pilot.py` sinh 168 tổ hợp mặc định, chạy **APF và B1 Khatib**, ghi từng lượt vào `UAVAPF_RESULTS/pilot/pilot.csv`. Pilot dùng tracking cho S1–S4 theo mặc định, `--static` đổi sang slot tĩnh; S5 luôn tĩnh.

## 3. Bản đồ file nên mở

| File, vị trí | Vai trò và điểm vào | Bước |
|---|---|---|
| `configs/scenarios/demo_sphere.yaml:1`; `scenarios/io.py:48,94,240,330` | Cấu hình mẫu; `Scenario`, `build_controller`, `load_scenario` | Input, kiểm tra, chọn controller |
| `scenarios/generate.py:37,83,258` | `GeneratorParams`, `formation_offsets`, `make_scenario` | Sinh S1–S5 có seed |
| `geometry/obstacles.py:39,59,202` | `Sphere`, `Cylinder`, `ObstacleSet`; khoảng hở và pháp tuyến | Cảm nhận vật cản lý tưởng |
| `control/apf.py:36,100,208,363` | Gain, `components`, luật gia tốc APF T1–T4 | Điều khiển slot tĩnh / lõi tracking |
| `control/reference.py:22`; `control/tracking.py:34,84` | `StraightPath`, `TrackingController` | Slot di chuyển, feed-forward |
| `control/reset.py:41,62` | `StallReset`, đếm thời gian kẹt và nhảy vận tốc | Sau mỗi bước tích phân |
| `baselines/khatib.py:51,152` | B1 có đường tham chiếu tùy chọn | So sánh trong pilot |
| `sim/core.py:62,105,212` | `SimConfig`, `Trajectory`, `simulate` | Plant, RK4, bão hòa, log |
| `metrics/safety.py:69,92`; `metrics/run.py:52` | Va chạm và chín trường trong `RunMetrics` (gồm cờ, thời gian, khoảng cách, effort, jerk, saturation) | Dừng và đánh giá |
| `scenarios/run.py:47,102`; `scripts/pilot.py:41,82` | Demo YAML và pilot so APF/B1 | Lưu NPZ/hình/GIF hoặc CSV |

Thư mục `src/uavapf/forces/` trong sơ đồ README hiện chỉ có `__init__.py`; công thức lực đang nằm trong `control/apf.py`, chưa được tách thành các module ở đó.

## 4. Những kỹ thuật thực sự đang dùng

**A — Điều khiển/nghiên cứu.** Mô hình `ṗ=v, v̇=sat(u)` ở phương trình (1) paper là lớp ngoài đơn giản để thử luật gia tốc; nó chưa mô tả attitude/thrust. APF tĩnh (`control/apf.py:208`) cộng lực hút tới slot với **T1**: thế đẩy vật cản nhân khoảng cách tới **slot cuối** lũy thừa `n`; mục tiêu là tránh lỗi “đích sát vật cản nên không tới được” (GNRON). Khi tracking, lực hút dùng slot **đang di chuyển**, nhưng hệ số T1 vẫn dùng slot cuối theo D010; đây là điểm paper chưa khớp. `APFController` chỉ nhận trụ thẳng đứng không có nắp vì Hessian cho trụ có nắp chưa được định nghĩa theo công thức paper (`apf.py:130`).

**T2** dùng thế Morse trên các cạnh đội hình để kéo khoảng cách cặp về giá trị mong muốn, và rào chắn trên **mọi cặp** khi gần hơn `d_s` (`apf.py:304`). Morse giúp gắn kết; rào chắn bảo vệ khoảng cách `d_min` trong giả thiết lý thuyết. **T3** tạo gia tốc con quay vuông góc với vận tốc, nhằm bẻ hướng quanh vật cản; khi UAV đã đứng yên, `StallReset` có thể cộng một bước vận tốc sau thời gian kẹt và thời gian chờ (`apf.py:273`, `reset.py:62`). Cơ chế này **không bảo đảm thoát mọi bẫy**. **T4** tính Hessian (ma trận đạo hàm bậc hai) của từng thế cục bộ, chiếu các trị riêng âm về 0 để được ma trận bán xác định dương (PSD), rồi dùng nó để giảm chấn (`apf.py:259–328`). Mục tiêu là giảm dao động mà vẫn tiêu tán năng lượng trong trường hợp tĩnh; hiệu quả toàn hệ có bão hòa/tracking/reset chưa được chứng minh.

`StraightPath` dùng nội suy minimum-jerk (đường đi hạn chế biến thiên của gia tốc) theo đường thẳng, giới hạn tốc độ tham chiếu 1,5 m/s và gia tốc 0,5 m/s² theo mặc định của generator (`reference.py:22`, `generate.py:37`). `TrackingController` thêm gia tốc tham chiếu biết trước (feed-forward) và dùng sai số vận tốc so với tâm di chuyển (`tracking.py:84`). Chỉ **B1 Khatib** đã có code trong nhóm baseline (phương pháp đối chứng): thế đẩy cổ điển không có hệ số đích, cộng hút slot và đẩy cặp; có tracking để so sánh công bằng (`baselines/khatib.py:51`). B2–B5 vẫn là protocol, chưa có module.

**B — Mô phỏng/phần mềm.** RK4 (Runge–Kutta bậc bốn) bước cố định `dt=0,01 s` mặc định cho generator; lệnh được đánh giá ở từng stage, không giữ lệnh cố định cả bước (`sim/core.py:160,258`). `a_max=5 m/s²` mặc định trong generator, `None` là không giới hạn; `v_max` chỉ là tùy chọn và được chiếu **sau** bước, không thuộc phương trình động lực học. Reset cũng lấy mẫu sau bước. `log_every=1` mặc định trong `SimConfig`, còn demo YAML đặt 10: chỉ số tích phân và va chạm chỉ nhìn mẫu đã log nên độ phân giải phụ thuộc cấu hình. Generator dùng `numpy.random.Generator` từ seed cộng khóa kịch bản; YAML v1 kiểm tra khóa chặt (`generate.py:253`, `io.py:240`). Metrics gồm va chạm, thời gian hoàn thành, khoảng cách tối thiểu, sai số đội hình, effort, RMS jerk (độ biến thiên gia tốc) và phần thời gian bão hòa (`metrics/run.py:52`). `pytest`, Ruff, `uv.lock` hỗ trợ tái lập môi trường; test xác nhận nhiều tính chất cục bộ, không thay cho thống kê nhiệm vụ hay chứng minh an toàn liên tục.

## 5. Đã có gì, còn ở mức nào?

| Nội dung (mã kế hoạch) | Code hiện tại | Bằng chứng và trạng thái |
|---|---|---|
| Hạ tầng, plant, hình học, YAML/hình (T01–T05) | Có | Test hiện tại đạt; `plan.md` vẫn ghi một số phần chờ review chéo/setup người dùng. |
| APF T1–T4, reset, tối ưu cặp tác động (T07–T11c) | Có | T07–T11 ghi đã review; phần contact/speed của T11b/c còn ghi chờ review trong plan. |
| B1 Khatib, metrics, generator S1–S5 (T06,T12,T13) | Có | Test đạt; B1/metrics/generator còn chờ review/chốt tham số theo plan. |
| Tracking T13b | Có | 17 test chuyên biệt và 312 test toàn bộ đạt; **nghiệm thu pilot chưa đạt**, review độc lập và chỉnh paper còn mở. |
| B2–B5, runner Monte Carlo, tuning, ablation, Results (T14–T19) | Chưa có trong checkout | Chỉ là đặc tả/giao thức/kế hoạch; pilot hiện tại không thay cho 500 lượt mỗi ô. |
| ROS 2/PX4/Gazebo/SITL (T20) | Chưa có trong checkout | Paper mô tả Layer 2 dự kiến; chưa có bằng chứng chạy. |

**Số liệu lịch sử, không phải pilot chạy hôm nay:** `docs/t13b-rk4-validation-report.md` ghi ngày 17/11/2026, 168 lượt = 7 biến thể × 2 phương pháp × 2 cỡ N (5,10) × 3 seed × 2 mức `a_max`; chạy sau sửa callback `stop` trên tiền thân của HEAD này. Trong 30 lượt APF thuộc S1–S4, `a_max=5`, có **15 hoàn thành**, **1 va chạm** (S1-medium, N=10, seed=0), **14 hết thời gian**; 15 ca hoàn thành đã được kiểm tra riêng cả ngưỡng tốc độ. S3-U: 0/6 hoàn thành, 0/6 va chạm. S5 nhóm N=10 không giới hạn gia tốc có vận tốc số học phi thực tế. CSV nằm ngoài repo; kết quả này chưa được tái chạy ở HEAD `c144707`. **Không va chạm không đồng nghĩa tới đích; 312 test đạt không chứng minh mọi quỹ đạo an toàn.**

## 6. Các vấn đề cần giải quyết

| Hiện tượng và bằng chứng | Đã xử lý / chưa biết | Cách kiểm chứng tiếp |
|---|---|---|
| S1-medium, N=10, seed=0, `a_max=5`: mẫu đầu chạm vật cản ở 22,19 s, khoảng hở −0,00423 m (`docs/t13b-validation-report.md`, `t13b-s1-analysis-report.md`). | Đã đối chiếu lực, bão hòa và reset; chưa chứng minh một nguyên nhân duy nhất hay an toàn giữa các mẫu. | Chạy đối chứng có event/ước lượng sai số gần tiếp xúc; kiểm tra khả thi với giới hạn gia tốc, giữ nguyên seed và ngưỡng. |
| Giảm `dt` từ 0,01 xuống 0,005–0,00125 s cho ca S1 tránh chạm ở mẫu nhưng **vẫn hết thời gian**; S3-U cũng kẹt (`t13b-rk4-validation-report.md`). | RK4 stage khớp công thức, lỗi bỏ gọi `stop` ở bước cuối đã sửa; hội tụ toàn quỹ đạo có reset chưa xác nhận. | Tách bài toán sai số tích phân khỏi chính sách thoát kẹt; so nghiệm tham chiếu/event và phân tích reset. |
| `evaluate_run.success` dùng vị trí + không va chạm; pilot dừng thêm điều kiện tốc độ, CLI YAML trả 0 nếu không va chạm (`metrics/run.py:116`, `pilot.py:56`, `scenarios/run.py:102`). | Pilot đã kiểm toán tốc độ cho 15 ca APF thành công S1–S4, không phải mọi ô; nhãn “thành công” còn tùy đường chạy. | Chốt một định nghĩa chính thức cho paper/runner và kiểm toán tất cả ô trước kết luận. |
| D010 dùng khoảng cách tới slot cuối ở T1, còn `paper/main.tex:412,789–797` viết theo slot di chuyển. | Khác biệt đã ghi trong handoff, chưa sửa paper. | Chủ paper chọn và chứng minh đúng thế thời gian, rồi mới sửa manuscript hoặc code theo một đặc tả nhất quán. |
| Paper chứng minh an toàn trong trường hợp tâm tĩnh, không bão hòa/reset (`main.tex:667`); pilot dùng tracking, bão hòa và reset. | Có kết quả mô phỏng nhưng chưa có định lý bao trùm cấu hình này; S5 không bão hòa có blow-up số. | Tách rõ mệnh đề đã chứng minh, giả thiết giới hạn gia tốc và kiểm chứng số; xem lại tính khả thi của cấu hình thử. |

## 7. Code, paper và tài liệu gốc

| Code | Manuscript | Nguồn đã có trong `references.bib` | Quan hệ / điểm cần xác minh |
|---|---|---|---|
| `baselines/khatib.py` | §Related Work, §Baselines B1 | Khatib (1986) | Thế APF cổ điển; phần đẩy cặp/đội hình là cấu hình baseline của repo, cần đối chiếu chính xác với bài gốc trước khi công bố. |
| `control/apf.py` T1 | (5)–(7), D010/Remark Moving formation | Ge & Cui (2000), Khatib (1986) | Khoảng cách đích trong thế đẩy có tiền lệ; dạng m≥3 và cách ghép tracking là lựa chọn repo, tính mới và chứng minh còn cần thẩm định. |
| T2 Morse + barrier | (8)–(10) | Morse (1929), Xu et al. (2025), Olfati-Saber (2006) | Ghép thế vật lý với rào chắn mọi cặp; không nhận là ý tưởng Morse mới. |
| T3 gyro/reset | (13), (16) | Koren & Borenstein (1991) về giới hạn APF; các hướng thoát cực tiểu ở §Related Work | Cơ chế cụ thể là đề xuất của bản thảo; hiệu quả tổng quát chưa chứng minh. |
| T4 PSD từng Hessian | (11)–(12), Lemma PSD | Higham (1988); Li et al. (2024), Han et al. (2025) | Đạo hàm thế theo thời gian và phép chiếu PSD đã có nguồn; đóng góp tích hợp, tính đúng và lợi ích thực nghiệm phải so đối chứng. |
| `tracking.py`, `reference.py` | Remark Moving formation | Nền tảng từ các nguồn trên | D009/D010 chưa được phản ánh nhất quán trong paper; chưa có định lý cho tracking. |

**Năm bài nên đọc trước** (tên/năm/DOI được đối chiếu với bibliography và trang nhà xuất bản, bản tác giả hoặc chỉ mục khoa học; tôi mới đọc metadata/abstract hoặc đoạn đầu, **chưa thẩm định toàn văn**):

1. [Khatib, *Real-Time Obstacle Avoidance for Manipulators and Mobile Robots* (1986), DOI 10.1177/027836498600500106](https://journals.sagepub.com/doi/10.1177/027836498600500106). Hỏi: thế đẩy FIRAS và giả thiết điều khiển gốc là gì? Quyết định cách mô tả B1 và mức độ “cổ điển” của so sánh.
2. [Ge & Cui, *New Potential Functions for Mobile Robot Path Planning* (2000), DOI 10.1109/70.880813](https://doi.org/10.1109/70.880813). Hỏi: chuẩn hóa theo khoảng cách đích được định nghĩa và chứng minh ra sao? Quyết định cách trích dẫn T1/GNRON, tránh gán tính mới sai.
3. [Olfati-Saber, *Flocking for Multi-Agent Dynamic Systems: Algorithms and Theory* (2006), DOI 10.1109/TAC.2005.864190](https://doi.org/10.1109/TAC.2005.864190). Hỏi: cấu hình lưới α, phản hồi dẫn đường và tránh vật cản gốc là gì? Quyết định đặc tả/cài đặt B2 công bằng.
4. [Han et al., *Enhancing Collision-Free Formation Control in Multiagent Systems: An Approach Based on Time-Derivative of Artificial Potential Functions* (2025), DOI 10.1109/TCYB.2025.3565303](https://pubmed.ncbi.nlm.nih.gov/40338705/). Hỏi: thành phần Hessian/đạo hàm thế và giả thiết an toàn của họ cụ thể ra sao? Quyết định B3 và giới hạn phát biểu về T4.
5. [Higham, *Computing a Nearest Symmetric Positive Semidefinite Matrix* (1988), DOI 10.1016/0024-3795(88)90223-6](https://www.sciencedirect.com/science/article/pii/0024379588902236). Hỏi: chiếu trị riêng lên nửa dương bảo đảm điều gì, có điều kiện số nào? Quyết định phần chứng minh phép chiếu T4 và kiểm thử số.

Trang IEEE của Ge/Olfati chỉ mở trang DOI yêu cầu JavaScript trong lần tra cứu này; Han có abstract ở PubMed, Khatib có bản PDF từ Stanford, Higham có trang nhà xuất bản. Vì chưa đọc toàn văn năm bài, **đánh giá tính mới và độ đúng của baseline theo nguồn gốc còn thiếu**. DOI ở đây là đường đọc, không phải chứng nhận rằng code đã tái hiện đúng từng bài.

## 8. Hai sơ đồ để giữ đúng ranh giới hiện trạng

**A. Pipeline hiện tại** (`run_scenario`; nhánh B1 chỉ được chọn trong `pilot.py`):

```mermaid
flowchart TD
    A["YAML load_scenario hoặc make_scenario(seed)"] --> B["Scenario: p0, v0, slots, graph, obstacles, SimConfig"]
    B --> C{"Có reference?"}
    C -- "không" --> D["APFController tĩnh"]
    C -- "có" --> E["TrackingController + StraightPath"]
    B -.->|pilot chọn B1| F["KhatibController"]
    D --> G["simulate: controller → sat(a_max) tại mỗi stage RK4"]
    E --> G
    F --> G
    G --> H["Tích phân p,v → StallReset nếu APF → chiếu v_max nếu đặt"]
    H --> I["Tính lệnh tại state mới → stop va chạm/đích pilot → log theo stride"]
    I -->|chưa dừng| G
    I -->|dừng/hết hạn| J["Trajectory t,p,v,u"]
    J --> L["run_scenario: lưu NPZ, PNG, GIF"]
    L --> K["collision_mask + evaluate_run trên mẫu log"]
    K --> M["RunResult.metrics"]
    J -.->|pilot| P["evaluate_run"]
    P --> Q["pilot.csv"]
    classDef live fill:#d9f3df,stroke:#327a46;
    classDef pilot fill:#fff1ce,stroke:#a47820;
    class A,B,C,D,E,G,H,I,J,K,L,M live;
    class F,P,Q pilot;
```

Chú giải: **xanh** = đường chạy hiện có; **vàng** = nhánh baseline chỉ trong pilot. `stop` được gọi sau reset/chiếu tốc độ và sau khi đã tính lệnh ở trạng thái mới; một va chạm xảy ra **giữa** hai mẫu không được phát hiện như event liên tục.

**B. Lộ trình từ hiện trạng**, các bước chưa triển khai không phải kết quả:

```mermaid
flowchart LR
    A["Có: APF, B1, test, pilot nhỏ"] --> B["Đang làm: chốt T13b, metric, paper D010"]
    B --> C["Kế hoạch: B2–B5 + review nguồn gốc"]
    C --> D["Kế hoạch: runner tái lập + tuning công bằng"]
    D --> E["Kế hoạch: Monte Carlo, ablation, CI, Results"]
    E --> F["Kế hoạch: ROS 2/PX4/Gazebo SITL, S6"]
    classDef live fill:#d9f3df,stroke:#327a46;
    classDef doing fill:#fff1ce,stroke:#a47820;
    classDef planned fill:#e5e8ef,stroke:#69758e;
    class A live;
    class B doing;
    class C,D,E,F planned;
```

Chú giải: **xanh** = đã có code; **vàng** = đang điều tra; **xám** = kế hoạch trong `plan.md`/`main.tex`.

## 9. Code và paper nên đi song song ra sao?

| Mốc và câu hỏi nghiên cứu | Code/thực nghiệm | Paper tương ứng | Bằng chứng để chuyển mốc |
|---|---|---|---|
| 1. T13b: giới hạn gia tốc 5 m/s² và RK4 có thể giữ an toàn, hoàn thành nhiệm vụ không? | Kiểm chứng S1 event-aware và sai số, tách S3-U kẹt, đo reset/saturation; giữ ca thất bại cố định. | Chỉnh Remark Moving formation theo quyết định D010 sau khi chốt phương pháp; ghi rõ giả thiết định lý. | Báo cáo tái lập với clearance/đích/tốc độ, lý giải sai số và tiêu chí nghiệm thu; không che ca thất bại. |
| 2. Baseline có đúng nguồn và so sánh công bằng không? | Đọc bài gốc; cài B2–B5 theo spec/review, thử ca chuẩn và cùng đường tham chiếu/giới hạn khi phù hợp. | Cập nhật §Related Work, §Baselines, mô tả rõ phần repo thêm vào baseline. | Test tái hiện đặc trưng nguồn gốc, reviewer độc lập chấp nhận; không đổi giao thức chỉ để cải thiện tỷ lệ. |
| 3. Kết quả có tái lập và gain có công bằng không? | Runner T16 ghi config, seed, commit; T17 tuning cùng ngân sách; thống nhất định nghĩa success/tốc độ. | Chốt §Metrics, §Initial parameters và protocol. | Một lệnh tái chạy được bảng pilot/mẫu kiểm tra, log đầy đủ, schema cố định. |
| 4. T1–T4 mang lợi ích nào? | T18 chạy S1–S5, hai chế độ gia tốc, sweep, ablation A1–A4 cùng A2′/A3′/A4′ trong paper. | Viết Results, giới hạn và kết luận chỉ theo dữ liệu; so với các nguồn đã đọc đủ. | Bảng mỗi ô đủ mẫu, khoảng tin cậy (CI) 95%, đối chứng cặp, hình trajectory/jerk, không có lỗi số chưa giải thích. |
| 5. Kết quả điểm khối lượng có chuyển sang SITL không? | T20 ROS 2/PX4/Gazebo, gồm S6 có gió/trễ/mất gói theo protocol, sau khi thí nghiệm chính ổn định. | Viết riêng Layer 2 và giới hạn mô hình. | Log SITL thực, cấu hình gió/trễ, so an toàn và sai số; không suy từ Layer 1. |

Lộ trình này **không hứa** Q1/Q2 hay ngày hoàn thành: chất lượng công bố phụ thuộc vào chứng minh, so sánh với công trình gốc, kết quả tái lập và đánh giá phản biện.

## 10. Bạn nên đọc theo thứ tự nào?

1. Mở `configs/scenarios/demo_sphere.yaml` rồi `scenarios/run.py:47`, `scenarios/io.py:94`, `sim/core.py:212`: theo một lượt bay từ input đến file. Quyết định: tiêu chí nào gọi là “đến đích”.
2. Đọc `control/apf.py:208`, `tracking.py:84`, `reset.py:62`, rồi paper §Problem Formulation, (4)–(16), Remark Moving formation: xác định lực nào tác động ở từng tình huống và chốt D010 với paper.
3. Đọc `docs/t13b-validation-report.md`, `docs/t13b-s1-analysis-report.md`, `docs/t13b-rk4-validation-report.md` cùng §Analysis/§Limitations của paper: phân biệt chứng minh tĩnh với pilot tracking có bão hòa; quyết định ưu tiên an toàn số hay thay đổi luật điều khiển.
4. Đọc lần lượt Ge/Cui, Khatib, Olfati-Saber, Han, Higham ở §7, bắt đầu từ công thức và giả thiết, rồi mới so với code. Quyết định cách mô tả kế thừa, B2/B3 và đóng góp có thể bảo vệ.
5. Cùng chốt **bốn việc**: (i) công thức T1 khi tracking và chứng minh tương ứng; (ii) định nghĩa success có cần ngưỡng tốc độ hay không; (iii) tiêu chí nghiệm thu S1/S3-U trước tuning; (iv) phạm vi baseline và protocol giữ nguyên cho paper. Sau đó mới triển khai mốc kế tiếp.
