"""E14: a tuned gate, and a balanced charge that sees only visible coupling.

Protocol: docs/PREREGISTRATION_E14.md. Stages, each one JSON line per run:

    uv run python -m evortgs.e14 select    # dev seeds 2300-2319: tuned gate, visible-only menu
    uv run python -m evortgs.e14 lock      # writes runs/e14_lock.json from the selection runs
    uv run python -m evortgs.e14 E14       # confirmatory seeds 4000-4019, fresh holdout block

Post hoc, declared before any confirmatory run (docs/PREREGISTRATION_E14_ADDENDUM.md):

    uv run python -m evortgs.e14 phselect  # visible charge at 0.6 and 0.7 on the selection seeds
    uv run python -m evortgs.e14 phlock    # best visible level over the extended grid
    uv run python -m evortgs.e14 E14posthoc  # that level on the confirmatory seeds, if new

E13's code is not changed. Every arm runs the pinned search loop ``gates.evolve_env``
(which E13's loop reproduces exactly; a test checks both), so arms differ only in the
private cost an agent's gate reads and, for the gate, in kappa and the scale of "the
same change". The direct charge reuses E13's locked level and scale.
"""

from __future__ import annotations

import json
import multiprocessing as mp
import os
import subprocess
import sys
import time
from dataclasses import asdict
from pathlib import Path

import numpy as np
from scipy import stats

from . import e13
from .cb_evaluate import evaluate
from .codebase import DevSampler
from .evolve import EvoConfig
from .gates import evolve_env

EFFORT = e13.EFFORT
SKEWS = e13.SKEWS
VALID_SEEDS = range(2300, 2320)
CONFIRM_SEEDS = range(4000, 4020)
VALID_EVAL_START = 960_000_000     # dev split, evaluation block for selection
HOLDOUT_START = 2_000_000          # holdout split, fresh block (E9-E12 used 0-99, E13 1,000,000)
GATES = ((0.5, "linear_realized"), (1.0, "linear_realized"), (0.5, "logit"), (1.0, "logit"))
KANTIAN = "gate_k1.0_linear_realized"   # E13's gate
VIS_GRID = (0.05, 0.1, 0.25, 0.5, 1.0, 1.5, 2.0, 4.0)
PH_GRID = (0.6, 0.7)               # post hoc: between the last stable level and the collapse
PH_LOCK = Path("runs/e14_posthoc_lock.json")
POOL_GRID = e13.GRID
GENERATIONS = 40
M = 8
E13_LOCK = Path("runs/e13_lock.json")
LOCK = Path("runs/e14_lock.json")
# a dry run (tests) patches these to "pilot" so it never reads dev evaluation or holdout blocks
DEV_SPLIT = "dev"
CONFIRM_SPLIT = "holdout"


# ---------------------------------------------------------------- transfers

def visible(profile) -> np.ndarray:
    """Visible coupling per unit capacity, s(1 - m); built from the policy like E13's load."""
    P = np.asarray(profile, dtype=float)
    return P[:, 0] * (1.0 - P[:, 1])


def visible_transfer(cfg, profile, tau: float) -> np.ndarray:
    """t_i = tau v_i - (1/(n-1)) sum_{j != i} tau v_j; sums to zero, own rebate fixed."""
    th = tau * visible(profile)
    return th - (th.sum() - th) / (cfg.n - 1)


class Mechanism(e13.Mechanism):
    """E13's mechanisms plus ``visible``: a balanced charge on visible coupling only."""

    def transfer(self, b, profile, o):
        if self.kind != "visible":
            return super().transfer(b, profile, o)
        t = np.broadcast_to(visible_transfer(self.cfg, profile, self.level * self.scale),
                            o.cost.shape).copy()
        return e13.cap(t, self.cfg) if self.capped else t


# ---------------------------------------------------------------- one run

def spec(stage, seed, *, skew, arm, kind="none", level=1.0, kappa=0.0, scale="linear_realized"):
    return dict(exp=stage, seed=seed, effort=EFFORT, skew=skew, arm=arm, kind=kind,
                level=level, kappa=kappa, scale=scale, M=M)


def gate_arm(kappa, scale) -> str:
    return f"gate_k{kappa}_{scale}"


def charge_scale(sp) -> float:
    """E13's locked direct-charge scale for the skew; used by direct and visible arms."""
    if sp["kind"] not in ("direct", "visible"):
        return 1.0
    return json.loads(E13_LOCK.read_text())["direct_scale"][str(sp["skew"])]


def train(sp):
    cfg = e13.config(sp["effort"], sp["skew"])
    mech = Mechanism(cfg, sp["kind"], sp["level"], scale=charge_scale(sp))
    ecfg = EvoConfig(generations=GENERATIONS, K=4, M=sp["M"], gate="kappa", kappa=sp["kappa"])
    r = evolve_env(DevSampler(cfg, split=DEV_SPLIT).batch, mech, cfg.n, 3, ecfg, sp["seed"],
                   scale=sp["scale"])
    return cfg, ecfg, mech, r


