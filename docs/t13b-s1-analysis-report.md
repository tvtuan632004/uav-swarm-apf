# Phân tích T13b S1-medium — 2026-11-16

**Kết luận:** ca nghiệm thu gốc APF, N=10, seed=0, dt=0,01 s, a_max=5 m/s²
va chạm vật cản lúc 22,19 s. Hai phép chạy mới với dt nhỏ hơn không va chạm,
nhưng đều không tới đích. Kết quả này cho thấy độ nhạy số và bằng chứng về ảnh
hưởng của bão hòa; chưa đủ xác định nguyên nhân gốc duy nhất hoặc chứng minh an
toàn tổng quát. **T13b vẫn chưa đạt tiêu chí không va chạm.**

## Phiên bản, cấu hình và tái hiện

HEAD `1c2df319681cf41cc451ef6ace058176c1ee389a`; checkout có các thay đổi chưa
commit từ lần xác thực trước: `scripts/pilot.py`, `src/uavapf/metrics/run.py`,
`src/uavapf/scenarios/run.py`, `docs/handoff.md` và report trước. Các thay đổi
này được giữ nguyên; lần phân tích này không sửa code sản phẩm, test, paper, gains,
seed hoặc tiêu chí. Handoff có cả nội dung đã stage và chưa stage trước khi bắt đầu.
So với báo cáo trước, lần này bổ sung cặp đối chứng theo cùng thời gian, phân rã
lệnh, log reset, hai bước thời gian nhỏ hơn và trạng thái hữu hạn; 22,19 s là kết
quả mới đo được, không phải đầu vào của mô phỏng.

S1 `medium`, wedge, N=10, seed=0; tham số generator và controller mặc định,
`log_every=1`, `v_max=None`; tâm tham chiếu 1,5 m/s và 0,5 m/s², d_min=0,5 m,
ngưỡng va chạm vật cản clearance ≤ 0. Thời hạn 53,8388347648 s; simulator làm
tròn lên bước kế tiếp nên lượt hết thời gian kết thúc ở 53,84 s. Điểm dừng khớp
pilot: va chạm, hoặc mọi UAV cách **slot đích cuối** ≤0,3 m và tốc độ <0,05 m/s,
hoặc hết thời gian. Metrics dùng `final_slots=scenario.slots`; sai số bám dùng
slot hiện thời. Mỗi run lưu `scenario.yaml` với cấu hình cụ thể.

Gốc kết quả riêng: `C:\Setup\UAV-T13b-S1-analysis-20261116\run-20261116`.
Mỗi thư mục `dt-<dt>-cap-<5|none>` chứa `trajectory.npz`, `diagnostics.csv`,
`summary.json`, `resets.json`, `scenario.yaml` và `trajectory.png`. `summary.json`
ở gốc tập hợp sáu ca; `comparison.txt` có timeline và lực, `comparison-summary.json`
có mốc phân kỳ. Chỉ số UAV, vật cản, cặp đều **đánh từ 0**. Các helper nằm ngoài
checkout tại `C:\Setup\UAV-T13b-S1-analysis-20261116\diagnose.py`, `compare.py`,
`detail.py`. Để tái chạy không ghi đè, đặt `UAVAPF_RESULTS` sang một thư mục
**mới**, rồi chạy từ repo root, với các biến Windows của AGENTS.md:

```powershell
$env:UV_PROJECT_ENVIRONMENT = '.venv-codex'
$env:PYTEST_DEBUG_TEMPROOT = '.pytest_tmp/codex'
$env:UAVAPF_RESULTS = '<thu-muc-ket-qua-moi-ngoai-repo>'
$env:MPLBACKEND = 'Agg'
uv run --locked python C:\Setup\UAV-T13b-S1-analysis-20261116\diagnose.py --dt 0.01 0.005 0.0025
uv run --locked python C:\Setup\UAV-T13b-S1-analysis-20261116\compare.py
```

Mỗi thư mục ca được tạo độc quyền: nếu đã tồn tại, helper báo lỗi thay vì ghi đè.
Để tạo bảng reset và tổng hợp, chạy `detail.py` một lần sau hai lệnh trên. Lượt
thực tế dùng `diagnose.py` một lần cho 0,01 và 0,005, sau đó `--dt 0.0025`.

## Kết quả sáu ca

