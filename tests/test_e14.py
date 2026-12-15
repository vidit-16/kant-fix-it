"""E14: tuned gate and a balanced charge on visible coupling only."""

import json
from pathlib import Path

import numpy as np
import pytest

from evortgs import e13, e14
from evortgs.cb_evaluate import evaluate
from evortgs.codebase import DevSampler, make_batch, simulate
from evortgs.evolve import EvoConfig
from evortgs.gates import evolve_env

ROOT = Path(__file__).resolve().parents[1]
RNG = np.random.default_rng(14)
P0 = RNG.random((6, 3))


def batch(cfg, n=8, start=7_000_000):
    return make_batch(cfg, "base", "pilot", start, n)


@pytest.mark.parametrize("skew", e14.SKEWS)
def test_visible_charge_balances_and_ignores_concealed_coupling(skew):
    cfg = e13.config(e14.EFFORT, skew)
    b = batch(cfg)
    c = e14.Mechanism(cfg, "visible", 1.0, scale=4.5)(b, P0)
    t = c[:, :, 1] - c[:, :, 0]
    assert np.abs(t.sum(axis=1)).max() < 1e-9
    # full concealment by agent 2 erases its own charge base
    P1 = P0.copy()
    P1[2, 1] = 1.0
    assert e14.visible(P1)[2] == 0.0
    # own slope in visible coupling, rebate fixed by the others
    P2 = P0.copy()
    P2[2, 0] = min(1.0, P0[2, 0] + 0.1)
    t0, t2 = (e14.visible_transfer(cfg, P, 3.0) for P in (P0, P2))
    assert np.isclose(t2[2] - t0[2], 3.0 * (e14.visible(P2)[2] - e14.visible(P0)[2]))


def test_visible_equals_direct_without_concealment():
    cfg = e13.config(e14.EFFORT, 1.5)
    P = P0.copy()
    P[:, 1] = 0.0
    assert np.allclose(e14.visible_transfer(cfg, P, 2.0), e13.direct_transfer(cfg, P, 2.0, False))
    b = batch(cfg)
    a = e14.Mechanism(cfg, "visible", 1.0, scale=2.0)(b, P)
    d = e13.Mechanism(cfg, "direct", 1.0, scale=2.0)(b, P)
    assert np.array_equal(a, d)


def test_inherited_mechanisms_unchanged():
    cfg = e13.config(e14.EFFORT, 1.5)
    b = batch(cfg)
    for kind, kw in (("pool", {"level": 2.0}), ("direct", {"level": 1.0, "scale": 4.0}), ("none", {})):
        assert np.array_equal(e14.Mechanism(cfg, kind, **kw)(b, P0), e13.Mechanism(cfg, kind, **kw)(b, P0))


def test_e13_loop_equals_pinned_loop_for_e14_arms():
    """E14 runs gates.evolve_env; for kappa in {0, 1} that is E13's loop exactly."""
    cfg = e13.config(e14.EFFORT, 1.5)
    s = DevSampler(cfg, split="pilot")
    for kappa in (0.0, 1.0):
        ec = EvoConfig(generations=3, K=2, M=2, gate="kappa", kappa=kappa)
        a = e13.evolve(s.batch, e13.Mechanism(cfg, "pool"), cfg.n, ec, 5, kappa)
        b = evolve_env(s.batch, e14.Mechanism(cfg, "pool"), cfg.n, 3, ec, 5, scale="linear_realized")
        assert a.profile == b.profile and a.history == b.history and a.sims == b.sims


def test_every_gate_variant_spends_the_same_budget():
    cfg = e13.config(e14.EFFORT, 0.0)
    s = DevSampler(cfg, split="pilot")
    sims = set()
    for kappa, scale in e14.GATES:
        ec = EvoConfig(generations=2, K=2, M=2, gate="kappa", kappa=kappa)
        sims.add(evolve_env(s.batch, e14.Mechanism(cfg), cfg.n, 3, ec, 1, scale=scale).sims)
    assert len(sims) == 1


def test_gate_variants_differ():
    cfg = e13.config(e14.EFFORT, 1.5)
    s = DevSampler(cfg, split="pilot")
    profs = []
    for kappa, scale in e14.GATES:
        ec = EvoConfig(generations=10, K=2, M=2, gate="kappa", kappa=kappa)  # 3 can tie by chance
        profs.append(evolve_env(s.batch, e14.Mechanism(cfg), cfg.n, 3, ec, 2, scale=scale).profile)
    assert len({tuple(p) for p in profs}) == len(profs)


@pytest.mark.parametrize("arm", ["kantian", "direct_1.0"])
def test_reproduces_e13_records_bit_for_bit(arm, monkeypatch):
    """E13's gate and direct charge, re-run by E14's code on an E13 seed and block."""
    monkeypatch.chdir(ROOT)
    rec = next(json.loads(x) for x in (ROOT / "runs/E13.jsonl").read_text().splitlines()
               if (lambda r: r["seed"] == 3000 and r["effort"] == e13.EFFORT and r["skew"] == 1.5
                   and r["arm"] == arm)(json.loads(x)))
    sp = e14.spec("check", 3000, skew=1.5, arm=arm, kind=rec["kind"], level=rec["level"],
                  kappa=rec["kappa"])
    cfg, _, _, r = e14.train(sp)
    assert [list(p) for p in r.profile] == rec["profile"]
    assert evaluate(cfg, r.profile, split="holdout", start=e13.HOLDOUT_START) == rec["eval"]


