"""Post hoc check of E14, declared before any confirmatory run
(docs/PREREGISTRATION_E14_ADDENDUM.md). Outside the registered inference.

    uv run python -m evortgs.analysis_e14_posthoc   # writes runs/results_e14_posthoc.json

The registered visible-charge grid jumps from 0.5 to 1, and concealment becomes
privately profitable between 0.5 and 0.75. This re-selects the visible level over the
registered grid plus 0.6 and 0.7 on the selection seeds, and compares it with the tuned
gate on the confirmatory seeds with the same intervals and margin as primary contrast B.
"""

from __future__ import annotations

import json
from pathlib import Path

from . import e14
from .analysis_e13 import interval
from .analysis_e14 import _index, _paired


def main():
    lock = json.loads(e14.LOCK.read_text())
    ph = json.loads(e14.PH_LOCK.read_text())
    recs = [json.loads(x) for x in Path("runs/E14.jsonl").read_text().splitlines()]
    p = Path("runs/E14posthoc.jsonl")
    if p.exists() and p.read_text().strip():
        recs += [json.loads(x) for x in p.read_text().splitlines()]
    idx = _index(recs)
    seeds = list(e14.CONFIRM_SEEDS)
    out = {"label": "post hoc, declared before any confirmatory run; outside registered inference",
           "contrasts": {}}
    for skew in e14.SKEWS:
        s = str(skew)
        arm = ph["selected"][s]["spec"]["arm"]
        tg = lock["selected"][s]["tuned_gate"]["arm"]
        direct = lock["e13_lock_direct"][s]["spec"]["arm"]
        d = _paired(idx, seeds, skew, arm, tg)
        h = _paired(idx, seeds, skew, arm, direct, e14.hidden_share)
        out["contrasts"][s] = {
            "visible_arm": arm, "new_level": ph["selected"][s]["new"], "gate": tg,
            "visible_minus_tuned_gate": interval(d) if d is not None else "incomplete pairs",
            "hidden_share_minus_direct": float(h.mean()) if h is not None else None}
    Path("runs/results_e14_posthoc.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
