# T13h — Saturation-aware tracking cap

Add keyword-only `push_cap` (m/s²) and `gyro_cap` (1/s) to `TrackingController`.
Both default to infinity and leave the existing arithmetic and outputs unchanged.
A finite cap requires absolute gyro and obstacle damping and finite capped attraction.
Cap the vector c̈ + F_att + kd ċ + kr H_a ċ by its norm. Preserve all other
force and damping terms. Cap the norm of the sum of the gyro vectors before taking
its cross product with absolute velocity.

`safe_push_cap(config, a_max)` returns the largest S satisfying the specified stopping
inequality. Set V = S/kd, Ω = kg(1 + μ), G = ΩV and K = kd + kr ka.
For fixed h = Rⁿ, solve M(ρ*) = 2S + 2G + KV, with
M(ρ) = h η (1/ρ − 1/ρ₀)ᵐ⁻¹ / ρ². At the limiting S, V² = √2 a_max ρ*.
The limit is infinite for unbounded acceleration. A finite acceleration limit requires
finite R in this calculation.

For one static sphere or infinite cylinder with constant h and a continuous-time norm
saturation, check the inward-approach speed invariant, the command cone and both braking
regimes. Define ρ** at the larger of the cone threshold √2(S + G) + KV and
the unsaturated braking threshold S + G + kr ka V + a_max/√2. Check that
ρ** > ρ* for apf-13 at all three limits. For one inbound passage that enters
ρ** at speed at most V, the minimum clearance bound is ρ** − ρ*. Exclude
variable h, small h near slots, multiple obstacles, agent pairs, resets and discrete
time from the proof. Add one test for the positive margin and braking at random states
in the wider layer.

The APF experiment option `saturation_cap` takes `none` or `auto`. Omit `none` from
resolved, stored and hashed parameters. Keep the option out of `method_defaults`.
Apply `auto` only to reference-path tracking,
using the cell's a_max and the bound Ω. An unbounded cell disables both caps. Do not
modify existing YAML or tests. Add new tests for the cap, model inequalities, 60 random
cylinder approaches at each limit, and preservation of hashes, including frozen methods.
Report a separate coarse search for contact in the isolated cylinder model.

Add two wedge trial YAML files, one for reproducing seeds 36–47 in the five specified
cells, and one for the single fixed evaluation on 48–59 with B4 and S2 N10 at limit 2.
Reconcile any discrepancy before looking at the second trial. Report outcomes and
metrics, every pair's discordant success counts, and B4 solver diagnostics. Keep results
outside version control, leave the main YAML unchanged, and never execute a seed ≥ 1000.
Record the results and their costs under D019, with a Vietnamese handoff.
D022 records the user's choice to use the cap as the paper method and leaves the main
files for a single later update with B2.
