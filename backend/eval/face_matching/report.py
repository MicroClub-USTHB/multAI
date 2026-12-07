"""Turn SplitEvals into numbers, CSVs, plots and a Markdown report."""

from __future__ import annotations

import csv
import json
import math
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np

from . import metrics as M
from .protocol import SplitEval
from .strategies import describe

GLOSSARY = """\
| Metric | Meaning | Good is |
|---|---|---|
| **FPIR** (false positive identification rate) | Share of faces of people who are *not enrolled* that get matched to a member. Each one is a stranger's photo sent to a member. **Main privacy metric.** | low |
| **misID rate** | Share of faces of enrolled members matched to the *wrong* member. Also a privacy leak; FPIR does not count it. | low |
| **FNIR** (false negative identification rate) | Share of faces of enrolled members not matched to their owner (no match or wrong member). The member misses their photo. | low |
| **TPIR** | 1 − FNIR: share of members' faces matched to the right member. | high |
| **no-match rate** | Share of members' faces whose closest member is farther than the threshold. | low |
| **FNIR end-to-end** | FNIR also counting members' photos where the detector found no (labelled) face. | low |
| **FDR** (false discovery rate) | Share of all matches that go to the wrong person. *dataset mix*: on this dataset's probe mix. *at mated share p*: if a share p of the faces in real photos belong to enrolled members (event photos are mostly strangers, so p is small). | low |
| **threshold @ FPIR x** | Largest cosine-distance threshold whose FPIR ≤ x on this data. *resolution-limited* = fewer than 1/x stranger faces, so the target can't be measured. | — |
| **EER** | Threshold where FPIR = FNIR, and that rate. A single-number summary, not an operating point. | low |
| **rank-k** (CMC) | Closed-set: share of members' faces whose owner is among the k closest members, ignoring the threshold. Ceiling for TPIR. | high |
| **genuine distance** | Cosine distance from a member's face to their own template. | low |
| **non-mated closest distance** | Cosine distance from a stranger's face to the closest member: the number the threshold is compared against. | high |
| **margin** | Distance to 2nd-closest member minus distance to the closest. Small margins = ambiguous matches. | high for correct matches |
| **d′** (d-prime) | Separation of genuine vs impostor distance distributions in pooled standard deviations. | high |
| **FTE** (failure to enroll) | Share of identities whose enrollment production would refuse (an enrollment image with no face). | low |
| **detection miss rate** | Share of probe photos where the labelled face wasn't detected. | low |
| **single-face / multi-face** | Probe photos with exactly 1 detected face (production auto-approves and notifies) vs ≥2 (pending approval). | — |
| **1:1 TAR @ FAR** | Verification view (LFW-style), for comparison with published numbers only; it does not answer the 1:N question. | high |

Distance is cosine distance (pgvector `<=>`), match when distance ≤ threshold.
Numbers are mean ± std over seeds (spread from re-sampling who is enrolled). [a, b] is a 95% Wilson interval on the error counts pooled over all seeds (seeds share images, so treat it as a rough lower bound on uncertainty). Lists of "worst identities" are from seed 0.
"""


def _gal_label(g: int | None) -> str:
    return "all" if g is None else str(g)


def _scalar(x: Any) -> Any:
    if isinstance(x, np.generic):
        return x.item()
    return x


def _op_point(
    res: M.SearchResult,
    se: SplitEval,
    threshold: float,
    mated_shares: tuple[float, ...],
) -> dict[str, Any]:
    r = M.rates(
        res,
        np.array([threshold]),
        mated_detection_misses=se.mated_detection_misses,
        mated_shares=mated_shares,
    )
    out: dict[str, Any] = {"threshold": float(threshold)}
    for k, v in r.items():
        out[k] = _scalar(v[0] if isinstance(v, np.ndarray) else v)
    n_m, n_nm = int(r["n_mated"]), int(r["n_non_mated"])
    out["fpir_ci95"] = M.wilson(int(out["false_positives"]), n_nm)
    out["fnir_ci95"] = M.wilson(n_m - int(out["true_positives"]), n_m)
    out["misid_ci95"] = M.wilson(int(out["misidentifications"]), n_m)
    by_faces: dict[str, Any] = {}
    if res.n_faces.size:
        for name, mask in (
            ("single_face", res.n_faces == 1),
            ("multi_face", res.n_faces > 1),
        ):
            sub = res.subset(mask)
            sr = M.rates(sub, np.array([threshold]))
            by_faces[name] = {
                k: _scalar(v[0] if isinstance(v, np.ndarray) else v)
                for k, v in sr.items()
                if k
                in {
                    "n_mated",
                    "n_non_mated",
                    "fpir",
                    "fnir",
                    "misid_rate",
                    "fdr_dataset_mix",
                    "false_positives",
                    "misidentifications",
                }
            }
    out["by_face_count"] = by_faces
    return out


