# Encoder checkpoint files

| File | Purpose |
|---|---|
| `encoder.pt` | Frozen WSSS trajectory encoder, selected at epoch 60 |
| `config.json` | Model settings, preprocessing identity, and checkpoint provenance |
| `example_input_output.npz` | ENU trajectory and its expected pooled vector for delivery verification |
| `provenance/` | Selection protocol, per-epoch probe scores, and training provenance |
| `ATSCC.txt` | License for the retained reference-code components |

Checkpoint SHA-256: `8662569e0b976c0686df8bcee8ef2c2cbd0cfaf4fa446c61f6e675526b626a3f`.

Run `python Encoder/verify_delivery.py` from the repository root to check the checkpoint hash, preprocessing ID, frozen inference mode, and saved example output.
