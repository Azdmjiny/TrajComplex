#!/usr/bin/env python3
"""Reproduce the descriptive hourly baseline comparison and its paper table."""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.ndimage import uniform_filter1d

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
EXPECTED_CHECKPOINT_SHAS = {
    "c0d98e6cde14baf99d28b7d336c282eb245f1ce485c248c32a58fd9ccf5358e5": "original epoch-60 file",
    "8662569e0b976c0686df8bcee8ef2c2cbd0cfaf4fa446c61f6e675526b626a3f": "metadata-corrected re-export of the same tensors",
}
CONFIG = dict(normalize=False, n_radii=64, min_samples=15, min_fit_points=8,
              min_pairs=10, correlation_bounds=(0.02, 0.30),
              min_radius_ratio=2.0, min_r_squared=0.90, max_pairs=5_000_000)
METRICS = [
    ("D", "D", "dimensionless", 1),
    ("n_aircraft", "Aircraft count", "aircraft", 1),
    ("pairwise_horizontal_distance_median_m", "Pairwise horizontal distance, median", "km", 1000),
    ("pairwise_horizontal_distance_p05_m", "Pairwise horizontal distance, P05", "km", 1000),
    ("path_length_2d_median_m", "2-D path length, aircraft median", "km", 1000),
    ("turning_angle_median_rad", "Cumulative turning angle, aircraft median", "rad", 1),
]


def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def track_geometry(track):
    """Raw 2-D length; total absolute turn after 5-point edge-padded smoothing."""
    xy = np.asarray(track, dtype=float)[:, :2]
    length = float(np.linalg.norm(np.diff(xy, axis=0), axis=1).sum())
    delta = np.diff(uniform_filter1d(xy, size=5, axis=0, mode="nearest"), axis=0)
    valid = np.linalg.norm(delta, axis=1) >= 100.0
    headings = np.arctan2(delta[:, 1], delta[:, 0])
    changes = (np.diff(headings) + np.pi) % (2 * np.pi) - np.pi
    keep = valid[:-1] & valid[1:]
    return length, float(np.abs(changes[keep]).sum()), int(keep.sum())


def pairwise_distances(tracks):
    """Median/P05 (metres) over simultaneous unordered aircraft-pair samples."""
    by_time = {}
    for xyz, times in tracks:
        for t, point in zip(times, xyz):
            by_time.setdefault(float(t), []).append(point[:2])
    distances = []
    for points in by_time.values():
        for i in range(len(points) - 1):
            for j in range(i + 1, len(points)):
                distances.append(float(np.linalg.norm(points[i] - points[j])))
    if not distances:
        return float("nan"), float("nan"), 0
    return float(np.median(distances)), float(np.quantile(distances, .05)), len(distances)


def summarize(detail, output):
    if detail.scene_id.duplicated().any():
        raise ValueError("Duplicate hourly scene ids")
    valid = detail.loc[detail.D_status.eq("ok")].copy()
    if not np.isfinite(valid[[m[0] for m in METRICS]].to_numpy(dtype=float)).all():
        raise ValueError("Nonfinite values in the common-valid population")
    valid["group"], edges = pd.qcut(valid.D, 3, labels=["Low D", "Middle D", "High D"], retbins=True)
    rows = []
    for group in ["Low D", "Middle D", "High D"]:
        part = valid.loc[valid.group.eq(group)]
        for column, label, unit, divisor in METRICS:
            values = part[column] / divisor
            rows.append(dict(group=group, hours=len(part), indicator=label, unit=unit,
                             median=values.median(), q25=values.quantile(.25), q75=values.quantile(.75)))
    profile = pd.DataFrame(rows)
    profile.to_csv(output / "metric_profiles.csv", index=False, float_format="%.10g")
    lines = [r"\begin{table*}[!t]", r"\centering",
             r"\caption{\normalfont Hourly indicator profiles by $D$ tertile. Entries are median [Q1, Q3] over the common-valid hours.}",
             r"\label{tab:baseline_profiles}", r"\small", r"\setlength{\tabcolsep}{4pt}",
             r"\begin{tabular}{lccc}", r"\hline"]
    counts = [int(valid.group.eq(g).sum()) for g in ["Low D", "Middle D", "High D"]]
    lines += ["Indicator & " + " & ".join(f"{g} ($n={n}$)" for g, n in zip(["Low $D$", "Middle $D$", "High $D$"], counts)) + r" \\", r"\hline"]
    for _, label, unit, _ in METRICS:
        entries = profile.loc[profile.indicator.eq(label)]
        display = "$D$" if label == "D" else label
        if unit in ("km", "rad"):
            display += f" ({unit})"
        fmt = ".0f" if label == "Aircraft count" else ".2f"
        cells = [f"{r.median:{fmt}} [{r.q25:{fmt}}, {r.q75:{fmt}}]" for r in entries.itertuples()]
        lines.append(display + " & " + " & ".join(cells) + r" \\")
    lines += [r"\hline", r"\end{tabular}", r"\end{table*}"]
    (output / "table.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {"hours": len(detail), "valid_D": len(valid), "D_tertile_edges": edges.tolist(),
            "group_counts": counts, "grouping": "pandas.qcut(D, 3); only common-valid hours; equal weight per hour"}


