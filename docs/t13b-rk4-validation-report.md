# Kiểm chứng RK4 cho T13b — 2026-11-16–17

## Kết luận hiện tại

Các stage RK4 và bão hòa khớp công thức; chưa phát hiện lỗi công thức RK4.
Đã sửa lỗi callback `stop` không được gọi ở bước cuối do phép OR ngắn mạch.
Lỗi đó không giải thích va chạm S1. Độ nhạy bước tích phân ở gần vật cản được
xác nhận, nhưng chưa chứng minh hội tụ hay đủ căn cứ thay bước mặc định hoặc
thiết kế tích phân. T13b chưa đạt: pilot nghiệm thu trước đó có va chạm, và
D010 còn mâu thuẫn với paper.

## Phiên bản và phương pháp

HEAD `1c2df319681cf41cc451ef6ace058176c1ee389a`. Ban đầu có thay đổi chưa
commit ở `docs/handoff.md`, `scripts/pilot.py`, `src/uavapf/metrics/run.py`,
`src/uavapf/scenarios/run.py`, và hai báo cáo T13b chưa theo dõi; đã giữ nguyên.
Đối chiếu D002, D004–D006, D009–D010, `docs/specs/T03-sim.md`,
`docs/specs/T13b-tracking.md`, `paper/main.tex` và code hiện tại.

Tám lượt chẩn đoán được chạy **trước** khi sửa callback cuối; bản diff thời điểm
chạy được lưu ở `C:\Setup\UAV-RK4-validation-20261116\git-diff.patch`. Sửa đổi
sau đó chỉ gọi `stop` tại bước cuối, không thay state hay các stage, và trong các
lượt hết thời gian cả va chạm lẫn điều kiện tới đích đều không xảy ra tại mẫu
cuối. Vì vậy các phép so sánh state trước thời điểm reset không chịu tác động của
sửa đổi này. Pilot mới chạy **sau** sửa đổi.

S1-medium, wedge, N=10, seed=0, default gains/geometry, `v_max=None`, tracking,
`log_every=1`; a_max=5 hoặc ∞. So sánh bản cấu hình đã sinh xác nhận geometry,
trạng thái đầu, reference và gains giống nhau; chỉ dt và a_max khác. Thời hạn
53,8388347648 s, simulator làm tròn lên bước cuối, thời gian log cuối 53,84 s.
Mỗi ca tạo lại controller và reset, dùng cùng quy tắc dừng như `scripts/pilot.py`.

`UAVAPF_RESULTS=C:\Setup\UAV-RK4-validation-20261116`: mỗi ca có `scenario.yaml`,
`trajectory.npz`, `stages.csv`, `summary.json`; gốc có HEAD, diff, helpers,
`comparison.csv` và `clearance-convergence.png`. Helper: từ repo root, đặt biến
Windows theo AGENTS.md, đặt `UAVAPF_RESULTS` vào **thư mục mới**, rồi chạy
`uv run --locked python .pytest_tmp/codex/rk4_validation.py`; chạy tiếp
`rk4_compare.py` với cùng biến. Bản sao helper cũng có trong thư mục kết quả.

## Kiểm tra stage và sự kiện

- `src/uavapf/sim/core.py:160`: k2/k3/k4 dùng thời gian t+h/2, t+h/2, t+h và
  đúng các trạng thái tạm tương ứng; tổng trọng số 1,2,2,1 đúng RK4. Các state
  tạm được tạo riêng; input không bị sửa với controller thuần của dự án.
- `core.py:251` và `tracking.py:90`: controller được đánh giá tại từng stage,
  reference dùng thời gian stage; saturation chuẩn từng UAV được áp dụng trước
  khi dùng gia tốc stage. k1 được tái sử dụng như lệnh log, không giữ lệnh trong
  cả bước. Kiểm tra độc lập với một controller phụ thuộc state và thời gian xác
  nhận đủ bốn thời gian/state và bão hòa; `tests/test_t03_sim.py` còn kiểm tra
  giải tích, bậc bốn cho bài toán trơn, năng lượng, input purity và I/O.
- `core.py:272`: thứ tự là tích phân → reset → chiếu tốc độ → tính lệnh log →
  stop → log. Trước sửa, `step == n_steps or stop(...)` không gọi stop ở bước
  cuối, trái hợp đồng kiểm tra sau mỗi bước. Đổi thành tính `stopped` trước khi
  xét bước cuối; không thay số lần gọi controller hoặc reset. Kiểm tra độc lập
  thất bại trước sửa và đạt sau sửa, kể cả thứ tự reset/chiếu/stop.
