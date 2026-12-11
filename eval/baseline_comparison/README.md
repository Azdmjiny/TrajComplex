# Hourly baseline comparison

Descriptive comparison of WSSS arrival scenes using aircraft count, simultaneous pairwise horizontal distance (median and P05), 2-D path length, cumulative turning angle, and the embedding-cloud descriptor D. This is the paper's fourth experiment.

This directory contains code and documentation only. Raw data, model checkpoints and generated results are not distributed with this experiment.

## Run the experiment

Supply an external directory containing `hours/YYYY-MM-DDTHHZ.npz` and `WSSS_arrival_flight_hours.csv`. NPZ keys: `enu_m` (points,3), `time` (points,), integer `offsets` (tracks+1,), `flight_ids`, `traffic_label` (all arrival). The identity CSV contains airport, hour_utc, flight_id, icao24, traffic_label.

```bash
python eval/baseline_comparison/run_experiment.py \
  --data /path/to/prepared-WSSS \
  --checkpoint /path/to/original-WSSS-epoch60.pt \
  --output eval/results/baseline_comparison
```

Use the bundled `Encoder/encoder/encoder.pt` (SHA256 `8662569e0b976c0686df8bcee8ef2c2cbd0cfaf4fa446c61f6e675526b626a3f`). The original epoch-60 file (`c0d98e6cde14baf99d28b7d336c282eb245f1ce485c248c32a58fd9ccf5358e5`) is also accepted; both contain the same tensors, and the bundled file only corrects the selection metadata. `--limit-scenes N` is available for smoke tests. Install the repository dependencies first. Output directories must not already exist.

The runner writes `hourly_metrics.csv`, `metric_profiles.csv`, `table.tex` and `manifest.json`. The table divides common-valid hours into low/middle/high D tertiles and reports median [Q1, Q3], with equal weight per hour. Generated results belong under the Git-ignored `eval/results/` directory.

To rebuild a table from your own saved hourly results without running inference:

```bash
python eval/baseline_comparison/run_experiment.py \
  --hourly /path/to/hourly_metrics.csv \
  --output eval/results/baseline_comparison_table
```

## Definitions

- **Aircraft count:** eligible unique ICAO identities per UTC hour. Arrival fragments must contain at least 30 finite samples at 10-second spacing; coordinates undergo the original float32 round-trip. Identity mapping is checked, and the first eligible fragment per ICAO is retained.
- **Pairwise horizontal distance:** Euclidean ENU XY distances for unordered aircraft pairs observed at exactly the same UTC timestamp. The hourly median and fifth percentile pool all pair-time observations, so longer-overlapping pairs contribute more samples. They measure separation/dispersion, not conflicts or calibrated workload; vertical separation is not used. No overlap gives missing values, not zero.
- **2-D path length:** sum of adjacent horizontal displacements in each observed fragment (no endpoint closure), followed by the median across aircraft in the hour.
- **Cumulative turning angle:** smooth XY with a five-point centered moving average and nearest-edge padding. Sum absolute wrapped heading differences only where both consecutive smoothed segments are at least 100 m long. Do not bridge invalid segments. Holding turns are included. Take the aircraft median within each hour. The sampled window spans 40 seconds between its first and last points. This reduces noise but does not guarantee perfect preservation of every maneuver.
- **D:** frozen original WSSS epoch-60 encoder, sum pooling, no post-pooling normalization; formal correlation-dimension estimator. Minimum scene size 15, 64 radii, C(r) bounds [0.02, 0.30], 8 fit scales, 10 pairs per scale, radius ratio >=2 and R-squared >=0.90. Failed estimates stay missing.

Distance and path-length fields are stored in metres; the table converts to km. Turning angles are radians. P05 is computed within an hour; table quartiles are computed across hours.

## Interpretation boundaries

This is a descriptive comparison, not a ranking of metric accuracy or a workload validation. Grouping by D makes the D differences automatic, and group-level trends do not establish causality or pairwise sensitivity. Excluded hours may differ systematically. Path length depends on observed duration and route coverage; aircraft median path length does not mechanically rise with aircraft count. These are not STAR-normalized or controller-calibrated metrics. Temporal dependence and preprocessing choices preclude treating the rows as independent validation trials.
