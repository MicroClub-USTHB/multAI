"""CLI: ``uv run python -m eval.face_matching --data <dir> --out <dir>``.

Run from ``backend/``. See ``backend/docs/face-matching-eval.md``.
"""

from __future__ import annotations

import argparse
import datetime as dt
import subprocess
import sys
import time
from dataclasses import asdict
from pathlib import Path

import numpy as np

from app.core.constant import MIN_ENROLL_IMAGES
from app.worker.photo_worker.settings import settings as worker_settings

from . import report
from .dataset import Dataset, enrollable_count, load_dataset, make_split
from .extract import Extractor, ImageFaces, ParityResult, parity_check, run
from .protocol import evaluate_split
from .strategies import STRATEGIES


def _floats(s: str) -> tuple[float, ...]:
    return tuple(float(x) for x in s.split(",") if x.strip())


def _gallery_sizes(s: str) -> list[int | None]:
    out: list[int | None] = []
    for x in s.split(","):
        x = x.strip()
        if x:
            out.append(None if x == "all" else int(x))
    return out


def _git(*args: str) -> str:
    try:
        return subprocess.check_output(
            ["git", *args], text=True, stderr=subprocess.DEVNULL
        ).strip()
    except Exception:
        return "unknown"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="python -m eval.face_matching", description=__doc__
    )
    p.add_argument(
        "--data",
        type=Path,
        required=True,
        help="dataset root: <root>/<identity>/<image>",
    )
    p.add_argument(
        "--labels",
        type=Path,
        default=None,
        help="optional labels.csv (path,identity,x1,y1,x2,y2)",
    )
    p.add_argument(
        "--out", type=Path, required=True, help="output dir (keep it outside the repo)"
    )
    p.add_argument(
        "--cache-dir",
        type=Path,
        default=None,
        help="embedding cache (default <out>/../cache)",
    )
    p.add_argument(
        "--k",
        type=int,
        default=MIN_ENROLL_IMAGES,
        help=f"enrollment images per member (default MIN_ENROLL_IMAGES={MIN_ENROLL_IMAGES})",
    )
    p.add_argument(
        "--gallery-sizes",
        default="all",
        help="comma list of enrolled-member counts, 'all' = every enrollable identity",
    )
    p.add_argument(
        "--seeds", type=int, default=5, help="repetitions with different splits"
    )
    p.add_argument(
        "--strategies",
        default="current",
        help=f"comma list or 'all': {', '.join(STRATEGIES)}",
    )
    p.add_argument("--target-fpirs", default="0.01,0.001,0.0001")
    p.add_argument(
        "--extra-thresholds",
        default="0.3,0.4,0.6",
        help="extra fixed thresholds to report next to the production one",
    )
    p.add_argument(
        "--mated-shares",
        default="0.05,0.1,0.3",
        help="assumed share of faces in real photos that belong to members, for FDR",
    )
    p.add_argument("--impostors-per-probe", type=int, default=20)
    p.add_argument(
        "--parity-samples",
        type=int,
        default=50,
        help="identities re-enrolled through the real compute_average_embedding (0 = skip)",
    )
    p.add_argument(
        "--limit-identities",
        type=int,
        default=None,
        help="smoke runs: first N identities only",
    )
    p.add_argument(
        "--providers",
        default=None,
        help="override FACE_EMBEDDING_PROVIDERS, e.g. CPUExecutionProvider",
    )
    p.add_argument("--no-plots", action="store_true")
    p.add_argument(
        "--checkpoint-every",
        type=int,
        default=0,
        help="write an interim report (no plots) to <out>/checkpoints/ every N "
        "extracted images; 0 = off",
    )
    p.add_argument(
        "--cached-only",
        action="store_true",
        help="evaluate only identities whose images are all cached; no extraction",
    )
    p.add_argument(
        "--order-seed",
        type=int,
        default=12345,
        help="seed for the random identity order used for extraction and checkpoints",
    )
    return p.parse_args(argv)