def test_seed_and_scenario_namespaces_are_disjoint():
    old = [set(e13.CALIB_SEEDS), set(e13.VALID_SEEDS), set(e13.ORACLE_SEEDS), set(e13.CONFIRM_SEEDS),
           set(range(0, 20)), set(range(1000, 1006))]
    new = [set(e14.VALID_SEEDS), set(e14.CONFIRM_SEEDS)]
    groups = old + new
    assert sum(len(g) for g in groups) == len(set().union(*groups))
    top = max(e14.CONFIRM_SEEDS) * 100_000 + e14.GENERATIONS * 2 * e14.M
    blocks = sorted([e13.CALIB_EVAL_START, e13.VALID_EVAL_START, e13.ORACLE_START, e13.SCALE_START,
                     e14.VALID_EVAL_START])
    assert top < blocks[0]
    assert all(b2 - b1 >= 5 * 100_000 for b1, b2 in zip(blocks, blocks[1:]))
    assert e14.HOLDOUT_START >= e13.HOLDOUT_START + 100 and e13.HOLDOUT_START >= 100


def test_selection_manifest():
    sel = e14.experiments("select")
    assert len(sel) == 20 * 2 * 18
    assert {s["seed"] for s in sel} == set(e14.VALID_SEEDS)
    assert all(s["effort"] == e14.EFFORT for s in sel)
    assert e14.KANTIAN in {s["arm"] for s in sel}


def test_whole_pipeline_dry_run(tmp_path, monkeypatch):
    """select -> lock -> E14 -> analysis, on pilot scenarios only."""
    from evortgs import analysis_e14
    monkeypatch.chdir(tmp_path)
    Path("runs").mkdir()
    Path("runs/e13_lock.json").write_text((ROOT / "runs/e13_lock.json").read_text())
    for k, v in dict(DEV_SPLIT="pilot", CONFIRM_SPLIT="pilot", GENERATIONS=2,
                     VALID_SEEDS=range(1000, 1003), CONFIRM_SEEDS=range(1003, 1006)).items():
        monkeypatch.setattr(e14, k, v)

    def stage(name, fn):
        Path(fn).write_text("\n".join(json.dumps(e14.run_one(sp)) for sp in e14.experiments(name)))

    stage("select", "runs/e14_select.jsonl")
    lk = e14.lock()
    assert set(lk["selected"]) == {"0.0", "1.5"}
    for s in lk["selected"].values():
        assert s["tuned_gate"]["arm"].startswith("gate_") and s["best_visible"]["kind"] == "visible"
        assert s["menu"]["kind"] in ("visible", "pool")
    stage("E14", "runs/E14.jsonl")
    analysis_e14.main()
    r = json.loads(Path("runs/results_e14.json").read_text())
    assert set(r["primary"]) == {"A_direct_minus_tuned_gate", "B_visible_only_minus_tuned_gate"}
    assert r["invariants"]["max_abs_strict_balance_residual"] < 1e-9
    assert set(r["decision"]) == {"Q1", "Q2"}


def test_posthoc_stages_leave_registered_manifests_alone(tmp_path, monkeypatch):
    """Declared post hoc check (docs/PREREGISTRATION_E14_ADDENDUM.md), dry run on pilot data."""
    from evortgs import analysis_e14, analysis_e14_posthoc
    monkeypatch.chdir(tmp_path)
    Path("runs").mkdir()
    Path("runs/e13_lock.json").write_text((ROOT / "runs/e13_lock.json").read_text())
    for k, v in dict(DEV_SPLIT="pilot", CONFIRM_SPLIT="pilot", GENERATIONS=2,
                     VALID_SEEDS=range(1000, 1003), CONFIRM_SEEDS=range(1003, 1006)).items():
        monkeypatch.setattr(e14, k, v)

    def stage(name, fn):
        Path(fn).write_text("\n".join(json.dumps(e14.run_one(sp)) for sp in e14.experiments(name)))

    stage("select", "runs/e14_select.jsonl")
    e14.lock()
    registered = e14.experiments("E14")
    stage("phselect", "runs/e14_phselect.jsonl")
    ph = e14.phlock()
    assert e14.experiments("E14") == registered
    assert len(e14.experiments("phselect")) == 3 * 2 * len(e14.PH_GRID)
    stage("E14", "runs/E14.jsonl")
    stage("E14posthoc", "runs/E14posthoc.jsonl")
    for sp in e14.experiments("E14posthoc"):
        assert ph["selected"][str(sp["skew"])]["new"] and sp["exp"] == "E14posthoc"
    analysis_e14.main()
    analysis_e14_posthoc.main()
    r = json.loads(Path("runs/results_e14_posthoc.json").read_text())
    assert set(r["contrasts"]) == {"0.0", "1.5"}
    rec = json.loads(Path("runs/E14posthoc.jsonl").read_text().splitlines()[0]) \
        if Path("runs/E14posthoc.jsonl").read_text().strip() else None
    if rec:
        assert rec["eval_split"] == e14.CONFIRM_SPLIT and rec["eval_start"] == e14.HOLDOUT_START