| dt (s) | a_max (m/s²) | Kết quả | t dừng (s) | Clearance nhỏ nhất (m) | Khoảng cách cặp nhỏ nhất (m) | Sai số đích lớn nhất khi dừng (m) |
|---:|---:|---|---:|---:|---:|---:|
| 0,01 | 5 | Va chạm vật cản | 22,19 | −0,004229 | 1,057692 | 13,3143 |
| 0,01 | ∞ | Hết thời gian, kẹt | 53,84 | 0,931050 | 1,057705 | 11,8265 |
| 0,005 | 5 | Hết thời gian, kẹt | 53,84 | 0,064493 | 0,895683 | 11,8053 |
| 0,005 | ∞ | Hết thời gian, kẹt | 53,84 | 0,931050 | 1,057705 | 11,8265 |
| 0,0025 | 5 | Hết thời gian, kẹt | 53,84 | 0,100767 | 0,895715 | 11,8053 |
| 0,0025 | ∞ | Hết thời gian, kẹt | 53,84 | 0,931050 | 1,057702 | 11,8265 |

Không ca nào đạt đồng thời điều kiện vị trí và tốc độ; trong các ca hết thời gian
không có mẫu nào có tất cả UAV trong bán kính 0,3 m từ slot đích. Tại cuối ca
không giới hạn dt=0,01, tốc độ lớn nhất chỉ 0,0000439 m/s, trong khi sai số đích
lớn nhất 11,8265 m: bằng chứng kẹt ở thời hạn này, không phải hoàn thành. Tất cả
vị trí, vận tốc và cả lệnh yêu cầu/tác dụng tại mẫu log hữu hạn; không phát hiện
mất ổn định số không hữu hạn hay lỗi thực thi trong sáu ca. Điều này không loại
trừ sai số tích phân lớn. Va chạm được phát hiện tại mẫu đầu sau bước, không nội
suy thời điểm tiếp xúc liên tục.

## Va chạm và năm giây trước đó

Ca dt=0,01, giới hạn 5: UAV 9 chạm vật cản 7, trụ vô hạn có tâm xy
(13,428681; 7,553081) m, bán kính 0,342188 m. Tại mẫu 22,19 s, vị trí UAV 9
(13,275920; 7,251618; 5,000000) m, vận tốc (1,936508; −0,441653; ~0) m/s,
tốc độ 1,98623 m/s; clearance −0,004229 m. Cặp gần nhất là (7,9), 1,48737 m,
lớn hơn d_min=0,5 m: không vi phạm khoảng cách cặp tại sự kiện, cũng không có
vi phạm trước đó (cực tiểu cả run 1,05769 m).

Bảng dưới là mẫu **ca giới hạn**, tất cả khoảng cách bằng m, tốc độ tiến lại
bằng m/s, gia tốc bằng m/s². Clearance là của UAV 9 đến vật cản gần nhất tại
mẫu đó; vật cản gần nhất đổi từ 15 sang 10 rồi 7, nên tốc độ tiến có thể đổi dấu
hoặc nhảy khi đối tượng gần nhất đổi. Cặp là khoảng cách nhỏ nhất toàn đàn; tốc
độ cặp là tốc độ UAV 9 tiến về UAV gần nó nhất, số dương là tiến lại. Sai số
hai cột cuối là của UAV 9, lần lượt tới slot hiện thời và slot đích cuối.

| t (s) | Clearance | Cặp nhỏ nhất | Tiến vật cản | Tiến UAV | Yêu cầu | Áp dụng | Bám | Đích |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 17,19 | 1,115 | 1,629 | 0,027 | −0,703 | 0,184 | 0,184 | 4,662 | 17,790 |
| 18,19 | 1,120 | 1,130 | −0,051 | −1,911 | 0,490 | 0,490 | 6,058 | 17,684 |
| 19,19 | 1,286 | 1,429 | −0,373 | −0,811 | 2,306 | 2,306 | 7,112 | 17,222 |
| 20,19 | 2,499 | 1,608 | −2,540 | 3,156 | 2,265 | 2,265 | 6,080 | 14,641 |
| 21,19 | 0,549 | 1,922 | −0,908 | 1,897 | 138,16 | 5 | 3,870 | 11,169 |
| 21,39 | 0,501 | 1,918 | 1,097 | 1,272 | 935,12 | 5 | 3,824 | 10,896 |
| 21,59 | 0,379 | 1,925 | 0,334 | 0,982 | 69,16 | 5 | 3,976 | 10,811 |
| 21,79 | 0,290 | 1,882 | 0,570 | 1,234 | 199,28 | 5 | 4,148 | 10,750 |
| 21,99 | 0,150 | 1,636 | 0,802 | 1,139 | 12705,60 | 5 | 4,217 | 10,582 |
| 22,09 | 0,0656 | 1,537 | 0,834 | 0,808 | 272084,20 | 5 | 4,196 | 10,441 |
| 22,18 | 0,00088 | 1,489 | 0,539 | 0,210 | 3,06e15 | 5 | 4,145 | 10,281 |
| 22,19 | −0,00423 | 1,487 | 0,481 | 0,131 | 2,90e15 | 5 | 4,137 | 10,261 |