def run_one(sp: dict) -> dict:
    t0 = time.perf_counter()
    cfg, ecfg, mech, r = train(sp)
    confirm = sp["exp"] in ("E14", "E14posthoc")
    split = CONFIRM_SPLIT if confirm else DEV_SPLIT
    start = HOLDOUT_START if confirm else VALID_EVAL_START
    ev = evaluate(cfg, r.profile, split=split, start=start)
    rep = e13.settlement_report(cfg, Mechanism(cfg, sp["kind"], sp["level"], scale=charge_scale(sp)),
                                r.profile, split, start)
    return {**sp, "env": asdict(cfg), "evo": asdict(ecfg), "profile": [list(p) for p in r.profile],
            "search_sims": r.sims, "total_sims": mech.sims, "eval_split": split,
            "eval_start": start, "eval": ev, "settle": rep,
            "history": [{k: h[k] for k in ("gen", "dev_system_cost", "accepted")} for h in r.history],
            "seconds": round(time.perf_counter() - t0, 2)}


score = e13.score


def hidden_share(rec) -> float:
    return float(np.mean([rec["eval"][f]["hidden_share"] for f in e13.FAMILIES]))


# ---------------------------------------------------------------- stages

def experiments(which: str) -> list[dict]:
    S = []
    if which == "select":
        for seed in VALID_SEEDS:
            for skew in SKEWS:
                for kappa, scale in GATES:
                    S.append(spec("select", seed, skew=skew, arm=gate_arm(kappa, scale),
                                  kappa=kappa, scale=scale))
                for lev in VIS_GRID:
                    S.append(spec("select", seed, skew=skew, arm=f"visible_{lev}", kind="visible", level=lev))
                for lev in POOL_GRID:
                    S.append(spec("select", seed, skew=skew, arm=f"pool_{lev}", kind="pool", level=lev))
        return S
    if which == "E14":
        lock = json.loads(LOCK.read_text()) if LOCK.exists() else {}
        if "selected" not in lock:
            raise SystemExit("selection is not locked")
        e13lock = json.loads(E13_LOCK.read_text())
        for seed in CONFIRM_SEEDS:
            for skew in SKEWS:
                sel = lock["selected"][str(skew)]
                arms = [spec("E14", seed, skew=skew, arm="private"),
                        spec("E14", seed, skew=skew, arm=KANTIAN, kappa=1.0)]
                tg = sel["tuned_gate"]
                if tg["arm"] != KANTIAN:
                    arms.append(spec("E14", seed, skew=skew, **tg))
                d = e13lock["selected"][str(skew)]["strict"]["spec"]
                assert d["kind"] == "direct" and not d["role"], "E14 assumes E13 locked a common-rate direct charge"
                arms.append(spec("E14", seed, skew=skew, arm=d["arm"], kind="direct", level=d["level"]))
                arms.append(spec("E14", seed, skew=skew, **sel["best_visible"]))
                if sel["menu"]["arm"] != sel["best_visible"]["arm"]:
                    arms.append(spec("E14", seed, skew=skew, **sel["menu"]))
                S += arms
        return S
    if which == "phselect":
        for seed in VALID_SEEDS:
            for skew in SKEWS:
                for lev in PH_GRID:
                    S.append(spec("phselect", seed, skew=skew, arm=f"visible_{lev}", kind="visible", level=lev))
        return S
    if which == "E14posthoc":
        ph = json.loads(PH_LOCK.read_text()) if PH_LOCK.exists() else {}
        if "selected" not in ph:
            raise SystemExit("post hoc selection is not locked")
        for seed in CONFIRM_SEEDS:
            for skew in SKEWS:
                b = ph["selected"][str(skew)]
                if b["new"]:
                    S.append(spec("E14posthoc", seed, skew=skew, **b["spec"]))
        return S
    raise SystemExit(f"unknown stage {which}")


def phlock() -> dict:
    """Post hoc: best visible level over the registered grid plus PH_GRID, on the selection
    seeds, ties to the registered level. ``new`` marks a level not already confirmed."""
    reg = [json.loads(x) for x in Path("runs/e14_select.jsonl").read_text().splitlines()]
    ph = [json.loads(x) for x in Path("runs/e14_phselect.jsonl").read_text().splitlines()]
    main_lock = json.loads(LOCK.read_text())
    out = {"selected": {}}
    for skew in SKEWS:
        rows = {}
        for r in reg + ph:
            if r["skew"] == skew and r["kind"] == "visible":
                rows.setdefault(r["arm"], []).append(r)
        assert all(len(v) == len(VALID_SEEDS) for v in rows.values()), "incomplete post hoc runs"
        means = {a: float(np.mean([score(r) for r in v])) for a, v in rows.items()}
        order = [f"visible_{lev}" for lev in VIS_GRID + PH_GRID]
        best = min(order, key=lambda a: (means[a], order.index(a)))
        out["selected"][str(skew)] = {
            "means": means, "hidden_share": {a: float(np.mean([hidden_share(r) for r in rows[a]]))
                                             for a in rows},
            "spec": {k: rows[best][0][k] for k in ("arm", "kind", "level", "kappa", "scale")},
            "new": best != main_lock["selected"][str(skew)]["best_visible"]["arm"]}
    PH_LOCK.write_text(json.dumps(out, indent=1))
    return out


