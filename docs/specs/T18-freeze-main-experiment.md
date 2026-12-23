# T18 — Freeze the main experiment

Record the second validation round and accept D012–D018 and D020. Use the round-one
roadmap rule for failure of criterion (3) alone. Present the trade-off and ask the advisor.
Keep the threshold and omit any claim that the proposed method outperforms B4.
Record the freeze and analysis plan in D021. Use preset `proposed` for the paper method.

## Experiment definitions

Copy apf-13, b1-48, and b4-17 from tuning2's `validation.yaml`, with hashes
`c85adca1ad9f0842`, `19de63396dc55949`, and `74667b54203b58f9`, respectively.
Use wedge, seeds 1000–1099, and random S3 and S4 geometry. Acceleration limits below
are in m/s². S1 denotes S1-medium, and S3 denotes S3-line.

| File | Configurations | Cells | Runs |
|---|---|---|---:|
| main-core | Frozen trio | Nine validation cells in search2.yaml, limit 5 | 2700 |
| main-ablation | apf-13 and six one-option changes | S1 N10 at 5, 3, 2, plus S2 N5 and S4-closed N5 at 5 | 3500 |
| main-amax | Frozen trio | S1 N5/N10, S2 N10, S4-closed N5 at both 2 and 3 | 2400 |
| main-scale | Frozen trio | S1, S2, S3, S4-closed at N20 and limit 5 | 1200 |
| main-unsat | apf-13 | S1 and S2 N5/N10, S4-closed N5, all at infinity | 500 |

The ablations are `kg: 0`, `gyro_frame: relative`, `goal_cap: inf`,
`attraction_cap: inf`, `obstacle_damping: relative`, and `kr: 0`. Each is a separate
change to apf-13 without retuning. The unsaturated runs check the unsaturated safety result.
The frozen parameters are final. Additions, including planned T13h and B2, are allowed
only before the first run at seed ≥ 1000. Run all main files once at one commit.

## Analysis and reporting

The primary test is two-sided exact McNemar on success for apf-13 vs b4-17
in S4-closed N5 at limit 5, reporting the raw p-value. Report the pooled S1+S2 success
difference (N5/N10 at limit 5) alongside it, with a 95% CI from resampling whole
seeds across cells. Make no non-inferiority claim. Report collisions with Wilson
intervals per method and cell. Adjust all secondary tests with Holm within their table.
Disclose the open-S4 result and passage counts, the discovery of the loophole after
round one, the lack of ablation retuning, B4's centralised all-pairs QP and knowledge
of the acceleration limit, apf-13's lack of that knowledge, and the failure of
all methods to traverse S4 with N10.

Extend the T16 report with S4 through/around/never totals, collision Wilson intervals
over non-error runs,
raw p-values alongside Holm p-values, and medians of each method's metrics on the
same jointly successful seeds. Also report the median paired difference for each such
metric. Use a dash for unavailable S4 counts. In the optional pooled comparison, match
by (cell, seed), count discordance over cell-seed pairs, and resample seeds jointly
across cells with all selected observations for each drawn seed. The reported difference
weights each matched observation equally. Errors count as unsuccessful under T16a.
Use `--reference b4-17 --pool-config apf-13 --pool-cells` followed by the four cell IDs
`S1-medium/N5/wedge/a5`, `S1-medium/N10/wedge/a5`, `S2/N5/wedge/a5`, and
`S2/N10/wedge/a5` to produce the pooled cost in both Markdown and CSV.

## Verification

Add tests in a new test file for the freeze, runner guard, and additive report behavior.
Keep all existing tests, controllers, defaults, presets, scenarios, runner and search
files as they are. Compare the report against the supplied round-two JSONL in read-only
mode with temporary output. Stop if an acceptance number differs or an existing test fails.
Check each real file with a dry run. Execute only temporary renamed copies at seed 33
(103 jobs in total) and record outcomes and maximum per-run wall time per file.
Never execute seeds ≥ 1000 in T18. Use `--final` only with `--dry-run`.
Run the full tests and both Ruff checks before the Vietnamese handoff.
