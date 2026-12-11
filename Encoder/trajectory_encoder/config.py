"""Single definition of the trajectory-encoder model settings.

The bundled checkpoint, ``Encoder/encoder/config.json``, frozen inference
(``FrozenEncoder``), delivery verification, and the evaluation training code
all read the model configuration through this module. Keeping one definition
here stops the encoder bundle and ``eval/`` from drifting apart.
"""
from __future__ import annotations

ARCHITECTURE_KEYS = ("input_dim", "model_dim", "ffn_dim", "heads", "layers")
TRAINING_KEYS = ("dropout", "mask_probability")

# The settings recorded in Encoder/encoder/config.json and in the bundled
# epoch-60 checkpoint. dropout and mask_probability are training-only and are
# ignored by frozen inference.
TRAINED_MODEL = {
    "input_dim": 9,
    "model_dim": 256,
    "ffn_dim": 512,
    "heads": 4,
    "layers": 4,
    "dropout": 0.35,
    "mask_probability": 0.10,
}


def model_settings(settings):
    """Validate and return the model settings stored in checkpoint metadata."""
    if not isinstance(settings, dict) or not isinstance(settings.get("model"), dict):
        raise ValueError("checkpoint settings must contain a 'model' object")
    model = settings["model"]
    unknown = set(model) - set(ARCHITECTURE_KEYS) - set(TRAINING_KEYS)
    if unknown:
        raise ValueError(f"unknown model settings: {sorted(unknown)}")
    missing = [key for key in ARCHITECTURE_KEYS if key not in model]
    if missing:
        raise ValueError(f"missing model settings: {missing}")
    result = {}
    for key in ARCHITECTURE_KEYS:
        value = model[key]
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise ValueError(f"model setting {key} must be a positive integer")
        result[key] = int(value)
    for key in TRAINING_KEYS:
        if key not in model:
            continue
        value = model[key]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 1:
            raise ValueError(f"model setting {key} must be in [0, 1]")
        result[key] = float(value)
    if result["model_dim"] % result["heads"]:
        raise ValueError("model_dim must be divisible by heads")
    return result


def architecture(settings):
    """Return only the inference-time architecture settings."""
    values = model_settings(settings)
    return {key: values[key] for key in ARCHITECTURE_KEYS}
