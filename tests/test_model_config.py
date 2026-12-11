"""Guard the single trajectory-encoder model configuration.

Run from the repository root:

    python -m unittest tests.test_model_config

The bundle configuration, the evaluation training configuration, and the
bundled checkpoint must stay identical, and the frozen inference model must
remain numerically equivalent to the training model in evaluation mode.
"""
import hashlib
import json
import unittest
from pathlib import Path

import torch

from Encoder.trajectory_encoder.config import (
    ARCHITECTURE_KEYS, TRAINED_MODEL, architecture, model_settings,
)
from Encoder.trajectory_encoder.model import TrajectoryEncoder as InferenceEncoder
from eval._training import MODEL as TRAINING_MODEL
from eval._training_model import TrajectoryEncoder as TrainingEncoder

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "Encoder" / "encoder"


def read_config():
    return json.loads((BUNDLE / "config.json").read_text(encoding="utf-8-sig"))


def read_checkpoint():
    return torch.load(BUNDLE / "encoder.pt", map_location="cpu", weights_only=True)


class ModelConfigTest(unittest.TestCase):
    def test_bundle_config_is_canonical(self):
        self.assertEqual(sorted(TRAINED_MODEL),
                         sorted((*ARCHITECTURE_KEYS, "dropout", "mask_probability")))
        self.assertEqual(read_config()["model"], TRAINED_MODEL)

    def test_eval_training_config_matches_bundle(self):
        self.assertEqual(TRAINING_MODEL, read_config()["model"])

    def test_checkpoint_settings_match_bundle(self):
        self.assertEqual(model_settings(read_checkpoint()["settings"]), read_config()["model"])

    def test_architecture_rejects_incomplete_or_unknown_settings(self):
        with self.assertRaises(ValueError):
            architecture({"model": {"input_dim": 9}})
        with self.assertRaises(ValueError):
            architecture({"model": {**TRAINED_MODEL, "bogus": 1}})
        self.assertEqual(architecture({"model": TRAINED_MODEL}),
                         {key: TRAINED_MODEL[key] for key in ARCHITECTURE_KEYS})

    def test_model_architecture_must_be_supplied(self):
        # The classes must not carry hidden defaults that disagree with the bundle.
        with self.assertRaises(TypeError):
            InferenceEncoder(16)
        with self.assertRaises(TypeError):
            TrainingEncoder(16, input_dim=9, model_dim=256, ffn_dim=512, heads=4, layers=4)

    def test_checkpoint_hash_matches_config(self):
        digest = hashlib.sha256((BUNDLE / "encoder.pt").read_bytes()).hexdigest()
        self.assertEqual(read_config()["checkpoint_sha256"], digest)

    def test_frozen_encoder_exposes_checkpoint_epoch(self):
        from Encoder.trajectory_encoder.inference import FrozenEncoder
        encoder = FrozenEncoder(BUNDLE / "encoder.pt")
        self.assertEqual(encoder.epoch, 60)

    def test_models_agree_in_eval_mode(self):
        state = read_checkpoint()
        settings = model_settings(state["settings"])
        inference = InferenceEncoder(16, **architecture(state["settings"])).eval()
        training = TrainingEncoder(16, **settings).eval()
        training.load_state_dict(inference.state_dict(), strict=True)
        generator = torch.Generator().manual_seed(43)
        x = torch.rand(3, 32, settings["input_dim"], generator=generator)
        valid = torch.ones(3, 32, dtype=torch.bool)
        valid[0, 20:] = False
        with torch.inference_mode():
            expected = inference(x, valid)
            actual = training(x, valid)
        self.assertTrue(torch.equal(expected, actual))


if __name__ == "__main__":
    unittest.main()
