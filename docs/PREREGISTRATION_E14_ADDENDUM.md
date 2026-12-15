# E14 addendum — a post hoc check declared before confirmation

Committed with the E14 selection lock (`runs/e14_lock.json`), before any confirmatory run. It does
not change the registered protocol, its arms, its tests or its decision rules. Everything here is
**post hoc**: it was decided after the selection results were seen, and it is reported beside the
registered result, never in place of it.

## What prompted it

- In selection, the visible charge collapsed at every level from 1 up: agents hid all of their
  coupling (hidden share 1.00) and cost rose to about 0.37 (skew 0) and 0.35 (skew 1.5).
- A direct check on 64 pilot scenarios at a selected non-concealing profile showed why. One
  agent's private saving from full concealment turns positive between λ = 0.5 and 0.75 at both
  skews (skew 0: −0.31 at 0.5, +0.83 at 0.75; skew 1.5: −0.88 at 0.5, +0.16 at 0.75).
- The registered grid jumps from 0.5 to 1, so it never tests the range just below that point. At
  skew 1.5 the charge was still improving at 0.5 (0.1869 against 0.1919 at 0.25). The visible-only
  comparator may therefore be handicapped by the grid, which favours the gate on Q2.

## The check

1. **Post hoc selection.** Run the visible charge at λ ∈ {0.6, 0.7} on the selection seeds
   2300–2319, both skews, with the registered settings (80 runs, `e14 phselect`).
2. **Post hoc lock.** Per skew, pick the lowest validation mean over the registered visible levels
   plus 0.6 and 0.7, ties to the earlier level (`e14 phlock` writes `runs/e14_posthoc_lock.json`).
   This is done and committed before any confirmatory run.
3. **Post hoc arm.** If the pick is not the registered best visible level, run it on the
   confirmatory seeds 4000–4019 and the E14 holdout block (`e14 E14posthoc`).
4. **Post hoc contrast.** Picked visible level minus the tuned gate, per skew, with the same
   Bonferroni intervals (t₁₉ at 1 − 0.0125/2) and ±0.002 margin as primary contrast B
   (`analysis_e14_posthoc`). Hidden share against the direct charge is reported alongside.

## How it is read

- The registered contrast B and its decision stand as registered, whatever this check shows.
- If the post hoc contrast reaches a different verdict from B, the report says that Q2's answer
  depends on tuning the visible charge near the concealment threshold. An operator who sets the
  charge just below that threshold needs to know where it lies, so a level that works only there
  is fragile; that caveat is reported with the result.