Đồ thị toàn quỹ đạo có vật cản nằm trong `trajectory.png` của từng ca; đồ thị
chung đến va chạm, năm giây cuối và giây cuối lần lượt là
`comparison-common-time.png`, `comparison-last-5s.png`, `comparison-last-1s.png`
ở gốc kết quả. `diagnostics.csv` ghi chi tiết từng mẫu, cả vector vị trí, vận tốc,
lệnh và thành phần. Hình clearance của UAV 9 cũng dùng vật cản gần nhất theo mẫu.

`Trajectory.u` là lệnh sau bão hòa. Lệnh trước bão hòa được **tính lại** bằng
controller tại (t,p,v) đã log sau reset; tái áp dụng bão hòa khớp `Trajectory.u`
với sai số lớn nhất bằng 0. Tại 22,18 s clearance đã nhỏ hơn `contact_eps=0,001 m`,
nên các lệnh khổng lồ cuối bảng bị ảnh hưởng bởi clamp D005; không xem chúng là dự
báo vật lý sau va chạm. Việc tính lại không đo trạng thái/lệnh các bước con RK4;
không kết luận về bão hòa ở các bước con.

Tỷ lệ bão hòa **theo số mẫu log** của UAV 0–9 trong ca dt=0,01, cap=5 lần lượt là
0%, 0%, 0%, 0%, 0%, 0,856%, 0%, 0,721%, 0,495%, 7,252%; giây cuối UAV 9 bão hòa
ở tất cả mẫu. Các tỷ lệ của từng UAV trong mọi ca nằm trong summary. Các mẫu có
bước đều, nhưng thống kê này không phải tích phân thời gian hay thống kê RK4.

## Thành phần và đối chứng không giới hạn

Đối chiếu trên trục thời gian chung đến 22,19 s: lấy ngưỡng mô tả 0,1 m giữa
hai vị trí tương ứng, sai khác đầu tiên là UAV 9 ở 20,74 s (0,10079 m); tại mẫu
20,59 s lệnh yêu cầu của UAV 9 trong ca cap lần đầu vượt 5 m/s². Mốc 0,1 m là
quy ước chẩn đoán, không phải ngưỡng nghiệm thu. Không thể coi sự trùng thời gian
này là chứng minh nguyên nhân. Tại 22,19 s ca không giới hạn có clearance UAV 9
1,12214 m, cặp nhỏ nhất 1,52862 m; sau đó chạy tiếp đến hết thời gian, không va
chạm nhưng không tới đích.

Dùng `components(p,e,slots=slots_at(t))` với e=v−ċ. Tách hút bằng −k_a(p−slot
hiện thời), lực cặp bằng kết quả controller không vật cản trừ hút, lực vật cản
bằng chênh lực tổng và lực không vật cản; giảm chấn gồm −k_d e−k_r D e; thêm gyro
và gia tốc feed-forward. Tại 20,74 s độ lớn từng vector (m/s²) là:

| Ca | Hút | Vật cản | Cặp | Giảm chấn | Gyro | Feed-forward | Tổng yêu cầu | Áp dụng |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| cap 5 | 4,56 | 43,70 | 0,30 | 50,11 | 4,00 | 0,076 | 92,42 | 5,00 |
| không cap | 4,64 | 24,37 | 0,29 | 2,49 | 2,25 | 0,076 | 21,81 | 21,81 |

Các độ lớn không cộng đại số được do khác hướng. Các vector tái lắp khớp lệnh
controller: sai số tuyệt đối lớn nhất 1,53e−5 m/s² ở ca cap, trong đó gần tiếp
xúc lệnh cỡ 1e15; ca không cap sai số lớn nhất 1,42e−14. Lực vật cản và giảm
chấn liên quan rõ ở thời điểm phân kỳ; chưa tách được tác động nhân quả từng thành
phần. Bão hòa kéo dài không tự chứng minh nguyên nhân gốc.

