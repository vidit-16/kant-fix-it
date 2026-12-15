"""Pre-registered analysis of E14 (docs/PREREGISTRATION_E14.md). Frozen with the protocol.

    uv run python -m evortgs.analysis_e14          # writes runs/results_e14.json

Reads runs/E14.jsonl and runs/e14_lock.json. Halts before any interpretation if a
structural invariant fails.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from . import e14
from .analysis_e13 import MARGIN, holm, interval, one_sided


def _index(recs):
    out = {}
    for r in recs:
        key = (r["seed"], r["skew"], r["arm"])
        if key in out:
            raise SystemExit(f"duplicate run {key}")
        out[key] = r
    return out


def _paired(idx, seeds, skew, a, b, f=e14.score):
    d = []
    for s in seeds:
        ra, rb = idx.get((s, skew, a)), idx.get((s, skew, b))
        if ra is None or rb is None:
            return None
        d.append(f(ra) - f(rb))
    return np.array(d)


def decide(A: dict, B: dict) -> dict:
    """The registered decision rules, per question."""
    sk = [str(s) for s in e14.SKEWS]
    hiA = [A[s].get("hi") for s in sk]
    loA = [A[s].get("lo") for s in sk]
    hiB = [B[s].get("hi") for s in sk]
    loB = [B[s].get("lo") for s in sk]
    q1 = []
    if all(h is not None and h <= MARGIN for h in hiA):
        full = all(A[s]["verdict"] == "comparator advantage" for s in sk)
        q1.append("E13 kill criterion holds for the tuned gate: the line stays closed where load is verified; "
                  + ("E13's ranking survives tuning in full" if full
                     else "the gap was not robust to tuning in every cell"))
    for s, lo in zip(sk, loA):
        if lo is not None and lo > MARGIN:
            q1.append(f"a tuned gate beats the verified-load charge at skew {s}; E13 is revised for that cell")
    q2 = []
    for s, lo in zip(sk, loB):
        if lo is not None and lo > MARGIN:
            q2.append(f"the gate has a role where only visible coupling is verified, at skew {s}")
    if all(h is not None and h <= MARGIN for h in hiB):
        q2.append("no role for the gate even then; the line closes for this model")
    return {"Q1": q1 or ["inconclusive"], "Q2": q2 or ["inconclusive"]}


def main():
    lock = json.loads(e14.LOCK.read_text())
    recs = [json.loads(x) for x in Path("runs/E14.jsonl").read_text().splitlines()]
    idx = _index(recs)
    seeds = list(e14.CONFIRM_SEEDS)
    sel = lock["selected"]
    out = {"selected": {sk: {k: sel[sk][k]["arm"] for k in ("tuned_gate", "best_visible", "menu")}
                        for sk in sel}}

    # structural invariants
    inv = {}
    worst = max((r["settle"]["balance_max_abs"] for r in recs
                 if r["kind"] in ("pool", "direct", "visible")), default=0.0)
    inv["max_abs_strict_balance_residual"] = worst
    if worst > 1e-6:
        raise SystemExit(f"invariant failed: strict transfers do not balance ({worst})")
    sims = {r["search_sims"] for r in recs}
    inv["search_sims"] = sorted(sims)
    if sims != {e14.GENERATIONS * 2 * e14.M * 25}:
        raise SystemExit("invariant failed: agent search budgets differ")
    out["invariants"] = inv

    # primary: A = direct - tuned gate, B = visible-only comparator - tuned gate
    direct = {str(sk): lock["e13_lock_direct"][str(sk)]["spec"]["arm"] for sk in e14.SKEWS}
    A, B = {}, {}
    for skew in e14.SKEWS:
        s = str(skew)
        tg = sel[s]["tuned_gate"]["arm"]
        for name, store, arm in (("A", A, direct[s]), ("B", B, sel[s]["menu"]["arm"])):
            d = _paired(idx, seeds, skew, arm, tg)
            store[s] = ({"arm": arm, "gate": tg, "verdict": "inconclusive (incomplete pairs)"} if d is None
                        else {"arm": arm, "gate": tg, **interval(d)})
    out["primary"] = {"A_direct_minus_tuned_gate": A, "B_visible_only_minus_tuned_gate": B}
    out["decision"] = decide(A, B)

    # secondary: Holm over the tests that run, one-sided
    ps, est = {}, {}
    t1 = [_paired(idx, seeds, sk, sel[str(sk)]["best_visible"]["arm"], direct[str(sk)], e14.hidden_share)
          for sk in e14.SKEWS]
    if all(x is not None for x in t1):
        d1 = np.mean(t1, axis=0)
        ps["T1_visible_charge_induces_concealment"] = one_sided(d1)
        est["T1"] = float(d1.mean())
    tuned_differs = any(sel[str(sk)]["tuned_gate"]["arm"] != e14.KANTIAN for sk in e14.SKEWS)
    if tuned_differs:
        t2 = [_paired(idx, seeds, sk, e14.KANTIAN, sel[str(sk)]["tuned_gate"]["arm"]) for sk in e14.SKEWS]
        if all(x is not None for x in t2):
            d2 = np.mean(t2, axis=0)
            ps["T2_tuning_helps_the_gate"] = one_sided(d2)
            est["T2"] = float(d2.mean())
    else:
        est["T2"] = "not run: the tuned gate is E13's gate in both cells"
    out["secondary"] = {"tests": holm(ps) if ps else {}, "estimates": est}

    # predictions
    out["predictions"] = {
        "P1_tuned_gate_at_skew1.5_is_not_kantian": sel["1.5"]["tuned_gate"]["arm"] != e14.KANTIAN,
        "P2_T1_supported": out["secondary"]["tests"].get("T1_visible_charge_induces_concealment", {})
                           .get("supported")}

    # descriptive
    table = {}
    for r in recs:
        table.setdefault(f"skew{r['skew']}", {}).setdefault(r["arm"], []).append(r)
    desc = {}
    for cell, arms in table.items():
        desc[cell] = {}
        for arm, rs in arms.items():
            P = np.array([r["profile"] for r in rs])
            worse, tot = 0, 0
            for r in rs:
                pr = idx.get((r["seed"], r["skew"], "private"))
                if pr is None:
                    continue
                mine = np.array(r["settle"]["agent_real"]) + np.array(r["settle"]["agent_transfer"])
                worse += int((mine > np.array(pr["settle"]["agent_real"]) + 1e-12).sum())
                tot += len(mine)
            desc[cell][arm] = {
                "n": len(rs), "cost": float(np.mean([e14.score(r) for r in rs])),
                "effort_cost": float(np.mean([np.mean([r["eval"][f].get("effort_cost", 0.0)
                                                       for f in e14.e13.FAMILIES]) for r in rs])),
                "hidden_share": float(np.mean([e14.hidden_share(r) for r in rs])),
                "policy_by_agent": P.mean(axis=0).round(4).tolist(),
                "worse_than_private_share": worse / tot if tot else None,
                "abs_transfer_max": float(np.max([r["settle"]["abs_transfer_max"] for r in rs])),
                "seconds": float(np.median([r["seconds"] for r in rs]))}
    out["descriptive"] = desc

    Path("runs/results_e14.json").write_text(json.dumps(out, indent=1))
    print(json.dumps({"primary": out["primary"], "decision": out["decision"],
                      "secondary": out["secondary"]}, indent=1))


if __name__ == "__main__":
    main()
