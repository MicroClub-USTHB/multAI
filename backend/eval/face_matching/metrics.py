"""Open-set 1:N search and its metrics. Pure numpy, no model, no database.

Distance is cosine distance ``1 - a.b / (|a||b|)``, the same as pgvector's
``<=>`` used by ``FindClosestParticipantByEmbedding`` / ``InsertPhotoFaceWithApproval``.
Search here is exact. Production has an HNSW (approximate) index on
``users.face_embedding`` but searches only an event's participants, which
Postgres likely compares exactly (not measured).

Glossary (also written into every report):

- mated probe: a face whose owner is enrolled in the gallery.
- non-mated probe: a face whose owner is not enrolled (a stranger).
- FPIR(t): share of non-mated probes matched to someone at threshold t.
  The privacy metric: a stranger's photo sent to a member.
- misID(t): share of mated probes matched to the WRONG member at t.
  Also a privacy leak, hidden by FPIR alone.
- FNIR(t): share of mated probes not matched to their owner at t
  (no match, or the wrong member). TPIR = 1 - FNIR.
- FNIR end-to-end: FNIR counting mated photos where no face was detected.
- FDR(t): share of all matches that go to the wrong person, on the probe mix
  of this dataset and at assumed shares of enrolled faces in real photos.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np


@dataclass
class SearchResult:
    """Per-probe nearest-member search output. Index -1 / NaN where n/a."""

    true_idx: np.ndarray  # (n,) gallery index of owner, -1 if non-mated
    top1_idx: np.ndarray  # (n,) closest gallery identity
    top1_dist: np.ndarray  # (n,)
    top2_dist: np.ndarray  # (n,) distance to 2nd closest identity (inf if none)
    true_dist: np.ndarray  # (n,) distance to own template (NaN if non-mated)
    true_rank: np.ndarray  # (n,) 1-based rank of owner (-1 if non-mated)
    impostor_dists: np.ndarray  # sample of probe-vs-other-member distances
    n_faces: np.ndarray = field(default_factory=lambda: np.zeros(0, int))

    @property
    def mated(self) -> np.ndarray:
        return self.true_idx >= 0

    def subset(self, mask: np.ndarray) -> "SearchResult":
        return SearchResult(
            true_idx=self.true_idx[mask],
            top1_idx=self.top1_idx[mask],
            top1_dist=self.top1_dist[mask],
            top2_dist=self.top2_dist[mask],
            true_dist=self.true_dist[mask],
            true_rank=self.true_rank[mask],
            impostor_dists=self.impostor_dists,
            n_faces=self.n_faces[mask] if self.n_faces.size else self.n_faces,
        )


def _l2n(x: np.ndarray) -> np.ndarray:
    x = np.asarray(x, np.float64)
    return x / np.linalg.norm(x, axis=-1, keepdims=True).clip(min=1e-12)


def search(
    probes: np.ndarray,
    true_idx: np.ndarray,
    templates: list[np.ndarray],
    *,
    impostors_per_probe: int = 20,
    seed: int = 0,
    chunk: int = 1024,
) -> SearchResult:
    """Nearest gallery identity for every probe.

    ``templates[i]`` is identity i's ``(m_i, d)`` template; an identity's
    distance is its closest vector (m_i=1 for a single stored embedding).
    """
    n = probes.shape[0]
    n_ids = len(templates)
    true_idx = np.asarray(true_idx, int)
    out = SearchResult(
        true_idx=true_idx,
        top1_idx=np.full(n, -1, int),
        top1_dist=np.full(n, np.inf),
        top2_dist=np.full(n, np.inf),
        true_dist=np.full(n, np.nan),
        true_rank=np.full(n, -1, int),
        impostor_dists=np.zeros(0),
    )
    if n == 0 or n_ids == 0:
        return out

    gallery = _l2n(np.concatenate(templates, axis=0))
    sizes = np.array([t.shape[0] for t in templates])
    starts = np.concatenate([[0], np.cumsum(sizes)[:-1]])
    rng = np.random.default_rng(seed)
    imp: list[np.ndarray] = []

    for lo in range(0, n, chunk):
        hi = min(lo + chunk, n)
        d = 1.0 - _l2n(probes[lo:hi]) @ gallery.T
        d_id = np.minimum.reduceat(d, starts, axis=1)  # (c, n_ids)
        rows = np.arange(hi - lo)
        top1 = np.argmin(d_id, axis=1)
        out.top1_idx[lo:hi] = top1
        out.top1_dist[lo:hi] = d_id[rows, top1]
        if n_ids >= 2:
            out.top2_dist[lo:hi] = np.partition(d_id, 1, axis=1)[:, 1]

        t = true_idx[lo:hi]
        m = t >= 0
        if m.any():
            td = d_id[rows[m], t[m]]
            out.true_dist[lo:hi][m] = td
            out.true_rank[lo:hi][m] = (d_id[m] < td[:, None]).sum(axis=1) + 1

        if impostors_per_probe > 0 and n_ids > 1:
            cols = rng.integers(0, n_ids, size=(hi - lo, impostors_per_probe))
            vals = d_id[rows[:, None], cols]
            keep = cols != t[:, None]
            imp.append(vals[keep])

    if imp:
        out.impostor_dists = np.concatenate(imp)
    return out


# -- threshold-dependent rates ---------------------------------------------


def rates(
    res: SearchResult,
    thresholds: np.ndarray,
    *,
    mated_detection_misses: int = 0,
    mated_shares: tuple[float, ...] = (),
) -> dict[str, np.ndarray | int]:
    t = np.asarray(thresholds, float)[None, :]
    mated = res.mated
    nm_d = res.top1_dist[~mated][:, None]
    m_d = res.top1_dist[mated][:, None]
    correct = (res.top1_idx[mated] == res.true_idx[mated])[:, None]

    n_nm = int((~mated).sum())
    n_m = int(mated.sum())
    fp = (nm_d <= t).sum(axis=0)
    tp = (correct & (m_d <= t)).sum(axis=0)
    mis = (~correct & (m_d <= t)).sum(axis=0)
    nomatch = (m_d > t).sum(axis=0)

    def div(a: np.ndarray, b: float) -> np.ndarray:
        return a / b if b > 0 else np.full(a.shape, np.nan)

    fpir = div(fp, n_nm)
    tpir = div(tp, n_m)
    misid = div(mis, n_m)
    out: dict[str, np.ndarray | int] = {
        "n_mated": n_m,
        "n_non_mated": n_nm,
        "false_positives": fp,
        "true_positives": tp,
        "misidentifications": mis,
        "fpir": fpir,
        "fnir": 1.0 - tpir if n_m else tpir,
        "tpir": tpir,
        "misid_rate": misid,
        "no_match_rate": div(nomatch, n_m),
        "fnir_end_to_end": 1.0 - div(tp, n_m + mated_detection_misses),
        "fdr_dataset_mix": (fp + mis) / np.maximum(fp + mis + tp, 1),
    }
    for share in mated_shares:
        wrong = (1 - share) * fpir + share * misid
        right = share * tpir
        out[f"fdr_at_mated_share_{share:g}"] = wrong / np.where(
            wrong + right > 0, wrong + right, np.nan
        )
    return out


def threshold_for_fpir(
    non_mated_top1: np.ndarray, target: float
) -> dict[str, float | bool]:
    """Largest threshold whose FPIR does not exceed ``target`` (exact)."""
    d = np.sort(np.asarray(non_mated_top1, float))
    n = d.size
    if n == 0:
        return {
            "threshold": float("nan"),
            "fpir": float("nan"),
            "resolution_limited": True,
        }
    allowed = int(math.floor(target * n))
    if allowed >= n:
        thr = float(d[-1])
    else:
        thr = float(np.nextafter(d[allowed], -np.inf))
    achieved = float((d <= thr).sum() / n)
    return {
        "threshold": thr,
        "fpir": achieved,
        # Fewer than 1/target non-mated probes: target is below what we can see.
        "resolution_limited": target < 1.0 / n,
    }


def eer(res: SearchResult, step: float = 0.0005) -> dict[str, float]:
    """Point where FPIR == FNIR (open-set equal error rate)."""
    grid = np.arange(0.0, 1.5 + step, step)
    r = rates(res, grid)
    fpir = np.asarray(r["fpir"])
    fnir = np.asarray(r["fnir"])
    if np.isnan(fpir).all() or np.isnan(fnir).all():
        return {"threshold": float("nan"), "rate": float("nan")}
    i = int(np.nanargmin(np.abs(fpir - fnir)))
    return {"threshold": float(grid[i]), "rate": float((fpir[i] + fnir[i]) / 2)}


# -- threshold-free metrics ------------------------------------------------


def cmc(res: SearchResult, ranks: tuple[int, ...] = (1, 5, 10, 20)) -> dict[str, float]:
    """Closed-set identification accuracy: owner within the top-k members."""
    r = res.true_rank[res.mated]
    if r.size == 0:
        return {f"rank_{k}": float("nan") for k in ranks}
    return {f"rank_{k}": float((r <= k).mean()) for k in ranks}


def _stats(x: np.ndarray) -> dict[str, float]:
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    if x.size == 0:
        return {"n": 0}
    p = np.percentile(x, [0.1, 1, 5, 25, 50, 75, 95, 99, 99.9])
    return {
        "n": int(x.size),
        "mean": float(x.mean()),
        "std": float(x.std()),
        "min": float(x.min()),
        "p0.1": float(p[0]),
        "p1": float(p[1]),
        "p5": float(p[2]),
        "p25": float(p[3]),
        "p50": float(p[4]),
        "p75": float(p[5]),
        "p95": float(p[6]),
        "p99": float(p[7]),
        "p99.9": float(p[8]),
        "max": float(x.max()),
    }


def distance_distributions(res: SearchResult) -> dict[str, dict[str, float]]:
    mated = res.mated
    correct = mated & (res.top1_idx == res.true_idx)
    return {
        # distance from a mated face to its owner's template
        "genuine": _stats(res.true_dist[mated]),
        # distance from a stranger's face to the closest member (what the
        # threshold is compared against for strangers)
        "non_mated_closest": _stats(res.top1_dist[~mated]),
        # random probe-vs-other-member distances (1:1 impostor scores)
        "impostor_sample": _stats(res.impostor_dists),
        # gap between best and 2nd best member: small = ambiguous match
        "margin_correct_matches": _stats((res.top2_dist - res.top1_dist)[correct]),
        "margin_non_mated": _stats((res.top2_dist - res.top1_dist)[~mated]),
    }


def d_prime(genuine: np.ndarray, impostor: np.ndarray) -> float:
    g = np.asarray(genuine, float)
    i = np.asarray(impostor, float)
    g, i = g[np.isfinite(g)], i[np.isfinite(i)]
    if g.size < 2 or i.size < 2:
        return float("nan")
    return float(abs(i.mean() - g.mean()) / math.sqrt((g.var() + i.var()) / 2))


def verification(
    res: SearchResult, fars: tuple[float, ...] = (1e-2, 1e-3, 1e-4)
) -> dict[str, float]:
    """1:1 view (what LFW-style benchmarks report), for comparison only."""
    g = res.true_dist[res.mated]
    g = g[np.isfinite(g)]
    imp = np.sort(res.impostor_dists[np.isfinite(res.impostor_dists)])
    out: dict[str, float] = {
        "genuine_pairs": int(g.size),
        "impostor_pairs": int(imp.size),
    }
    if g.size == 0 or imp.size == 0:
        return out
    # AUC = P(genuine distance < impostor distance), ties count half.
    less = np.searchsorted(imp, g, side="left")
    leq = np.searchsorted(imp, g, side="right")
    out["roc_auc"] = float(((imp.size - leq) + 0.5 * (leq - less)).mean() / imp.size)
    out["d_prime_genuine_vs_impostor"] = d_prime(g, imp)
    for far in fars:
        thr = threshold_for_fpir(imp, far)
        out[f"tar_at_far_{far:g}"] = float((g <= thr["threshold"]).mean())
        out[f"threshold_at_far_{far:g}"] = float(thr["threshold"])
    return out


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """95% Wilson score interval for a proportion k/n."""
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, centre - half), min(1.0, centre + half))


def per_identity(
    res: SearchResult, threshold: float, n_ids: int
) -> dict[str, np.ndarray]:
    """Per gallery identity: strangers it attracts, and its own miss rate."""
    mated = res.mated
    nm_hit = (~mated) & (res.top1_dist <= threshold)
    attracted = np.bincount(res.top1_idx[nm_hit], minlength=n_ids)
    owned = np.bincount(res.true_idx[mated], minlength=n_ids)
    hit = mated & (res.top1_idx == res.true_idx) & (res.top1_dist <= threshold)
    found = np.bincount(res.true_idx[hit], minlength=n_ids)
    with np.errstate(invalid="ignore", divide="ignore"):
        fnir = 1.0 - found / owned
    return {"false_matches_attracted": attracted, "mated_probes": owned, "fnir": fnir}
