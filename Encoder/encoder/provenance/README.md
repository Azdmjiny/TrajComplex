# Checkpoint selection provenance

These files record how the bundled epoch-60 checkpoint was selected. They are
publication copies of the original training and selection records; local
absolute paths and one internal run-control field were removed as noted below.

| File | Purpose |
|---|---|
| `protocol.json` | Pre-declared probe-R² selection protocol for epochs 30, 60, and 90. |
| `selection.json` | Validation scores for the three checkpoints and the resulting choice (epoch 60). |
| `training-provenance.json` | Training/replay record, including data and code hashes and the original run environment. |

`selection.json` records `protocol_sha256 = 9761aac…85720`, which matches the
included `protocol.json`.

## Publication edits

- `protocol.json`: removed an internal run-control flag for the original
  experiment. It does not affect the selection rule or scores.
- `training-provenance.json`: local absolute paths replaced with
  `<workspace>/...`; the referenced files and hashes are unchanged.
- `selection.json`: `protocol_sha256` updated to the hash of the edited
  `protocol.json`. Scores and the chosen epoch are unchanged.

## Checkpoint hash note

The provenance files record the original epoch-60 file hash
`c0d98e6cde14baf99d28b7d336c282eb245f1ce485c248c32a58fd9ccf5358e5`
(`comparison_checkpoints["60"]` in `training-provenance.json`). The shipped
`encoder/encoder.pt` is
`8662569e0b976c0686df8bcee8ef2c2cbd0cfaf4fa446c61f6e675526b626a3f`: the same
tensors re-saved with `settings.checkpoint_selection` corrected to describe the
epoch-60 export. Tensor values are bit-identical; only that metadata string
changed.

`training-provenance.json` keeps the training runner's original
`settings.checkpoint_selection` value (`fixed epoch90; not selected by loss`).
That value describes the fixed 90-epoch training schedule; the final epoch-60
choice is documented by `selection.json`.
