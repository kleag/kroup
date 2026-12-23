"""Make src/kroup/audio/beat_this.onnx, the model that finds the beats.

It is the small model of Beat This! (https://github.com/CPJKU/beat_this, MIT).
Only needed to change the model. In an environment of its own, because of PyTorch:

    pip install beat-this onnx onnxscript onnxruntime torch torchaudio
    python tools/export_beat_model.py
"""

from pathlib import Path

import numpy as np
import onnxruntime
import torch
from beat_this.inference import load_model

CHECKPOINT = "small0"
FRAMES, BANDS = 1500, 128  # the length the model was trained with
OUTPUT = Path(__file__).parents[1] / "src/kroup/audio/beat_this.onnx"


class Stacked(torch.nn.Module):
    """Returns the beats and the first beats of bars as a single (2, frames) array."""

    def __init__(self, model):
        super().__init__()
        self.model = model

    def forward(self, spectrogram):
        found = self.model(spectrogram[None])
        return torch.cat([found["beat"], found["downbeat"]])


def main():
    model = Stacked(load_model(CHECKPOINT)).eval()
    example = torch.rand(FRAMES, BANDS) * 5
    torch.onnx.export(model, (example,), str(OUTPUT), input_names=["spectrogram"],
                      output_names=["logits"], dynamo=False, opset_version=17)
    other = torch.rand(FRAMES, BANDS) * 5
    with torch.inference_mode():
        expected = model(other).numpy()
    session = onnxruntime.InferenceSession(str(OUTPUT), providers=["CPUExecutionProvider"])
    found, = session.run(None, {"spectrogram": other.numpy()})
    print(f"{OUTPUT}: {OUTPUT.stat().st_size / 1e6:.1f} MB, "
          f"largest difference with PyTorch: {np.abs(found - expected).max():.1e}")


if __name__ == "__main__":
    main()