def _evaluate_and_write(  # noqa: C901
    args: argparse.Namespace,
    dataset: Dataset,
    faces: dict[str, ImageFaces],
    extractor: Extractor,
    parity: ParityResult,
    out: Path,
    *,
    plots_enabled: bool,
    t0: float,
    label: str,
) -> None:
    """Run the protocol on ``dataset`` and write every output file to ``out``."""
    out.mkdir(parents=True, exist_ok=True)
    strategies, gallery_sizes = args.strategies, args.gallery_sizes
    target_fpirs, mated_shares = args.target_fpirs, args.mated_shares
    extra_thresholds = args.extra_thresholds
    prod_threshold = float(worker_settings.similarity_threshold)
    n_ids = len(dataset.by_identity())
    n_enrollable = enrollable_count(dataset, args.k)

    per_seed: list[dict] = []
    curve: list[dict] = []
    seed0_results = {}
    grid = np.round(np.arange(0.0, 1.2001, 0.005), 6)
    for g in gallery_sizes:
        for seed in range(args.seeds):
            split = make_split(dataset, k=args.k, gallery_size=g, seed=seed)
            for s in strategies:
                se = evaluate_split(
                    split,
                    faces,
                    s,
                    gallery_size_requested=g,
                    impostors_per_probe=args.impostors_per_probe,
                )
                m = report.split_metrics(
                    se,
                    prod_threshold=prod_threshold,
                    target_fpirs=target_fpirs,
                    extra_thresholds=extra_thresholds,
                    mated_shares=mated_shares,
                )
                per_seed.append(m)
                curve.extend(report.curve_rows(se, grid, mated_shares))
                if seed == 0:
                    seed0_results[(s, report._gal_label(g))] = se.result

    agg = report.aggregate(per_seed)
    config = {
        "created_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "checkpoint": label,
        "git_sha": _git("rev-parse", "HEAD"),
        "git_dirty": bool(_git("status", "--porcelain")),
        "command": " ".join(sys.argv),
        "dataset_root": str(dataset.root),
        "labels_csv": str(args.labels) if args.labels else None,
        "dataset_stats": {
            "images": len(dataset.images),
            "identities": n_ids,
            "enrollable_identities": n_enrollable,
        },
        "model_name": extractor.model_name,
        "det_size": list(extractor.det_size_used),
        "providers": extractor.providers_used,
        "k_enroll": args.k,
        "seeds": args.seeds,
        "gallery_sizes": [report._gal_label(g) for g in gallery_sizes],
        "strategies": strategies,
        "production_threshold": prod_threshold,
        "target_fpirs": list(target_fpirs),
        "extra_thresholds": list(extra_thresholds),
        "mated_shares": list(mated_shares),
        "impostors_per_probe": args.impostors_per_probe,
        "distance": "cosine distance (pgvector <=>), exact search",
        "parity": asdict(parity),
        "model_calls_this_run": extractor.model_calls,
        "elapsed_seconds": round(time.monotonic() - t0, 1),
    }
    report.write_json(out / "run_config.json", config)
    report.write_json(out / "metrics_per_seed.json", per_seed)
    report.write_json(out / "summary.json", {"config": config, "results": agg})
    report.write_csv(out / "det_curve.csv", curve)
    report.write_csv(
        out / "operating_points.csv", report.operating_rows(agg, mated_shares)
    )
    plots: list[str] = []
    if plots_enabled:
        try:
            plots = report.plot_all(
                out, curve, seed0_results, prod_threshold, focus=strategies[0]
            )
        except Exception as exc:  # a plot must never lose the numbers
            print(f"[warn] plotting failed: {exc!r}", file=sys.stderr)
    (out / "report.md").write_text(report.markdown(config, agg, plots, mated_shares))

    # One headline line per gallery size for the production strategy.
    prod_key = f"operating_points.production_{prod_threshold:g}."
    for a in (a for a in agg if a["strategy"] == strategies[0]):
        mean = {k: v["mean"] for k, v in a["metrics"].items()}
        print(
            f"[{label}] {a['strategy']} gallery={a['gallery_size_requested']}: "
            f"FPIR@{prod_threshold:g}={mean.get(prod_key + 'fpir', np.nan):.3%} "
            f"misID={mean.get(prod_key + 'misid_rate', np.nan):.3%} "
            f"FNIR={mean.get(prod_key + 'fnir', np.nan):.3%}",
            flush=True,
        )
    print(f"[{label}] wrote {out / 'report.md'}", flush=True)


def _subset(dataset: Dataset, identities: list[str]) -> Dataset:
    keep = set(identities)
    return Dataset(
        root=dataset.root, images=[i for i in dataset.images if i.identity in keep]
    )