def split_metrics(
    se: SplitEval,
    *,
    prod_threshold: float,
    target_fpirs: tuple[float, ...],
    extra_thresholds: tuple[float, ...],
    mated_shares: tuple[float, ...],
) -> dict[str, Any]:
    res = se.result
    mated = res.mated
    n_probe_photos = (
        len(res.true_idx) + se.mated_detection_misses + se.non_mated_detection_misses
    )
    out: dict[str, Any] = {
        "strategy": se.strategy,
        "seed": se.seed,
        "gallery_size_requested": _gal_label(se.gallery_size_requested),
        "data": {
            "gallery_size_enrolled": len(se.gallery_ids),
            "enrollment_attempts": se.enrollment_attempts,
            "enrollment_failures": se.enrollment_failures,
            "fte_rate": se.enrollment_failures / se.enrollment_attempts
            if se.enrollment_attempts
            else float("nan"),
            "mated_probes": int(mated.sum()),
            "non_mated_probes": int((~mated).sum()),
            "probe_photos": n_probe_photos,
            "mated_detection_misses": se.mated_detection_misses,
            "non_mated_detection_misses": se.non_mated_detection_misses,
            "detection_miss_rate": (
                se.mated_detection_misses + se.non_mated_detection_misses
            )
            / n_probe_photos
            if n_probe_photos
            else float("nan"),
            "probe_decode_errors": se.probe_decode_errors,
            "failed_enrollees_reclassified_as_strangers": se.failed_enrollees_as_strangers,
            "single_face_probe_share": float((res.n_faces == 1).mean())
            if res.n_faces.size
            else float("nan"),
        },
    }

    ops: dict[str, Any] = {
        f"production_{prod_threshold:g}": _op_point(
            res, se, prod_threshold, mated_shares
        )
    }
    for t in extra_thresholds:
        ops[f"threshold_{t:g}"] = _op_point(res, se, t, mated_shares)
    nm_top1 = res.top1_dist[~mated]
    for target in target_fpirs:
        thr = M.threshold_for_fpir(nm_top1, target)
        op = (
            _op_point(res, se, float(thr["threshold"]), mated_shares)
            if math.isfinite(float(thr["threshold"]))
            else {"threshold": float("nan")}
        )
        op["target_fpir"] = target
        op["resolution_limited"] = bool(thr["resolution_limited"])
        ops[f"fpir_target_{target:g}"] = op
    out["operating_points"] = ops

    out["eer"] = M.eer(res)
    out["cmc"] = M.cmc(res)
    out["distances"] = M.distance_distributions(res)
    out["d_prime"] = {
        "genuine_vs_non_mated_closest": M.d_prime(res.true_dist[mated], nm_top1),
        "genuine_vs_impostor_sample": M.d_prime(
            res.true_dist[mated], res.impostor_dists
        ),
    }
    out["verification_1to1"] = M.verification(res)

    per = M.per_identity(res, prod_threshold, len(se.gallery_ids))
    order = np.argsort(-per["false_matches_attracted"])[:10]
    out["worst_identities_at_production_threshold"] = {
        "most_false_matches_attracted": [
            {
                "identity": se.gallery_ids[i],
                "false_matches": int(per["false_matches_attracted"][i]),
            }
            for i in order
            if per["false_matches_attracted"][i] > 0
        ],
        "highest_fnir": [
            {
                "identity": se.gallery_ids[i],
                "fnir": float(per["fnir"][i]),
                "mated_probes": int(per["mated_probes"][i]),
            }
            for i in np.argsort(-np.nan_to_num(per["fnir"], nan=-1))[:10]
            if per["mated_probes"][i] > 0 and per["fnir"][i] > 0
        ],
    }
    return out


