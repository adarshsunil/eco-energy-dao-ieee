"""Synthetic evaluation for "Eco Energy Hub: Sybil-Resistant DAO Governance and
Quadratic Execution for Localized Energy Communities" (IEEE Blockchain 2026).

Re-implements the evaluation described in Sections IV-B, IV-C and V of the paper:

* Table I    - eight-member example (linear, integer QV, equal member, capped linear)
* Sec. V-A   - abstention, coalition and two-large-actor boundary cases
* Fig. 2(a)  - one large actor, N in {8, 32, 128}, total budget 100N
* Fig. 2(b)  - identity splitting of 5,000 credits across m identities
* Fig. 2(c)  - heterogeneous lognormal budgets, 1,000 communities per condition
* Fig. 2(d)  - turnout sensitivity, no quorum filter
* Table II   - three-proposal decision experiment, 36,000 instances per rule

Integer QV weight for a full-budget ballot is floor(sqrt(c)). All results are
attainable weights under full expenditure under the paper's assumptions, not
equilibrium ballots and not measurements from real energy communities.

Usage:  python eco_energy_evaluation.py [--out results]
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np

BASE_CREDITS = np.array([10, 20, 30, 50, 100, 500, 1000, 5000])
CAP = 100                      # capped-linear comparison cap (sensitivity choice)
SEED0 = 20261014               # first seed; each stochastic condition adds an offset
REPLICATES = 1000
SIZES = (8, 32, 128)
SIGMAS = (0.5, 1.0, 1.5, 2.0)
TURNOUT = (0.25, 0.5, 0.75, 1.0)
SPLITS = (1, 2, 4, 8, 16)
PREFS = np.array([-2, -1, 1, 2])


# ---------------------------------------------------------------- weights
def isqrt(c):
    return np.floor(np.sqrt(np.asarray(c, dtype=float)) + 1e-12).astype(np.int64)


def weights(c, rule):
    c = np.asarray(c, dtype=np.int64)
    if rule == "linear":
        return c.copy()
    if rule == "integer_qv":
        return isqrt(c)
    if rule == "equal_member":
        return np.ones_like(c)
    if rule == "capped_linear":
        return np.minimum(c, CAP)
    raise ValueError(rule)


RULES = ("linear", "integer_qv", "equal_member", "capped_linear")


def shares(c, rule):
    w = weights(c, rule)
    return 100.0 * w / w.sum()


def apportion(total, n):
    """Split an integer total across n members as evenly as possible."""
    q, r = divmod(int(total), n)
    return np.array([q + 1] * r + [q] * (n - r), dtype=np.int64)


# ---------------------------------------------------------------- deterministic results
def table_one():
    return {rule: [round(float(x), 2) for x in shares(BASE_CREDITS, rule)] for rule in RULES}


def boundary_cases():
    qv = weights(BASE_CREDITS, "integer_qv")
    abstain = np.delete(qv, 6)                       # 1,000-credit member abstains
    two_large = {}
    for n in SIZES:
        total = 100 * n
        big = int(0.3 * total)
        c = np.concatenate([[big, big], apportion(total - 2 * big, n - 2)])
        w = weights(c, "integer_qv")
        two_large[n] = round(float(100.0 * w[:2].sum() / w.sum()), 2)
    cont = np.sqrt(BASE_CREDITS)
    return {
        "largest_integer_qv": round(100.0 * qv[-1] / qv.sum(), 2),
        "largest_continuous_qv": round(100.0 * cont[-1] / cont.sum(), 2),
        "largest_after_1000_abstains": round(100.0 * abstain[-1] / abstain.sum(), 2),
        "two_largest_combined": round(100.0 * qv[-2:].sum() / qv.sum(), 2),
        "smallest_integer_qv": round(100.0 * qv[0] / qv.sum(), 2),
        "smallest_ratio_vs_linear": round((qv[0] / qv.sum()) / (BASE_CREDITS[0] / BASE_CREDITS.sum()), 2),
        "two_large_actor_combined_qv": two_large,
    }


def concentration():
    fractions = [p / 100 for p in range(10, 100, 10)]
    out = {"fraction": fractions, "linear": [round(100 * p, 2) for p in fractions]}
    for n in SIZES:
        row = []
        for p in fractions:
            total = 100 * n
            big = int(round(p * total))
            c = np.concatenate([[big], apportion(total - big, n - 1)])
            row.append(round(float(shares(c, "integer_qv")[0]), 2))
        out[f"integer_qv_N{n}"] = row
    return out


def identity_splitting():
    others = BASE_CREDITS[:-1]
    out = {"identities": list(SPLITS)}
    for rule in ("linear", "integer_qv", "equal_member"):
        row = []
        for m in SPLITS:
            c = np.concatenate([apportion(5000, m), others])
            w = weights(c, rule)
            row.append(round(float(100.0 * w[:m].sum() / w.sum()), 2))
        out[rule] = row
    return out


# ---------------------------------------------------------------- stochastic results
def lognormal_budgets(rng, n, sigma):
    x = rng.lognormal(mean=0.0, sigma=sigma, size=n)
    return 1 + np.floor(99 * n * x / x.sum()).astype(np.int64)


def heterogeneous_and_decisions():
    largest = {}
    agree = {rule: 0 for rule in RULES}
    counted = 0
    instances = 0
    ref_ties = 0
    offset = 0
    for n in SIZES:
        for sigma in SIGMAS:
            offset += 1
            rng = np.random.default_rng(SEED0 + offset)
            vals = []
            for _ in range(REPLICATES):
                c = lognormal_budgets(rng, n, sigma)
                vals.append(shares(c, "integer_qv").max())
                # three binary proposals, intensity-proportional budget allocation (Eq. 3)
                u = rng.choice(PREFS, size=(n, 3))
                a = np.abs(u) / np.abs(u).sum(axis=1, keepdims=True)
                sgn = np.sign(u)
                ballots = {
                    "linear": sgn * np.floor(c[:, None] * a + 1e-9),
                    "integer_qv": sgn * np.floor(np.sqrt(c[:, None] * a) + 1e-9),
                    "equal_member": sgn,
                    "capped_linear": sgn * np.floor(np.minimum(c, CAP)[:, None] * a + 1e-9),
                }
                ref = np.sign(sgn.sum(axis=0))       # unweighted member majority
                instances += 3
                keep = ref != 0
                ref_ties += int((~keep).sum())
                counted += int(keep.sum())
                for rule, v in ballots.items():
                    tally = np.sign(v.sum(axis=0))   # zero tally = non-passing tie
                    agree[rule] += int(((tally == ref) & keep).sum())
            largest[f"N{n}_sigma{sigma}"] = round(float(np.mean(vals)), 2)
    table_two = {rule: round(100.0 * agree[rule] / counted, 2) for rule in RULES}
    return largest, table_two, {"instances_per_rule": instances, "reference_ties_excluded": ref_ties}


def turnout():
    big = BASE_CREDITS[-1]
    others = BASE_CREDITS[:-1]
    out = {"probability": list(TURNOUT)}
    for k, rule in enumerate(("linear", "integer_qv", "equal_member")):
        row = []
        for j, p in enumerate(TURNOUT):
            rng = np.random.default_rng(SEED0 + 100 + 10 * k + j)
            wb = weights([big], rule)[0]
            wo = weights(others, rule)
            wins = 0
            for _ in range(REPLICATES):
                active = rng.random(len(others)) < p
                wins += wb > wo[active].sum()   # strict majority of active weight
            row.append(round(100.0 * wins / REPLICATES, 1))
        out[rule] = row
    return out


# ---------------------------------------------------------------- figure
def plot(conc, split, largest, turn, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(2, 2, figsize=(10, 6.5))
    x = [100 * p for p in conc["fraction"]]
    for n, ls in zip(SIZES, ("-", "--", ":")):
        ax[0, 0].plot(x, conc[f"integer_qv_N{n}"], ls, color="#1f77b4", label=f"QV, N={n}")
    ax[0, 0].plot(x, conc["linear"], color="gray", label="Linear")
    ax[0, 0].axhline(50, color="gray", lw=0.6)
    ax[0, 0].set(title="(a) Concentration and community size", xlabel="Large actor credit share (%)",
                 ylabel="Large actor vote share (%)")
    for rule, col in (("linear", "gray"), ("integer_qv", "#1f77b4"), ("equal_member", "#2ca02c")):
        ax[0, 1].plot(range(len(SPLITS)), split[rule], "o-", color=col, label=rule.replace("_", " "))
        ax[1, 1].plot([100 * p for p in TURNOUT], turn[rule], "o-", color=col, label=rule.replace("_", " "))
    ax[0, 1].set_xticks(range(len(SPLITS)), [str(m) for m in SPLITS])
    ax[0, 1].set(title="(b) Identity splitting if registration fails", xlabel="Identities sharing 5,000 credits",
                 ylabel="Attacker vote share (%)")
    for n, ls in zip(SIZES, ("-", "--", ":")):
        ax[1, 0].plot(SIGMAS, [largest[f"N{n}_sigma{s}"] for s in SIGMAS], "o" + ls, color="#1f77b4", label=f"N={n}")
    ax[1, 0].set(title="(c) Heterogeneous integer credit budgets", xlabel="Lognormal dispersion (sigma)",
                 ylabel="Mean largest QV share (%)")
    ax[1, 1].set(title="(d) Turnout sensitivity (no quorum filter)", xlabel="Other members turnout probability (%)",
                 ylabel="Large actor strict majority rate (%)")
    for a in ax.flat:
        a.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=200)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=str(Path(__file__).with_name("results")))
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    conc = concentration()
    split = identity_splitting()
    largest, table_two, decision_meta = heterogeneous_and_decisions()
    turn = turnout()
    results = {
        "table_I_shares_percent": table_one(),
        "boundary_cases_percent": boundary_cases(),
        "fig2a_concentration": conc,
        "fig2b_identity_splitting": split,
        "fig2c_mean_largest_qv_share": largest,
        "fig2d_turnout_strict_majority_rate": turn,
        "table_II_agreement_percent": table_two,
        "table_II_meta": decision_meta,
        "settings": {"seed0": SEED0, "replicates": REPLICATES, "cap": CAP},
    }
    (out / "results.json").write_text(json.dumps(results, indent=2))
    plot(conc, split, largest, turn, out / "fig2_sensitivity.png")

    b = results["boundary_cases_percent"]
    print(f"Table I largest member: linear {results['table_I_shares_percent']['linear'][-1]}%, "
          f"integer QV {b['largest_integer_qv']}% (continuous {b['largest_continuous_qv']}%)")
    print(f"Abstention {b['largest_after_1000_abstains']}%, coalition {b['two_largest_combined']}%, "
          f"two large actors {b['two_large_actor_combined_qv']}")
    print(f"Identity splitting (integer QV): {dict(zip(SPLITS, split['integer_qv']))}")
    print(f"Table II agreement: {table_two}  {decision_meta}")
    print(f"Wrote {out / 'results.json'} and {out / 'fig2_sensitivity.png'}")


if __name__ == "__main__":
    main()