- `core.py:97,274`: số bước là ceil có dung sai; thời gian = số bước × dt và
  mẫu cuối luôn được ghi. Vị trí/vận tốc/lệnh cả tám ca hữu hạn ở các stage
  được gọi và mẫu log; không suy rộng ra ca khác.
- `stages.csv` ghi các lời gọi thực của controller trong 20–22,2 s; k1 được
  log tại cuối bước trước và được tái sử dụng. Gia tốc áp dụng trong CSV tính
  lại bằng đúng `saturate_norm` của simulator tại state stage; vector toàn đàn,
  clearance tới vật cản 7 và gần nhất, khoảng cách cặp, sai số tracking và clamp
  đều được ghi. Ở dt=0,01 cap 5, stage 2 và 3 tại 22,185 s nằm trong vật cản
  (clearance −0,001686 và −0,001811 m), stage 4 và mẫu cuối tại 22,19 s cũng
  âm. Trong cửa sổ có 4 stage/mẫu gọi với clearance ≤0 và 6 gọi vào clamp.
  Stage trung gian không nhất thiết là điểm trên nghiệm vật lý liên tục; lấy mẫu
  cuối bước cũng không xác định thời điểm tiếp xúc liên tục chính xác.

## So sánh bước thời gian

| dt (s) | a_max | Kết quả | t dừng (s) | Clearance min (m) | Cặp min (m) | Reset | Thời gian chạy (s) |
|---:|---:|---|---:|---:|---:|---:|---:|
| 0,01 | 5 | Va chạm | 22,19 | −0,004229 | 1,057692 | 0 | 2,0 |
| 0,005 | 5 | Hết thời gian | 53,84 | 0,064493 | 0,895683 | 19 | 11,1 |
| 0,0025 | 5 | Hết thời gian | 53,84 | 0,100767 | 0,895715 | 19 | 23,1 |
| 0,00125 | 5 | Hết thời gian | 53,84 | 0,113636 | 0,896128 | 19 | 43,1 |
| 0,01 | ∞ | Hết thời gian | 53,84 | 0,931050 | 1,057705 | 18 | 5,1 |
| 0,005 | ∞ | Hết thời gian | 53,84 | 0,931050 | 1,057705 | 18 | 11,0 |
| 0,0025 | ∞ | Hết thời gian | 53,84 | 0,931050 | 1,057702 | 18 | 21,3 |
| 0,00125 | ∞ | Hết thời gian | 53,84 | 0,931050 | 1,057702 | 18 | 42,7 |

Thời gian trên gồm chi phí wrapper đo stage, khác độ dài lượt do stop; không phải
benchmark độc lập của integrator. Sự kiện reset đầu tiên của các lượt không va chạm
nằm sau 25,4 s. Tới 22,18 s các lượt có cùng lịch sử chưa reset/chưa dừng, nên
so sánh state cùng thời gian có ý nghĩa trước các sự kiện đó. So với dt=0,00125:

| cap | dt (s) | Sai khác vị trí lớn nhất 22,18 s (m) | Sai khác vận tốc lớn nhất (m/s) |
|---|---:|---:|---:|
| 5 | 0,01 | 0,170784 | 0,190615 |
| 5 | 0,005 | 0,058184 | 0,075418 |
| 5 | 0,0025 | 0,017546 | 0,022372 |
| ∞ | 0,01 | 0,00000827 | 0,00001322 |
| ∞ | 0,005 | 0,00000265 | 0,00000432 |
| ∞ | 0,0025 | 0,000000558 | 0,000000898 |

Đây là so sánh với bước nhỏ nhất, không phải nghiệm chính xác; không áp đặt bậc
RK4 lý tưởng cho bài toán bão hòa và lực cứng. Chưa đủ xác nhận hội tụ an toàn.
Về sau reset xảy ra ở thời điểm khác nhau (đầy đủ trong JSON), nên khác biệt toàn
quỹ đạo không thể quy hết cho RK4. Các ca không va chạm vẫn kẹt với sai số đích
cuối lớn nhất khoảng 11,8 m; không nhầm với hoàn thành nhiệm vụ.

Sau sửa callback, ngày 2026-11-17 chạy thêm dt=0,000625 s đến 22,2 s trong cả
hai chế độ, dùng kịch bản và luật như trên, để khảo sát riêng đoạn **trước reset**;
đây không phải kết quả nhiệm vụ đầy đủ. Không reset và không có tiếp xúc ở các
mẫu trong hai lượt. Sai khác vị trí/vận tốc lớn nhất tại 22,18 s so với dt=0,00125
lần lượt là 0,008200 m / 0,010443 m/s khi cap 5, và 2,15e−7 m / 3,50e−7 m/s
khi không cap. Clearance nhỏ nhất đến 22,2 s tương ứng 0,119291 m và 1,030141 m;
thời gian chạy 28,84 s và 30,52 s, trong lúc pilot cũng hoạt động. Kết quả ủng hộ
xu hướng hội tụ trên đoạn này nhưng chưa chứng minh an toàn giữa các mẫu hoặc
hội tụ toàn bộ quỹ đạo hybrid. Cấu hình, helper, diff, HEAD và trajectory trong
`C:\Setup\UAV-RK4-refined-20261117`. Lệnh từ repo root, sau khi đặt các biến
môi trường D007 và `UAVAPF_RESULTS` vào một thư mục mới ngoài repo:
`uv run --locked python .pytest_tmp/codex/rk4_refined.py`.

