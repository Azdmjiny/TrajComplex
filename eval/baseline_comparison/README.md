# Hourly baseline comparison

Descriptive comparison of WSSS arrival scenes using aircraft count, simultaneous pairwise horizontal distance (median and P05), 2-D path length, cumulative turning angle, and the embedding-cloud descriptor D. This replaces the paper's cross-airport experiment; the existing cross-airport code remains available as a separate legacy evaluation.

## Published result

`published/hourly_metrics.csv` contains 720 hourly scenes. D is estimable in 491; the table uses only these same 491 hours for every indicator. `published/metric_profiles.csv` contains native-unit group summaries and `published/table.tex` is the single paper-ready table. Low/middle/high D tertiles contain 164/163/164 hours. All hours are equally weighted. `published/manifest.json` records grouping, estimator settings and hashes; `published/source_provenance.json` preserves the original run's input/checkpoint hashes.

Rebuild the paper table without raw data or model inference:

```bash
python eval/baseline_comparison/run_experiment.py \
  --hourly eval/baseline_comparison/published/hourly_metrics.csv \
  --output eval/results/baseline_comparison
python -m unittest discover -s eval/baseline_comparison -p 'test_*.py' -v
```

## Definitions

- **Aircraft count:** eligible unique ICAO identities per UTC hour. Arrival fragments must contain at least 30 finite samples at 10-second spacing; coordinates undergo the original float32 round-trip. Identity mapping is checked, and the first eligible fragment per ICAO is retained. The published dataset has no eligible duplicates.
- **Pairwise horizontal distance:** Euclidean ENU XY distances for unordered aircraft pairs observed at exactly the same UTC timestamp. The hourly median and fifth percentile pool all pair-time observations, so longer-overlapping pairs contribute more samples. They measure separation/dispersion, not conflicts or calibrated workload; vertical separation is not used. No overlap gives missing values, not zero.
- **2-D path length:** sum of adjacent horizontal displacements in each observed fragment (no endpoint closure), followed by the median across aircraft in the hour.
- **Cumulative turning angle:** smooth XY with a five-point centered moving average and nearest-edge padding. Sum absolute wrapped heading differences only where both consecutive smoothed segments are at least 100 m long. Do not bridge invalid segments. Holding turns are included. Take the aircraft median within each hour. The sampled window spans 40 seconds between its first and last points. This reduces noise but does not guarantee perfect preservation of every maneuver.
- **D:** frozen original WSSS epoch-60 encoder, sum pooling, no post-pooling normalization; formal correlation-dimension estimator. Minimum scene size 15, 64 radii, C(r) bounds [0.02, 0.30], 8 fit scales, 10 pairs per scale, radius ratio >=2 and R-squared >=0.90. Failed estimates stay missing.

The published hourly file retains historical proximity-rate and total-geometry fields for audit only. They are not part of the main table. All distance and path-length fields are stored in metres; the table converts to km. Turning angles are radians. P05 is computed within an hour; table quartiles are computed across hours.

## Raw-data reproduction

The original prepared arrival archives and identity mapping are external inputs, not distributed here. Supply a directory containing `hours/YYYY-MM-DDTHHZ.npz` and `WSSS_arrival_flight_hours.csv`. NPZ keys: `enu_m` (points,3), `time` (points,), integer `offsets` (tracks+1,), `flight_ids`, `traffic_label` (all arrival). The identity CSV contains airport, hour_utc, flight_id, icao24, traffic_label.

```bash
python eval/baseline_comparison/run_experiment.py \
  --data /path/to/prepared-WSSS \
  --checkpoint /path/to/original-WSSS-epoch60.pt \
  --output eval/results/baseline_comparison_raw
```

Use the original checkpoint with SHA256 `c0d98e6cde14baf99d28b7d336c282eb245f1ce485c248c32a58fd9ccf5358e5`. The currently bundled encoder may differ; the runner refuses to silently substitute it. `--limit-scenes N` is available for smoke tests. Use the repository dependencies. Both modes refuse existing output directories. The raw mode recomputes the primary metrics; the saved-hourly mode reproduces the published table without rerunning inference.

## Interpretation boundaries

This is a descriptive comparison, not a ranking of metric accuracy or a workload validation. Grouping by D makes the D differences automatic, and group-level trends do not establish causality or pairwise sensitivity. The 229 excluded hours may differ systematically. Path length depends on observed duration and route coverage; aircraft median path length does not mechanically rise with aircraft count. These are not STAR-normalized or controller-calibrated metrics. Temporal dependence and preprocessing choices preclude treating the rows as independent validation trials. Original and repackaged run provenance are distinguished in the manifests.
