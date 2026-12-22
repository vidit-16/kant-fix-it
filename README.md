# Kant fix it

**Can a conscience stop self-improving AI agents from wrecking a shared system, or does it take a price?**

Six agents share one system. Each one keeps changing its own policy, testing
each change and keeping the ones that make *it* better off. Changes that help
their owner can hurt everyone else, so the system drifts somewhere worse than
anyone wanted.

This project holds everything fixed (the agents, their search budget, the
environment) and changes one thing: the rule that decides whether an agent
keeps a change. A selfish rule is compared with a Kantian one ("would I still
want this if every agent did the same?"), with welfare rules, and with prices
an operator could charge instead.

Project page: **[kant-fix-it-web.vercel.app](https://kant-fix-it-web.vercel.app)**

Paper: *Universalized policy updates versus budget-balanced transfers:
verification decides* (E13 and E14), submitted to Autonomous Agents and
Multi-Agent Systems, December 2026; not yet peer reviewed. Archived release:
[doi:10.5281/zenodo.25539905](https://doi.org/10.5281/zenodo.25539905).

## What came out

Seven pre-registered studies and a pre-registered corrected rerun, 5,010
confirmatory run records (some shared between studies), two environments:

* **The rule matters.** In a simulated interbank payment network, selfish
  agents leave the system 29 % costlier than a planner. The Kantian rule
  closes about half of that gap.
* **A price matters more.** A simple charge on payment delay beat every rule,
  including the best one, with simple and with richer agent policies.
* **When the harm can be hidden, simple prices get gamed.** In a shared
  codebase, where shortcuts add hidden coupling and incidents land anywhere, a
  charge on *visible* coupling taught agents to hide it: 99 % of the coupling
  went underground and costs rose by more than half.
* **The Kantian rule only works while agents are alike.** With equal exposure
  it matched a tax on shared damage. When some modules absorb most of the
  incidents, "what if everyone did this?" measures what an agent would suffer,
  not what it causes. The exposed agents froze, the sheltered ones ran wild,
  and the tax won.
* **Correction after an independent review (post hoc).** We had concluded
  that the Kantian rule still beats charges that keep the budget balanced.
  A reviewer found one we never tested: share shipped output equally, so the
  charges sum to zero. In this model it makes exactly the same decisions as
  the tax on damage, so that conclusion is withdrawn. The review also found
  bugs in the units study (one of its four scales was implemented wrongly);
  a corrected, pre-registered rerun (E12) reached the same verdict. Details:
  [REPORT §4.5–4.6](docs/REPORT.md), [PROJECT §5.12–5.13](docs/PROJECT.md).

* **Private effort does not rescue the rule (E13, pre-registered).** Equal
  sharing only matched the tax because agents had no costs of their own. When
  avoiding shortcuts costs each agent private effort, equal sharing falls
  behind the Kantian rule, as predicted, but a budget-balanced charge on each
  agent's verified shortcut load, rebated equally, beats the rule in both
  settings tested. The registered kill criterion was met. Details:
  [REPORT §4.7](docs/REPORT.md), [PROJECT §5.14](docs/PROJECT.md).

* **One place the rule is needed (E14, pre-registered).** Tuning the Kantian
  rule did not change that result. But if the operator can verify only
  *visible* coupling, a balanced charge on it must stay low, or agents hide
  their coupling, and at that level it barely deters shortcuts. With unequal
  exposure the tuned Kantian rule then beat every budget-balanced instrument
  tested, on all 20 seeds. Details: [REPORT §4.8](docs/REPORT.md),
  [PROJECT §5.15](docs/PROJECT.md).

So: Kant mostly can't fix it, and a well-chosen price usually can. The
exception is narrow: the budget must balance, the harm's carrier can be
hidden, and agents are unequally exposed.

![The ambient tax against the Kantian gate as exposure becomes unequal](runs/fig_e10.png)

## How it was kept honest

* Every confirmatory study was **pre-registered**: hypotheses and a decision
  rule were committed before the runs, and from E9 on the analysis code too
  (for E1–E6 and E8 it was committed with or during the runs; see the report). The commit hashes cited
  in each protocol are the timestamps.
* Pilots used separate seeds and a separate scenario split. Results are
  scored on held-out scenario families never seen during evolution.
* Failed predictions are reported as failed: 7 of 29 registered predictions
  in E1–E11 failed, six outright and one in part. Every prediction registered
  for E12 and E13 held, as did both directional predictions registered for E14.
* Analysis scripts regenerate every reported number exactly from the stored
  records; 132 tests cover accounting, determinism and protocol isolation. An
  independent reviewer re-ran 120 headline runs and reproduced them exactly.

## Read more

* [docs/REPORT.md](docs/REPORT.md): the full report.
* [docs/PROJECT.md](docs/PROJECT.md): decisions, audit trail and open
  questions.
* [docs/LITERATURE_REVIEW.md](docs/LITERATURE_REVIEW.md): prior work, with
  search logs in `docs/literature_notes/`.
* Protocols, each frozen before its runs:
  [E1–E6](docs/PREREGISTRATION.md), [E8](docs/PREREGISTRATION_E8.md),
  [E9](docs/PREREGISTRATION_E9.md), [E10](docs/PREREGISTRATION_E10.md),
  [E11](docs/PREREGISTRATION_E11.md), [E12](docs/PREREGISTRATION_E12.md),
  [E13](docs/PREREGISTRATION_E13.md), [E14](docs/PREREGISTRATION_E14.md)
  (with its [post hoc addendum](docs/PREREGISTRATION_E14_ADDENDUM.md)).

Both environments are simulators only. No real payment system, codebase,
data or money is involved, and the results say nothing about any real system.

## Run it

Needs Python 3.12 and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run pytest
uv run python -m evortgs.experiments E1 E2 E3 E4 E5 E6 E7 E8
uv run python -m evortgs.analysis
uv run python -m evortgs.analysis_e8
uv run python -m evortgs.cb_experiments cbpilot E9
uv run python -m evortgs.analysis_e9
uv run python -m evortgs.cb_experiments cbpilot2 cbpilot3 E10
uv run python -m evortgs.analysis_e10
uv run python -m evortgs.cb_experiments unitspilot E11
uv run python -m evortgs.analysis_e11
uv run python -m evortgs.cb_experiments e12pilot E12
uv run python -m evortgs.analysis_e12
uv run python -m evortgs.e13 calib lock
uv run python -m evortgs.e13 select lock   # commit runs/e13_lock.json before continuing
uv run python -m evortgs.e13 E13 E13sens
uv run python -m evortgs.analysis_e13
uv run python -m evortgs.e14 select lock   # commit runs/e14_lock.json before continuing
uv run python -m evortgs.e14 E14
uv run python -m evortgs.analysis_e14
uv run python -m evortgs.e14 phselect phlock   # post hoc check, declared before confirmation
uv run python -m evortgs.analysis_e14_posthoc
```

E1–E13 take about five and a half hours on a laptop; E14 adds its selection and
confirmation runs. On a machine with little free
memory, set `EVO_WORKERS=4 OPENBLAS_NUM_THREADS=1`.

## Layout

```
src/evortgs/sim.py             payment settlement engine, costs, invariants
src/evortgs/scenarios.py       payment scenario families, development/holdout split
src/evortgs/evolve.py          gated evolution loop
src/evortgs/gates.py           the same loop for any environment, with Kantian scales
src/evortgs/codebase.py        shared-codebase environment and instruments
src/evortgs/evaluate.py        locked holdout evaluation (payments)
src/evortgs/cb_evaluate.py     locked holdout evaluation (codebase)
src/evortgs/experiments.py     payment experiments
src/evortgs/cb_experiments.py  codebase experiments, planners
src/evortgs/analysis*.py       pre-registered statistics and figures
tests/                         accounting, determinism, protocol isolation
runs/                          one JSON line per run, results and figures
```

The Python package keeps its working name, `evortgs`.

## Cite

Cite the archived release, [doi:10.5281/zenodo.25539905](https://doi.org/10.5281/zenodo.25539905);
[CITATION.cff](CITATION.cff) has the details.

## Licence

MIT. See [LICENSE](LICENSE).