## Hồi quy và nghiệm thu

Sau sửa: `uv run --locked pytest -q tests/test_t03_sim.py`: 35 passed;
`uv run --locked pytest -q tests/test_t13b_tracking.py`: 17 passed;
`uv run --locked pytest -q`: 312 passed; không failed/skipped. Ruff check và
format đạt. Pytest có cảnh báo không ghi được `.pytest_cache`, nhưng test dùng
basetemp riêng và không bỏ qua kiểm tra. Phép kiểm tra độc lập stage/stop đạt.

### Pilot sau sửa callback

Ngày 2026-11-17 chạy `uv run --locked python scripts/pilot.py --seeds 3 --n 5 10
--workers 2` với `UAVAPF_RESULTS=C:\Setup\UAV-RK4-pilot-20261117`. CSV
`pilot/pilot.csv` có đúng 168 tổ hợp duy nhất trong lưới 7 scenario × 2 phương
pháp × 2 N × 3 seed × 2 a_max; HEAD và diff liên quan lưu cùng thư mục. Lượt
trước đó bị gián đoạn chưa có CSV và không được dùng làm kết quả mới.

Mỗi ô dưới có 6 lượt; số ghi là **thành công theo metric vị trí / va chạm**.
Metric `success` của CSV xét đạt vị trí đích, còn điều kiện dừng `pilot.py`
thêm yêu cầu tốc độ <0,05 m/s. Đã tái chạy riêng toàn bộ 15 ca APF S1–S4,
a_max=5 mà CSV báo thành công: cả 15 dừng do đạt đồng thời vị trí và tốc độ;
chi tiết ở `pilot/arrival-audit.json`. Trong 30 lượt này: **15 hoàn thành, 1 va
chạm, 14 hết thời gian**. Ca va chạm duy nhất S1-medium, N=10, seed=0. S3-u
có 0/6 hoàn thành và 0/6 va chạm; sáu lượt hết thời gian. Các ô khác bên dưới
chưa được kiểm toán lại điều kiện tốc độ, nên là kết quả theo metric CSV.

| Scenario | a_max (m/s²) | APF thành công / va chạm | B1 thành công / va chạm |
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

S5-groups không giới hạn, APF N=10 seeds 0,1,2 vẫn có vận tốc cực đại lần lượt
khoảng 1,35e14, 1,81e21, 1,47e26 m/s: mất ổn định số, không phải vận tốc thực.
Đây là kiểm tra bổ sung, tách khỏi tiêu chí S1–S4. Tổng `wall_s` cộng 168 lượt
trước/sau lần lượt 347,71 / 341,70 s; đó là tổng thời gian từng lượt, không phải
thời gian thực thi song song và hai lần có tải máy khác nhau, không chứng minh
tăng/giảm hiệu năng. Giá trị gốc và bảng chi tiết trong hai CSV.

**Verdict:** test T03 và T13b đạt; kiểm tra thứ tự/stage đạt sau sửa callback;
chưa chứng minh hội tụ hoặc có phương án số mới để khẳng định độ chính xác ở
vùng cứng; tiêu chí pilot S1–S4 APF a_max=5 không va chạm **chưa đạt (1/30)**;
S3-u còn thất bại nhiệm vụ. Không sửa dt mặc định, gains, reference, hình học,
seed, threshold hoặc paper. D010 dùng slot cuối (`control/apf.py:235`), còn
`paper/main.tex:412,789–797` mô tả slot di chuyển; mâu thuẫn này vẫn mở.

Phương án tiếp: kiểm tra hội tụ thêm trên cửa sổ trước reset với bước nhỏ hơn,
hoặc solver tham chiếu có event và xác minh tolerance; đo chi phí. Nếu cần thay
số bước tích phân nội bộ, phải đặc tả tách log/reset/stop và số lần gọi controller
theo D002 trước khi triển khai. Nếu nghiệm hội tụ vẫn có va chạm thì chuyển sang
phân tích tính khả thi khi bão hòa/controller; xử lý kẹt là việc riêng.