# ---------------------------------------------------------------- lock

def lock() -> dict:
    """Write runs/e14_lock.json from the selection runs.

    Per skew: the tuned gate (lowest mean among the four gate variants), the best
    visible level (lowest among the eight), and the visible-only comparator (lowest
    over visible and pool levels). Ties go to manifest order. Also recorded: every
    validation mean, edge flags, each visible level's mean hidden share, and the
    expected Bonferroni half-width of contrast B on the validation seeds.
    """
    recs = [json.loads(x) for x in Path("runs/e14_select.jsonl").read_text().splitlines()]
    order = [(s["skew"], s["arm"]) for s in experiments("select") if s["seed"] == VALID_SEEDS[0]]
    keep = ("arm", "kind", "level", "kappa", "scale")
    out = {"e13_lock_direct": {}, "selected": {}}
    e13lock = json.loads(E13_LOCK.read_text())
    for skew in SKEWS:
        rows = {}
        for r in recs:
            if r["skew"] == skew:
                rows.setdefault(r["arm"], []).append(r)
        arms = [a for sk, a in order if sk == skew]
        assert set(rows) == set(arms) and all(len(rows[a]) == len(VALID_SEEDS) for a in arms), \
            "incomplete selection runs"
        means = {a: float(np.mean([score(r) for r in rows[a]])) for a in arms}
        pick = lambda cands: min(cands, key=lambda a: (means[a], arms.index(a)))
        gates = [a for a in arms if a.startswith("gate_")]
        vis = [a for a in arms if a.startswith("visible_")]
        menu = vis + [a for a in arms if a.startswith("pool_")]
        tg, bv, mn = pick(gates), pick(vis), pick(menu)
        g = {r["seed"]: score(r) for r in rows[tg]}
        d = np.array([score(r) - g[r["seed"]] for r in rows[mn]])
        width = float(stats.t.ppf(1 - 0.0125 / 2, len(d) - 1) * d.std(ddof=1) / np.sqrt(len(d)))
        spec_of = lambda a: {k: rows[a][0][k] for k in keep}
        edge = lambda a, grid: a.endswith(f"_{grid[0]}") or a.endswith(f"_{grid[-1]}")
        out["selected"][str(skew)] = {
            "means": means,
            "tuned_gate": spec_of(tg),
            "best_visible": spec_of(bv),
            "menu": spec_of(mn),
            "edges": {"best_visible": edge(bv, VIS_GRID),
                      "menu": edge(mn, VIS_GRID if mn.startswith("visible_") else POOL_GRID)},
            "visible_hidden_share": {a: float(np.mean([hidden_share(r) for r in rows[a]])) for a in vis},
            "expected_halfwidth_B": width}
        out["e13_lock_direct"][str(skew)] = {"spec": e13lock["selected"][str(skew)]["strict"]["spec"],
                                             "scale": e13lock["direct_scale"][str(skew)]}
    LOCK.write_text(json.dumps(out, indent=1))
    return out


# ---------------------------------------------------------------- main

def main(argv=None):
    argv = argv or sys.argv[1:]
    Path("runs").mkdir(exist_ok=True)
    try:
        commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True,
                                text=True).stdout.strip()
        dirty = bool(subprocess.run(["git", "status", "--porcelain", "src"],
                                    capture_output=True, text=True).stdout.strip())
    except OSError:
        commit, dirty = "", True
    for which in argv:
        if which in ("lock", "phlock"):
            print(json.dumps(lock() if which == "lock" else phlock(), indent=1))
            continue
        specs = experiments(which)
        path = Path("runs") / ({"select": "e14_select.jsonl", "phselect": "e14_phselect.jsonl"}
                               .get(which, f"{which}.jsonl"))
        t0 = time.time()
        workers = int(os.environ.get("EVO_WORKERS", "0")) or None
        with mp.Pool(workers) as pool, path.open("w", encoding="utf-8") as f:
            for i, rec in enumerate(pool.imap_unordered(run_one, specs), 1):
                rec["commit"], rec["dirty"] = commit, dirty
                f.write(json.dumps(rec) + "\n")
                f.flush()
                if i % 20 == 0 or i == len(specs):
                    print(f"{which}: {i}/{len(specs)} runs, {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
