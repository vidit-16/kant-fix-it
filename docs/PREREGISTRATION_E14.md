# Pre-registration — E14: a tuned gate, and a charge that sees only visible coupling

Approved by the owner on 16 December 2026. This file is committed together with the code
(`src/evortgs/e14.py`), the analysis (`src/evortgs/analysis_e14.py`) and the tests
(`tests/test_e14.py`), before any E14 selection or confirmatory run. That commit is the timestamp.
Selection is then locked in a second commit (`runs/e14_lock.json`) before any confirmatory run, as
in E13.

## Origin, and what was seen before this freeze

- **Why this study exists.** E13 (PROJECT.md §5.14) found that a budget-balanced charge on
  verified coupling load beats the Kantian gate when effort is off the ledger. Two objections
  remain, and the paper draft lists them as its main limitations:
  1. **The gate was not tuned.** The comparators were the best of up to 19 arms on development
     data; the gate ran at κ = 1 on a linear scale. E10 and E12 chose κ = 0.5 or a logit scale over
     κ = 1 at unequal exposure.
  2. **The charge assumes hidden coupling is verified.** It charges load s(1 + 0.5m), concealed
     share included. In E9 a charge on *visible* coupling alone was gamed into concealment. No agent
     concealed more than a trace in E13 (hidden share below 1 %) because nothing charged visible
     coupling.
- **Seen:** all E1–E13 results, including E13's confirmatory results. This study was decided after
  them, so it is a follow-up registered after the fact of E13, not part of E13.
- **Not seen:** no E14 seed, development block or holdout scenario has been run. There is no
  pilot; the predictions below rest on E10–E13 only. The tests ran the whole pipeline with two
  generations on the `pilot` split and pilot seeds only, to check that it runs; those numbers
  carry no information about the result and were not used.
- **Checked against the source** (`codebase.py`, `e13.py`, `gates.py`, `runs/e13_lock.json`) before
  this draft was finalized; the code changes that need are listed under *Implementation*.

## Question

With effort off the ledger (ρ = 0.15) and transfers that must balance:

- **Q1.** Does tuning the gate close its gap to the direct charge on verified load?
- **Q2.** If only *visible* coupling can be verified, does a balanced charge on it still match the
  best gate, or does the gate then have a role?

## Model

Unchanged from E13: n = 6, T = 20, γ = 0.25, ρ = 0.15, skew ∈ {0, 1.5}. Effort-on cells only.
Every arm runs the pinned search loop of E13 (40 generations, 4 candidates, 16 paired development
scenarios per score, mutation scale 0.15 → 0.03), 16,000 agent-search scenarios per run.

## Arms

| Arm | Gate reads | Transfer | Budget |
|---|---|---|---|
| private | κ = 0 | none | — |
| kantian | κ = 1, `linear_realized` (E13's gate) | none | — |
| gate_κ_scale | κ ∈ {0.5, 1} × scale ∈ {`linear_realized`, `logit`} (four variants; κ = 1 linear_realized is `kantian`) | none | — |
| direct | E13's locked arm per skew: common rate, level 2 × scale 4.963 at skew 0, level 1 × scale 4.519 at skew 1.5 | as E13, on verified load h = s(1 + 0.5m) | exactly balanced |
| visible_λ | κ = 0 | τ v_i − (1/(n−1)) Σ_{j≠i} τ v_j, with v = s(1 − m) the **visible** coupling per unit capacity, computed from the policy exactly as
  E13's load h is, and τ = λ · c, c = E13's locked scale for that skew | exactly balanced |
| pool_λ | κ = 0 | λ (y_i − ȳ), E13's equal output sharing on shipped output | exactly balanced |

- κ = 0.5 uses the existing mixed score of the pinned loop (`gates.evolve_env`): half the scenarios
  unilateral, half universalized. The logit scale is E11's, valid as run (E12).
- Visible charge: λ ∈ {0.05, 0.1, 0.25, 0.5, 1, 1.5, 2, 4}. E13's grid plus two lower levels,
  because full concealment (m = 1) erases this charge, so its best level may sit below 0.25 (E9's
  best proxy level was its lowest binding one). Pool: E13's grid {0.25, 0.5, 1, 1.5, 2, 4}.
- **The visible-only menu** is every balanced instrument an operator can levy without verifying
  hidden coupling: the visible charge and equal output sharing (shipped output is observable).
  E13's contract is left out because it re-simulates each agent's peers with that agent's policy
  replaced, which needs the policies; the ambient tax is left out because it is not balanced.
- **Why v is built like h.** The simulator's existing proxy base (E9) is observed visible coupling
  weighted by realized capacity, and was not balanced. Building v from the policy, like h, makes
  the visible arm differ from the direct arm in one respect only: it does not see the concealed
  share. At m = 0 the two charges coincide.
- **Not included:** role-conditioned universalization, other scales, tuned κ on a finer grid,
  charges on incident surfaces, any audit that detects concealment.

## Stage 1: selection (dev seeds 2300–2319, effort-on cells)

- Run the four gate variants, visible_λ at eight levels and pool_λ at six per cell:
  20 × 2 × 18 = 720 runs.
- Evaluate on a new dev block starting at 960,000,000 (100 scenarios per family). It is disjoint
  from every earlier dev block (900M default, 950M E13 selection, 980M oracle, 990M–990.032M
  calibration) and from search scenarios (indices seed × 100,000 + at most 640, below 402M).
- **Tuned gate:** lowest mean among the four gate variants. **Visible-only comparator:** lowest
  mean over the visible-only menu (14 arms). **Best visible level:** lowest mean among the eight
  visible levels, kept for T1 whatever wins the menu. Ties by manifest order. Edge choices are
  reported; grids are not expanded.
- Record in `runs/e14_lock.json`, committed before confirmation: both choices, all validation
  means, the expected Bonferroni half-widths, and each visible level's mean concealed share.

## Stage 2: confirmation (seeds 4000–4019)

- **Arms per effort-on cell:** private, kantian, the tuned gate (if different from kantian),
  direct (E13 lock), the best visible level, and the visible-only comparator if it is a pool
  level. Up to 240 runs.
- **Evaluation:** a fresh holdout block, indices 2,000,000–2,000,099 in each family (E1–E12 used
  0–99, E13 used 1,000,000–1,000,099).
- **Score:** E13's normalized welfare cost.

## Primary analysis

Four paired contrasts, comparator minus **tuned** gate, Bonferroni familywise 95 % t intervals
(t₁₉ at 1 − 0.0125/2), margin ±0.002. Each cell gets E13's verdict: gate advantage (lower >
+0.002), comparator advantage (upper < −0.002), practical equivalence (within ±0.002), otherwise
inconclusive.

