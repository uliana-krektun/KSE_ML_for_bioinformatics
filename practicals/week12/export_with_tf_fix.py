#!/usr/bin/env python3
"""Run the week 7 ESP32 exporter with one compatibility fix for TensorFlow >= 2.22.

The provided ``week7/export_yolo11n_esp32.py`` builds the split-output SavedModel
from a ``tf.Module`` that stores only the *signature* of the loaded Ultralytics
SavedModel::

    class SplitDetectionModule(tf.Module):
        def __init__(self):
            self._signature = signature     # the variables stay untracked

Since TensorFlow 2.22 the saver refuses this with

    AssertionError: Tried to export a function which references an 'untracked'
    resource

because the convolution kernels captured by that signature belong to the loaded
object, which the module never references. Keeping the loaded SavedModel as an
attribute of the module makes those variables tracked again; nothing else about
the exported graph changes.

This wrapper imports the original script, replaces that single function with the
fixed version, and runs its ``main()``, so every other step - FP16 conversion,
representative INT8 calibration, strict INT8 checks, the C header - is the
instructor's code unchanged.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import tensorflow as tf

WEEK12_DIR = Path(__file__).resolve().parent
EXPORTER_PATH = WEEK12_DIR.parent / "week7" / "export_yolo11n_esp32.py"

specification = importlib.util.spec_from_file_location("export_yolo11n_esp32", EXPORTER_PATH)
exporter = importlib.util.module_from_spec(specification)
sys.modules["export_yolo11n_esp32"] = exporter
specification.loader.exec_module(exporter)


def split_detection_saved_model(saved_model_dir: Path, output_dir: Path) -> Path:
    """Same as the original, but the module keeps the loaded object alive."""
    loaded = tf.saved_model.load(str(saved_model_dir))
    signature = loaded.signatures.get("serving_default")
    if signature is None:
        signature = next(iter(loaded.signatures.values()))

    input_specs = signature.structured_input_signature[1]
    if len(input_specs) != 1:
        raise ValueError(f"Expected one model input, found: {list(input_specs)}")
    input_name, input_spec = next(iter(input_specs.items()))

    class SplitDetectionModule(tf.Module):
        def __init__(self) -> None:
            super().__init__()
            self._loaded = loaded          # <-- the fix: keeps the variables tracked
            self._signature = signature

        @tf.function(input_signature=[input_spec])
        def serve(self, images):
            result = self._signature(**{input_name: images})
            raw = next(iter(result.values()))
            if raw.shape.rank != 3:
                raise ValueError(f"Expected rank-3 YOLO output, found {raw.shape}")

            if raw.shape[1] == 5:
                boxes = raw[:, 0:4, :]
                scores = raw[:, 4:5, :]
            elif raw.shape[2] == 5:
                boxes = raw[:, :, 0:4]
                scores = raw[:, :, 4:5]
            else:
                raise ValueError(f"Expected five YOLO channels, found {raw.shape}")
            scores = scores * exporter.SCORE_OUTPUT_SCALE
            return {"boxes": tf.identity(boxes), "scores_x255": tf.identity(scores)}

    split_dir = output_dir / "split_saved_model"
    module = SplitDetectionModule()
    tf.saved_model.save(module, str(split_dir), signatures={"serving_default": module.serve})
    return split_dir


exporter.split_detection_saved_model = split_detection_saved_model

if __name__ == "__main__":
    print(f"Using exporter: {EXPORTER_PATH}")
    print(f"TensorFlow {tf.__version__} with the tracked-resource fix applied.")
    exporter.main()