def compute(data, checkpoint, limit):
    import torch
    from Encoder.trajectory_encoder.inference import FrozenEncoder
    try:
        from complexity.calculator import ComplexityConfig, estimate_complexity
    except ModuleNotFoundError as exc:
        if exc.name != "complexity":
            raise
        # Older macOS checkouts retained the directory's capitalized spelling.
        from Complexity.calculator import ComplexityConfig, estimate_complexity
    if sha(checkpoint) not in EXPECTED_CHECKPOINT_SHAS:
        raise ValueError("Checkpoint differs from the published experiment; supply the bundled or original epoch-60 checkpoint")
    mapping_path = data / "WSSS_arrival_flight_hours.csv"
    mapping = pd.read_csv(mapping_path, keep_default_na=False)
    mapping = mapping.loc[(mapping.airport == "WSSS") & (mapping.traffic_label == "arrival")]
    identities = {}
    for r in mapping.itertuples():
        key = (int(r.hour_utc), str(r.flight_id))
        if not r.icao24 or (key in identities and identities[key] != r.icao24):
            raise ValueError(f"Missing or ambiguous ICAO identity: {key}")
        identities[key] = r.icao24
    paths = sorted((data / "hours").glob("*.npz"))
    if len(paths) != 720:
        raise ValueError(f"Expected 720 hourly archives, got {len(paths)}")
    if limit:
        paths = paths[:limit]
    torch.set_num_threads(2)
    torch.manual_seed(43)
    torch.use_deterministic_algorithms(True)
    encoder = FrozenEncoder(checkpoint, pooling="sum", device="cpu")
    cfg = ComplexityConfig(**CONFIG)
    rows, hashes = [], {}
    for ix, path in enumerate(paths, 1):
        hashes[path.name] = sha(path)
        hour = int(datetime.strptime(path.stem, "%Y-%m-%dT%HZ").replace(tzinfo=timezone.utc).timestamp())
        with np.load(path, allow_pickle=False) as z:
            xyz, offsets, times, ids, labels = (z[k] for k in ["enu_m", "offsets", "time", "flight_ids", "traffic_label"])
            if (xyz.shape != (len(times), 3) or offsets.shape != (len(ids) + 1,)
                    or not np.issubdtype(offsets.dtype, np.integer) or offsets[0] != 0
                    or offsets[-1] != len(xyz) or np.any(np.diff(offsets) < 0)
                    or len(labels) != len(ids) or not np.all(labels == "arrival")):
                raise ValueError(f"Invalid archive structure: {path.name}")
            tracks, seen = [], set()
            short = bad = duplicates = 0
            for i, (a, b) in enumerate(zip(offsets[:-1], offsets[1:])):
                p, t = xyz[a:b], times[a:b]
                if len(p) < 30:
                    short += 1
                    continue
                if (not np.isfinite(p).all() or not np.isfinite(t).all()
                        or not np.all(np.diff(t) == 10) or np.any(t % 10)
                        or np.any(t < hour) or np.any(t >= hour + 3600)):
                    bad += 1
                    continue
                icao = identities[(hour, str(ids[i]))]
                if icao in seen:
                    duplicates += 1
                    continue
                seen.add(icao)
                tracks.append((p.astype(np.float32).astype(np.float64), t))
        geometry = [track_geometry(p) for p, _ in tracks]
        median, p05, pairs = pairwise_distances(tracks)
        result = (estimate_complexity(np.asarray([encoder.encode(p)["embedding"] for p, _ in tracks]), config=cfg).to_dict()
                  if tracks else dict(status="unestimable", dimension=None, reason="no_eligible_tracks", r_squared=None, fit_indices=[]))
        rows.append(dict(scene_id=path.stem, source_file=path.name, n_aircraft=len(tracks), n_archive_tracks=len(ids),
                         duplicate_icao=duplicates, excluded_short=short, excluded_bad=bad,
                         D=result["dimension"], D_status=result["status"], D_reason=result["reason"],
                         D_R2=result["r_squared"], D_fit_scales=len(result["fit_indices"]),
                         path_length_2d_median_m=np.median([g[0] for g in geometry]) if geometry else np.nan,
                         turning_angle_median_rad=np.median([g[1] for g in geometry]) if geometry else np.nan,
                         all_pair_time_count=pairs, pairwise_horizontal_distance_median_m=median,
                         pairwise_horizontal_distance_p05_m=p05))
        if ix % 40 == 0:
            print(f"{ix}/{len(paths)} hours", flush=True)
    return pd.DataFrame(rows), dict(input_file_sha256=hashes, mapping_sha256=sha(mapping_path),
                                    checkpoint_sha256=sha(checkpoint), preprocessor_id=encoder.preprocess["preprocessor_id"])


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--hourly", type=Path, help="Rebuild table from a saved hourly_metrics.csv; no model or raw data required")
    ap.add_argument("--data", type=Path, help="External prepared WSSS directory containing hours/ and identity CSV")
    ap.add_argument("--checkpoint", type=Path, help="Original WSSS epoch-60 checkpoint (SHA checked)")
    ap.add_argument("--output", type=Path, required=True, help="New output directory; existing directories are refused")
    ap.add_argument("--limit-scenes", type=int, help="Raw-data smoke test only")
    args = ap.parse_args()
    if args.output.exists():
        ap.error("Output already exists; choose a new directory")
    if args.hourly:
        detail = pd.read_csv(args.hourly)
        provenance = dict(source_hourly_sha256=sha(args.hourly), mode="table-rebuild")
    else:
        if args.data is None or args.checkpoint is None:
            ap.error("Supply --hourly, or both --data and --checkpoint")
        detail, provenance = compute(args.data, args.checkpoint, args.limit_scenes)
        provenance["mode"] = "raw-data"
    args.output.mkdir(parents=True)
    detail.to_csv(args.output / "hourly_metrics.csv", index=False, float_format="%.10g")
    summary = summarize(detail, args.output)
    manifest = dict(experiment="baseline_comparison", complexity_config=CONFIG,
                    python=platform.python_version(), numpy=np.__version__, pandas=pd.__version__,
                    provenance=provenance, **summary)
    manifest["outputs"] = {p.name: sha(p) for p in args.output.iterdir() if p.is_file()}
    (args.output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