def curve_rows(
    se: SplitEval, grid: np.ndarray, mated_shares: tuple[float, ...]
) -> list[dict[str, Any]]:
    r = M.rates(
        se.result,
        grid,
        mated_detection_misses=se.mated_detection_misses,
        mated_shares=mated_shares,
    )
    keys = [
        k
        for k, v in r.items()
        if isinstance(v, np.ndarray)
        and k not in {"false_positives", "true_positives", "misidentifications"}
    ]
    rows = []
    for j, t in enumerate(grid):
        row: dict[str, Any] = {
            "strategy": se.strategy,
            "gallery_size_requested": _gal_label(se.gallery_size_requested),
            "gallery_size_enrolled": len(se.gallery_ids),
            "seed": se.seed,
            "threshold": round(float(t), 6),
        }
        for k in keys:
            row[k] = float(np.asarray(r[k])[j])
        rows.append(row)
    return rows


# -- aggregation ------------------------------------------------------------


def _flatten(d: Any, prefix: str = "") -> dict[str, float]:
    flat: dict[str, float] = {}
    if isinstance(d, dict):
        for k, v in d.items():
            flat.update(_flatten(v, f"{prefix}{k}."))
    elif isinstance(d, (int, float, np.number)) and not isinstance(d, bool):
        flat[prefix[:-1]] = float(d)
    return flat


def aggregate(per_seed: list[dict[str, Any]]) -> list[dict[str, Any]]:
    groups: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for m in per_seed:
        groups[(m["strategy"], m["gallery_size_requested"])].append(m)
    out = []
    for (strategy, gal), ms in groups.items():
        flats = [
            _flatten({k: v for k, v in m.items() if k not in {"seed"}}) for m in ms
        ]
        keys = sorted(set().union(*flats))
        stats: dict[str, dict[str, float]] = {}
        for k in keys:
            vals = np.array([f.get(k, np.nan) for f in flats], float)
            vals = vals[np.isfinite(vals)]
            if vals.size == 0:
                continue
            stats[k] = {
                "mean": float(vals.mean()),
                "std": float(vals.std(ddof=1)) if vals.size > 1 else 0.0,
                "min": float(vals.min()),
                "max": float(vals.max()),
            }
        pooled: dict[str, dict[str, Any]] = {}
        for name in ms[0]["operating_points"]:
            ops = [m["operating_points"][name] for m in ms]
            if "false_positives" not in ops[0]:
                continue
            fp = sum(int(o["false_positives"]) for o in ops)
            tp = sum(int(o["true_positives"]) for o in ops)
            mis = sum(int(o["misidentifications"]) for o in ops)
            n_nm = sum(int(o["n_non_mated"]) for o in ops)
            n_m = sum(int(o["n_mated"]) for o in ops)
            pooled[name] = {
                "false_positives": fp,
                "non_mated": n_nm,
                "true_positives": tp,
                "misidentifications": mis,
                "mated": n_m,
                "fpir_ci95": M.wilson(fp, n_nm),
                "misid_ci95": M.wilson(mis, n_m),
                "fnir_ci95": M.wilson(n_m - tp, n_m),
            }
        out.append(
            {
                "strategy": strategy,
                "pooled_over_seeds": pooled,
                "strategy_description": describe(strategy),
                "gallery_size_requested": gal,
                "seeds": [m["seed"] for m in ms],
                "metrics": stats,
                "seed0": ms[0],
            }
        )
    return out


# -- writing ------------------------------------------------------------------


def _json_default(o: Any) -> Any:
    if isinstance(o, np.generic):
        return o.item()
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, tuple):
        return list(o)
    raise TypeError(type(o))


def write_json(path: Path, data: Any) -> None:
    path.write_text(json.dumps(data, indent=2, default=_json_default, allow_nan=True))


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    with path.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def _ms(
    stats: dict[str, dict[str, float]], key: str, pct: bool = True, digits: int = 3
) -> str:
    s = stats.get(key)
    if s is None:
        return "–"
    f = 100.0 if pct else 1.0
    unit = "%" if pct else ""
    if s["std"] < 1e-9:
        return f"{s['mean'] * f:.{digits}f}{unit}"
    return f"{s['mean'] * f:.{digits}f} ± {s['std'] * f:.{digits}f}{unit}"


def _ci(ci: Any) -> str:
    if not ci or any(not math.isfinite(x) for x in ci):
        return ""
    return f" [{ci[0] * 100:.3f}, {ci[1] * 100:.3f}]"


