"""Verify the isolated PyTorch CUDA and Mitsuba runtime for the NIV lab."""

from __future__ import annotations

import sys

import mitsuba as mi
import numpy as np
import torch


def main() -> int:
    if not torch.cuda.is_available():
        raise RuntimeError("PyTorch CUDA is unavailable")

    device = torch.cuda.current_device()
    sample = torch.ones((32, 32), device="cuda", dtype=torch.float32)
    torch.cuda.synchronize(device)

    mi.set_variant("cuda_ad_rgb")
    scene_dict = mi.cornell_box()
    scene_dict["sensor"]["film"]["width"] = 32
    scene_dict["sensor"]["film"]["height"] = 32
    scene = mi.load_dict(scene_dict)
    image = mi.render(scene, spp=4, seed=20261204)

    if tuple(image.shape[:2]) != (32, 32):
        raise RuntimeError(f"Unexpected Mitsuba output shape: {image.shape}")
    if not np.isfinite(np.asarray(image)).all():
        raise RuntimeError("Mitsuba render contains non-finite values")

    print(f"python={sys.version.split()[0]}")
    print(f"torch={torch.__version__}; torch_cuda={torch.version.cuda}")
    print(f"torch_device={torch.cuda.get_device_name(device)}")
    print(f"torch_probe_sum={sample.sum().item():.0f}")
    print(f"mitsuba={mi.__version__}; variant={mi.variant()}")
    print(f"mitsuba_render_shape={tuple(image.shape)}; spp=4")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
