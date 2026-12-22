# Nhật ký bàn giao

Mục mới nhất nằm trên cùng. Mỗi agent thêm một mục trước khi kết thúc phiên
(theo mẫu trong AGENTS.md §5).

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