def operating_rows(
    agg: list[dict[str, Any]], mated_shares: tuple[float, ...]
) -> list[dict[str, Any]]:
    rows = []
    for a in agg:
        st = a["metrics"]
        ops = a["seed0"]["operating_points"]
        for name in ops:
            p = f"operating_points.{name}."
            row: dict[str, Any] = {
                "strategy": a["strategy"],
                "gallery_size_requested": a["gallery_size_requested"],
                "operating_point": name,
            }
            for key in [
                "threshold",
                "fpir",
                "misid_rate",
                "fnir",
                "tpir",
                "no_match_rate",
                "fnir_end_to_end",
                "fdr_dataset_mix",
            ] + [f"fdr_at_mated_share_{s:g}" for s in mated_shares]:
                s = st.get(p + key)
                row[f"{key}_mean"] = s["mean"] if s else ""
                row[f"{key}_std"] = s["std"] if s else ""
            for sub in ("single_face", "multi_face"):
                for key in ("fpir", "misid_rate", "fnir"):
                    s = st.get(f"{p}by_face_count.{sub}.{key}")
                    row[f"{sub}_{key}_mean"] = s["mean"] if s else ""
            row["resolution_limited"] = ops[name].get("resolution_limited", "")
            rows.append(row)
    return rows


def markdown(  # noqa: C901
    config: dict[str, Any],
    agg: list[dict[str, Any]],
    plots: list[str],
    mated_shares: tuple[float, ...],
) -> str:
    L: list[str] = []
    L.append("# Face-matching evaluation report\n")
    L.append(
        "Open-set 1:N search, production detection/embedding/enrollment code. Issue MicroClub-USTHB/multAI#111.\n"
    )
    L.append("## Run\n")
    for k in [
        "created_at",
        "git_sha",
        "git_dirty",
        "dataset_root",
        "labels_csv",
        "model_name",
        "det_size",
        "providers",
        "k_enroll",
        "seeds",
        "gallery_sizes",
        "strategies",
        "production_threshold",
        "target_fpirs",
        "mated_shares",
        "elapsed_seconds",
    ]:
        L.append(f"- **{k}**: `{config.get(k)}`")
    ds = config.get("dataset_stats", {})
    L.append(
        f"- **dataset**: {ds.get('images')} images, {ds.get('identities')} identities, "
        f"{ds.get('enrollable_identities')} with ≥ K+1 images (enrollable)"
    )
    par = config.get("parity", {})
    L.append(
        f"- **parity with production `compute_average_embedding`**: "
        f"{par.get('identities_checked')} identities checked, max |diff| "
        f"{par.get('max_abs_diff')}, failures {len(par.get('failures', []))}"
    )
    L.append("\n## Metrics used\n")
    L.append(GLOSSARY)

    prod_key = next(iter(agg[0]["seed0"]["operating_points"])) if agg else ""
    L.append("\n## Data quality\n")
    L.append(
        "| strategy | gallery | enrolled | FTE | mated probes | non-mated probes | detection miss | single-face share |"
    )
    L.append("|---|---|---|---|---|---|---|---|")
    for a in agg:
        st = a["metrics"]
        L.append(
            f"| {a['strategy']} | {a['gallery_size_requested']} | "
            f"{_ms(st, 'data.gallery_size_enrolled', pct=False, digits=0)} | {_ms(st, 'data.fte_rate')} | "
            f"{_ms(st, 'data.mated_probes', pct=False, digits=0)} | {_ms(st, 'data.non_mated_probes', pct=False, digits=0)} | "
            f"{_ms(st, 'data.detection_miss_rate')} | {_ms(st, 'data.single_face_probe_share')} |"
        )

    for a in agg:
        st = a["metrics"]
        s0 = a["seed0"]
        pooled = a["pooled_over_seeds"]
        L.append(f"\n## `{a['strategy']}` — gallery {a['gallery_size_requested']}\n")
        L.append(f"_{a['strategy_description']}_\n")
        share_cols = " | ".join(f"FDR @ p={s:g}" for s in mated_shares)
        L.append(
            f"| operating point | threshold | FPIR | misID | FNIR | FNIR e2e | FDR (mix) | {share_cols} | single-face FPIR | single-face misID |"
        )
        L.append(
            "|---|---|---|---|---|---|---|" + "---|" * len(mated_shares) + "---|---|"
        )
        for name, op0 in s0["operating_points"].items():
            p = f"operating_points.{name}."
            lim = " ⚠ resolution-limited" if op0.get("resolution_limited") else ""
            pc = pooled.get(name, {})
            shares = " | ".join(
                _ms(st, p + f"fdr_at_mated_share_{s:g}") for s in mated_shares
            )
            L.append(
                f"| {name}{lim} | {_ms(st, p + 'threshold', pct=False, digits=4)} | "
                f"{_ms(st, p + 'fpir')}{_ci(pc.get('fpir_ci95'))} | "
                f"{_ms(st, p + 'misid_rate')}{_ci(pc.get('misid_ci95'))} | "
                f"{_ms(st, p + 'fnir')}{_ci(pc.get('fnir_ci95'))} | "
                f"{_ms(st, p + 'fnir_end_to_end')} | {_ms(st, p + 'fdr_dataset_mix')} | {shares} | "
                f"{_ms(st, p + 'by_face_count.single_face.fpir')} | {_ms(st, p + 'by_face_count.single_face.misid_rate')} |"
            )
        L.append("")
        L.append(
            f"- EER: {_ms(st, 'eer.rate')} at threshold {_ms(st, 'eer.threshold', pct=False, digits=4)}"
        )
        L.append(
            "- CMC: "
            + ", ".join(f"rank-{k} {_ms(st, f'cmc.rank_{k}')}" for k in (1, 5, 10, 20))
        )
        L.append(
            f"- d′ genuine vs non-mated closest: {_ms(st, 'd_prime.genuine_vs_non_mated_closest', pct=False)}; "
            f"vs impostor sample: {_ms(st, 'd_prime.genuine_vs_impostor_sample', pct=False)}"
        )
        L.append(
            "- distances (median / p1 / p99): genuine "
            f"{_ms(st, 'distances.genuine.p50', pct=False)} / {_ms(st, 'distances.genuine.p1', pct=False)} / {_ms(st, 'distances.genuine.p99', pct=False)}; "
            "non-mated closest "
            f"{_ms(st, 'distances.non_mated_closest.p50', pct=False)} / {_ms(st, 'distances.non_mated_closest.p1', pct=False)} / {_ms(st, 'distances.non_mated_closest.p99', pct=False)}"
        )
        L.append(
            f"- margin (median) correct matches {_ms(st, 'distances.margin_correct_matches.p50', pct=False)}, "
            f"strangers {_ms(st, 'distances.margin_non_mated.p50', pct=False)}"
        )
        L.append(
            f"- 1:1 verification: AUC {_ms(st, 'verification_1to1.roc_auc', pct=False, digits=5)}, "
            + ", ".join(
                f"TAR@FAR {far:g} {_ms(st, f'verification_1to1.tar_at_far_{far:g}')}"
                for far in (1e-2, 1e-3, 1e-4)
            )
        )
        worst = s0["worst_identities_at_production_threshold"][
            "most_false_matches_attracted"
        ][:5]
        if worst:
            L.append(
                f"- members attracting most strangers at {prod_key} (seed 0): "
                + ", ".join(f"{w['identity']} ({w['false_matches']})" for w in worst)
            )

    # Strategy comparison at each FPIR target, per gallery size.
    targets = config.get("target_fpirs", [])
    gals = sorted(
        {a["gallery_size_requested"] for a in agg},
        key=lambda g: (g == "all", int(g) if g != "all" else 0),
    )
    if targets and len({a["strategy"] for a in agg}) > 1:
        L.append("\n## Strategy comparison (FNIR and misID at each target FPIR)\n")
        for g in gals:
            L.append(f"\n**Gallery {g}**\n")
            L.append(
                "| strategy | "
                + " | ".join(f"FNIR @ FPIR {t:g}" for t in targets)
                + " | "
                + " | ".join(f"misID @ FPIR {t:g}" for t in targets)
                + " | rank-1 | EER |"
            )
            L.append("|---|" + "---|" * (2 * len(targets) + 2))
            for a in (x for x in agg if x["gallery_size_requested"] == g):
                st = a["metrics"]
                L.append(
                    f"| {a['strategy']} | "
                    + " | ".join(
                        _ms(st, f"operating_points.fpir_target_{t:g}.fnir")
                        for t in targets
                    )
                    + " | "
                    + " | ".join(
                        _ms(st, f"operating_points.fpir_target_{t:g}.misid_rate")
                        for t in targets
                    )
                    + f" | {_ms(st, 'cmc.rank_1')} | {_ms(st, 'eer.rate')} |"
                )

    if plots:
        L.append("\n## Plots\n")
        for p in plots:
            L.append(f"![{p}]({p})")
    L.append("\n## Files\n")
    L.append(
        "- `summary.json`: every metric, mean/std/min/max over seeds, plus the full seed-0 result"
    )
    L.append(
        "- `metrics_per_seed.json`: every metric for every (strategy, gallery, seed)"
    )
    L.append("- `operating_points.csv`: the tables above as CSV")
    L.append(
        "- `det_curve.csv`: FPIR / FNIR / misID / FDR on a threshold grid for every run"
    )
    L.append(
        "- `run_config.json`: exact configuration, git SHA, model, dataset stats, parity check"
    )
    return "\n".join(L) + "\n"