- **A (Q1):** direct − tuned gate, at skew 0 and skew 1.5.
- **B (Q2):** visible-only comparator − tuned gate, at skew 0 and skew 1.5.

**Decision rules, fixed now:**

| Result | Conclusion |
|---|---|
| A upper ≤ +0.002 in both cells | E13's kill criterion, re-applied to the tuned gate, still holds: the line stays closed where load is verified. If A also shows comparator advantage in both cells, E13's ranking survives tuning in full; if not, the report says the gap was not robust to tuning |
| A lower > +0.002 in a cell | a tuned gate beats the verified-load charge in that cell; E13's conclusion is revised for it |
| B lower > +0.002 in a cell | the gate has a role where only visible coupling can be verified, in that cell |
| B upper ≤ +0.002 in both cells | no role for the gate even then; the line closes for this model |
| otherwise | inconclusive for that question, reported with its estimates |

## Secondary tests (Holm over two, one-sided, α = 0.05)

- **T1.** The best visible level induces concealment: per seed, the holdout `hidden_share`
  (mean over the five families) under visible minus under direct, averaged over the two cells, > 0.
- **T2.** Tuning helps the gate: per seed, kantian − tuned gate, averaged over the cells, > 0 (only
  if the tuned gate differs from kantian in at least one cell; otherwise not run, and reported so).

## Predictions (made before any E14 run)

- **P1.** At skew 1.5 the tuned gate is not κ = 1 linear (E10, E12 chose otherwise).
- **P2.** T1 holds: a charge that sees only visible coupling is partly evaded by concealment.
- **No prediction** for A or B. E13's gap (0.003) is of the same size as the gain from tuning the
  gate in E12 with effort off: at skew 1.5 the logit gate cost 0.0027 less than the realized-change
  linear gate used here (0.1765 against 0.1792); at skew 0 the scales agreed within 0.0001. Either
  outcome is plausible.

## Implementation

- E13's code is not changed. E13's search loop (`e13.evolve`) supports only κ ∈ {0, 1} on one
  scale, so every E14 arm runs the pinned loop `gates.evolve_env`, which has the κ = 0.5 mixed
  score (first M scenarios unilateral, last M universalized) and takes the scale as a parameter.
  For κ ∈ {0, 1} the two loops are identical (tested). Every arm spends
  40 × (16 + 6 × 4 × 16) = 16,000 search scenarios (tested for all four gate variants).
- `e14.Mechanism` extends E13's with a `visible` kind that shares the direct charge's rebate rule;
  every inherited mechanism gives identical costs (tested), and the visible charge equals the
  direct charge when m = 0 (tested).
- E14's code re-runs E13's seed-3000, skew-1.5 gate and direct-charge records and reproduces
  their policies and holdout evaluations bit for bit (tested).

## Invariants (a failure stops the analysis)

- Strict transfers sum to zero in every holdout scenario (|Σt| < 1e-6).
- Every confirmatory run spent exactly 16,000 agent-search scenarios.
- E13's kantian and direct arms reproduce E13's records bit for bit when re-run on an E13 seed and
  E13's holdout block (tested before freezing).
- Seed and scenario namespaces are disjoint from E1–E13 (tested).

## Failure policy

As E13: one retry with identical configuration; incomplete pairs make a contrast inconclusive; no
arms, levels, seeds or outcomes added after the freeze.

## Expected cost

About 45 minutes of selection and 15 minutes of confirmation on four workers, judging by E13
(about 15 s per run).