def main(argv: list[str] | None = None) -> int:  # noqa: C901
    args = parse_args(argv)
    t0 = time.monotonic()
    out: Path = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    cache = (args.cache_dir or out.parent / "cache").resolve()
    repo = Path(__file__).resolve().parents[3]
    if out.is_relative_to(repo) or cache.is_relative_to(repo):
        print(
            "[warn] output/cache are inside the repo; they hold embeddings — keep them out of git",
            file=sys.stderr,
        )

    args.strategies = (
        list(STRATEGIES) if args.strategies == "all" else args.strategies.split(",")
    )
    for s in args.strategies:
        if s not in STRATEGIES:
            raise SystemExit(f"unknown strategy {s!r}; choose from {list(STRATEGIES)}")
    args.gallery_sizes = _gallery_sizes(args.gallery_sizes)
    args.target_fpirs = _floats(args.target_fpirs)
    args.extra_thresholds = _floats(args.extra_thresholds)
    args.mated_shares = _floats(args.mated_shares)
    providers = args.providers.split(",") if args.providers else None

    dataset = load_dataset(args.data, args.labels, args.limit_identities)
    extractor = Extractor(cache, providers=providers, det_size=None)
    print(
        f"[model] {extractor.model_name}, det {extractor.det_size_used}, "
        f"providers {extractor.providers_used}, cache {cache}",
        flush=True,
    )

    groups = dataset.by_identity()
    # Extract identity by identity in a seeded random order, so every
    # checkpoint is a random sample of identities, not an alphabetical slice.
    order = [
        sorted(groups)[i]
        for i in np.random.default_rng(args.order_seed).permutation(len(groups))
    ]
    if args.cached_only:
        order = [
            ident
            for ident in order
            if all(extractor.is_cached(i) for i in groups[ident])
        ]
        print(f"[cached-only] {len(order)} fully cached identities", flush=True)
        if not order:
            raise SystemExit("nothing cached yet")
        dataset = _subset(dataset, order)
        groups = dataset.by_identity()

    n_ids = len(groups)
    n_enrollable = enrollable_count(dataset, args.k)
    print(
        f"[data] {len(dataset.images)} images, {n_ids} identities, "
        f"{n_enrollable} enrollable with K={args.k}",
        flush=True,
    )
    if n_enrollable == 0:
        raise SystemExit("no identity has K+1 images; lower --k or use another dataset")

    faces: dict[str, ImageFaces] = {}
    done_ids: list[str] = []
    parity: ParityResult | None = None
    since_checkpoint = 0

    def check_parity() -> ParityResult:
        sub = _subset(dataset, done_ids)
        split = make_split(sub, k=args.k, gallery_size=None, seed=0)
        result = run(
            parity_check(extractor, split.gallery, faces, args.parity_samples, seed=0)
        )
        print(
            f"[parity] {result.identities_checked} identities vs production "
            f"compute_average_embedding: max |diff| {result.max_abs_diff:.2e}, "
            f"{len(result.failures)} failures",
            flush=True,
        )
        if result.failures:
            for f in result.failures[:10]:
                print(f"  - {f}", file=sys.stderr)
            raise SystemExit(
                "parity check failed: the harness does not reproduce production enrollment"
            )
        return result

    for ident in order:
        faces.update(run(extractor.extract_all(groups[ident], quiet=True)))
        done_ids.append(ident)
        since_checkpoint += len(groups[ident])
        if (
            args.checkpoint_every
            and since_checkpoint >= args.checkpoint_every
            and len(done_ids) < len(order)
        ):
            since_checkpoint = 0
            sub = _subset(dataset, done_ids)
            if enrollable_count(sub, args.k) < 2:
                continue
            if parity is None:
                parity = check_parity()
            label = f"checkpoint_{len(sub.images):05d}_images"
            _evaluate_and_write(
                args,
                sub,
                faces,
                extractor,
                parity,
                out / "checkpoints" / label,
                plots_enabled=False,
                t0=t0,
                label=label,
            )

    print(
        f"[extract] done: {len(faces)} images, {extractor.model_calls} model calls",
        flush=True,
    )
    if parity is None:
        parity = check_parity()
    _evaluate_and_write(
        args,
        dataset,
        faces,
        extractor,
        parity,
        out,
        plots_enabled=not args.no_plots,
        t0=t0,
        label="final",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