def plot_all(  # noqa: C901
    out_dir: Path,
    curve: list[dict[str, Any]],
    seed0_results: dict[tuple[str, str], Any],
    prod_threshold: float,
    focus: str,
) -> list[str]:
    """DET per gallery size (all strategies), plus error rates vs threshold and
    distance histograms for ``focus`` (the production strategy)."""
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("[report] matplotlib not installed; skipping plots")
        return []

    # Mean curve over seeds per (strategy, gallery): rows of t, fpir, fnir, misid.
    acc: dict[tuple[str, str], dict[float, list[tuple[float, float, float]]]] = (
        defaultdict(lambda: defaultdict(list))
    )
    for r in curve:
        acc[(r["strategy"], r["gallery_size_requested"])][r["threshold"]].append(
            (r["fpir"], r["fnir"], r["misid_rate"])
        )
    curves = {
        key: np.array([[t, *np.nanmean(np.array(v[t]), axis=0)] for t in sorted(v)])
        for key, v in acc.items()
    }
    strategies = sorted({k[0] for k in curves})
    gals = sorted({k[1] for k in curves}, key=lambda g: (g == "all", g.zfill(9)))
    files: list[str] = []

    def save(fig: Any, ax: Any, title: str, name: str) -> None:
        ax.set_title(title)
        ax.grid(True, which="both", alpha=0.3)
        ax.legend(fontsize=7)
        fig.tight_layout()
        fig.savefig(out_dir / name, dpi=130)
        plt.close(fig)
        files.append(name)

    for g in gals:
        fig, ax = plt.subplots(figsize=(7, 5))
        for s in strategies:
            if (s, g) in curves:
                arr = curves[(s, g)]
                ax.plot(arr[:, 1], arr[:, 2], label=s)
                i = int(np.argmin(np.abs(arr[:, 0] - prod_threshold)))
                ax.scatter([arr[i, 1]], [arr[i, 2]], marker="o", s=18)
        # symlog: a log scale that still shows exact zeros (common at low FPIR)
        ax.set_xscale("symlog", linthresh=1e-4)
        ax.set_yscale("symlog", linthresh=1e-4)
        ax.set_xlabel("FPIR (strangers matched to a member)")
        ax.set_ylabel("FNIR (members not matched to themselves)")
        save(
            fig,
            ax,
            f"DET, gallery {g} (dot = threshold {prod_threshold:g})",
            f"det_gallery_{g}.png",
        )

    fig, ax = plt.subplots(figsize=(7, 5))
    for g in gals:
        if (focus, g) in curves:
            arr = curves[(focus, g)]
            for col, style, metric in (
                (1, "-", "FPIR"),
                (2, "--", "FNIR"),
                (3, ":", "misID"),
            ):
                ax.plot(
                    arr[:, 0],
                    arr[:, col],
                    linestyle=style,
                    label=f"{metric}, gallery {g}",
                )
    ax.axvline(prod_threshold, color="grey", linewidth=0.8)
    ax.set_yscale("symlog", linthresh=1e-4)
    ax.set_xlabel("cosine distance threshold")
    ax.set_ylabel("rate")
    save(
        fig, ax, f"Error rates vs threshold, {focus}", f"rates_vs_threshold_{focus}.png"
    )

    bins = np.linspace(0, 1.4, 141).tolist()
    for (s, g), res in seed0_results.items():
        if s != focus:
            continue
        fig, ax = plt.subplots(figsize=(7, 4.5))
        for values, alpha, label in (
            (res.true_dist[res.mated], 0.6, "genuine (own template)"),
            (res.top1_dist[~res.mated], 0.6, "stranger → closest member"),
            (res.impostor_dists, 0.3, "impostor sample"),
        ):
            values = values[np.isfinite(values)]
            if values.size:
                ax.hist(values, bins=bins, alpha=alpha, density=True, label=label)
        ax.axvline(
            prod_threshold,
            color="k",
            linewidth=0.8,
            label=f"threshold {prod_threshold:g}",
        )
        ax.set_xlabel("cosine distance")
        save(
            fig,
            ax,
            f"Distance distributions, {s}, gallery {g}, seed 0",
            f"distances_{s}_gallery_{g}.png",
        )
    return files