Ca cap dt=0,01 không có reset trước khi va chạm. Ca không cap dt=0,01 có 18 reset
sau mốc 22,19 s: UAV 6, 7, 9 mỗi UAV 5 lần, UAV 8 ba lần. UAV 9 được cộng
Δv=0,5 m/s tại 28,93; 30,93; 32,93; 39,08; 41,08 s; độ dời sau mỗi reset một
giây chỉ khoảng 0,015–0,024 m, và cả đàn vẫn không tới đích. Đây là mô tả quan sát,
không phải đối chứng bỏ reset. Vector trước/sau cho từng sự kiện trong `resets.json`.

## Độ nhạy số và đánh giá bằng chứng

- **Đã xác nhận:** cùng bài toán và giới hạn 5, đổi dt từ 0,01 sang 0,005 và
  0,0025 đổi kết quả từ va chạm sang không va chạm ở các mẫu log; cả ba đều không
  hoàn thành. Các ca không cap đều hết thời gian, với clearance nhỏ nhất ~0,93105 m.
- **Có bằng chứng hỗ trợ:** bão hòa và các thành phần vật cản/giảm chấn có liên
  quan tới khác biệt giữa cặp cap và không cap. Kết quả an toàn nhạy với tích phân
  hoặc lấy mẫu reset/kiểm tra tiếp xúc: giữa dt=0,005 và 0,0025 sai khác vị trí
  lớn nhất trước 22,19 s là 0,0412 m, clearance cực tiểu còn khác 0,0363 m. Với
  ca không cap cùng hai dt, sai khác trước 22,19 s tối đa 3,37e−6 m. Điều này chưa
  chứng minh đã hội tụ, hay chỉ ra riêng RK4, reset hoặc clamp là nguyên nhân.
- **Chưa xác định:** nghiệm liên tục của ca giới hạn có tiếp xúc hay không, sai số
  tại các bước con, và nguyên nhân kẹt độc lập với reset. Không suy ra rằng tăng
  a_max giải quyết nhiệm vụ. Không dùng mô hình phanh thẳng làm chứng minh an toàn.

## Hướng tiếp theo, chưa chọn giải pháp

1. **Kiểm chứng số:** giả thuyết dt=0,01 không phân giải được vùng lực cứng/bão hòa.
   Bổ sung công cụ đo RK4 từng stage và nghiệm tham chiếu hội tụ với phát hiện sự
   kiện; không đổi gains. Ảnh hưởng paper: cần ghi phương pháp số và sai số. Bác bỏ
   giả thuyết cụ thể này nếu nghiệm hội tụ vẫn tái hiện va chạm với cùng thời điểm,
   và khác biệt các bước con không đáng kể.
2. **Khả thi dưới bão hòa:** giả thuyết hướng lực và giới hạn 5 không đủ tránh vật
   cản trong một số trạng thái. Phân tích gia tốc theo pháp tuyến và ràng buộc an
   toàn, rồi nếu cần thiết kế bộ điều khiển có ràng buộc trong task riêng. Ảnh hưởng
   paper: phải sửa định luật/giả thiết và chứng minh lại. Bác bỏ nếu nghiệm hội tụ
   cho thấy biên an toàn đủ và không phát sinh yêu cầu vượt giới hạn trong ca xấu.
3. **Thoát kẹt:** giả thuyết reset hiện tại không tạo tiến triển bền. Thử đối chứng
   có/không reset và nhiều cấu hình kịch bản cố định trong task riêng trước khi đề
   xuất thay quy tắc. Ảnh hưởng paper: thay reset cần phân tích hybrid lại. Bác bỏ
   nếu đối chứng cho thấy reset hiện tại tạo tiến triển và hoàn thành nhất quán.

Thiếu dữ liệu hội tụ kèm các stage, phân tích pháp tuyến và đối chứng reset nên chưa
đủ chọn hướng. `paper/main.tex:412,789–797` dùng slot di chuyển cho g_i và cross
term của U_r; D010 và `control/apf.py:235` dùng slot đích cuối. Mâu thuẫn chưa được
giải quyết; không sửa công thức hoặc bài báo trong lượt này.

## Hồi quy

Python 3.12, uv locked, môi trường `.venv-codex`, temp riêng cho mỗi lệnh:
`uv run --locked pytest -q tests/test_t13b_tracking.py --basetemp=.pytest_tmp/codex/s1-analysis-track-20261116`:
17 passed, 0 failed, 0 skipped. `uv run --locked pytest -q
--basetemp=.pytest_tmp/codex/s1-analysis-all-20261116`: 312 passed, 0 failed,
0 skipped. `uv run --locked ruff check .` và `uv run --locked ruff format --check .`
đạt. Không chạy lại pilot 168 lượt.
