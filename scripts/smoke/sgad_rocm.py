#!/usr/bin/env python3
"""Qualify SGAD's CUDA or ROCm mapping capsule on a real GPU."""
from __future__ import annotations

import json
import os

import numpy as np
import open3d as o3d
import pygicp
import torch
from gaussian_rasterizer import GaussianRasterizationSettings, GaussianRasterizer
from simple_knn._C import distCUDA2

backend = os.environ.get("EXPECT_BACKEND", "").strip().lower()
assert backend in {"rocm", "cuda"}, "EXPECT_BACKEND must be rocm or cuda"
assert torch.cuda.is_available(), "torch GPU backend unavailable"
if backend == "rocm":
    assert torch.version.hip, "ROCm image must expose torch.version.hip"
else:
    assert torch.version.hip is None, "CUDA image unexpectedly exposes HIP"
device = torch.device("cuda:0")

# 1. Preserve SGAD's native GICP evidence path. This is intentionally CPU/PCL,
# matching the default bundled fast_gicp build rather than introducing a GPU
# VGICP implementation on either backend.
target = np.array(
    [
        [0.0, 0.0, 0.0], [0.2, 0.0, 0.0], [0.0, 0.2, 0.0], [0.0, 0.0, 0.2],
        [0.2, 0.2, 0.0], [0.2, 0.0, 0.2], [0.0, 0.2, 0.2], [0.2, 0.2, 0.2],
        [0.1, 0.05, 0.15], [0.04, 0.16, 0.08], [0.17, 0.12, 0.03], [0.06, 0.11, 0.19],
    ],
    dtype=np.float64,
)
source = target + np.array([0.01, -0.005, 0.008], dtype=np.float64)
transform = pygicp.align_points(
    target,
    source,
    method="GICP",
    k_correspondences=5,
    max_correspondence_distance=1.0,
    num_threads=1,
)
assert transform.shape == (4, 4) and np.isfinite(transform).all()

# 2. Exact Open3D Tensor/RGB-D odometry surface used by SGAD VisualOdometer.
assert o3d.core.cuda.is_available(), "Open3D GPU backend unavailable"
o3d_device = o3d.core.Device("CUDA:0")
x = o3d.core.Tensor([[1.0, 2.0], [3.0, 4.0]], o3d.core.Dtype.Float32, o3d_device)
assert abs(float((x * 2.0 + 1.0).sum().cpu().numpy()) - 24.0) < 1e-5
h = w = 32
rgb_np = np.zeros((h, w, 3), dtype=np.float32)
rgb_np[..., 0] = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :]
rgb_np[..., 1] = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
depth_np = np.full((h, w), 1.5, dtype=np.float32)
rgbd = o3d.t.geometry.RGBDImage(
    o3d.t.geometry.Image(rgb_np).to(o3d_device),
    o3d.t.geometry.Image(depth_np).to(o3d_device),
)
intrinsics = o3d.core.Tensor(
    [[40.0, 0.0, 15.5], [0.0, 40.0, 15.5], [0.0, 0.0, 1.0]],
    o3d.core.Dtype.Float64,
)
criteria = [o3d.t.pipelines.odometry.OdometryConvergenceCriteria(5) for _ in range(3)]
odom = o3d.t.pipelines.odometry.rgbd_odometry_multi_scale(
    rgbd,
    rgbd.clone(),
    intrinsics,
    o3d.core.Tensor(np.eye(4)),
    1.0,
    10.0,
    criteria,
    o3d.t.pipelines.odometry.Method.Hybrid,
)
assert np.isfinite(odom.transformation.cpu().numpy()).all()

# 3. SGAD's exact vendored simple-knn tree executes on the GPU backend.
pts = torch.tensor(target[:8], dtype=torch.float32, device=device)
d2 = distCUDA2(pts)
assert d2.is_cuda and torch.isfinite(d2).all()

# 4. SGAD-specific smaller-radius Gaussian rasterizer forward/backward.
settings = GaussianRasterizationSettings(
    image_height=16,
    image_width=16,
    tanfovx=1.0,
    tanfovy=1.0,
    bg=torch.zeros(3, device=device),
    scale_modifier=1.0,
    viewmatrix=torch.eye(4, device=device),
    projmatrix=torch.eye(4, device=device),
    sh_degree=0,
    campos=torch.zeros(3, device=device),
    prefiltered=False,
    debug=False,
)
rasterizer = GaussianRasterizer(settings)
means3d = torch.tensor([[0.0, 0.0, 1.0]], device=device, requires_grad=True)
means2d = torch.zeros((1, 3), device=device, requires_grad=True)
opacities = torch.tensor([[0.8]], device=device, requires_grad=True)
colors = torch.tensor([[0.25, 0.5, 0.75]], device=device, requires_grad=True)
scales = torch.tensor([[0.05, 0.05, 0.05]], device=device, requires_grad=True)
rotations = torch.tensor([[1.0, 0.0, 0.0, 0.0]], device=device, requires_grad=True)
outputs = rasterizer(
    means3D=means3d,
    means2D=means2d,
    opacities=opacities,
    colors_precomp=colors,
    scales=scales,
    rotations=rotations,
)
assert len(outputs) == 4
assert all(torch.isfinite(t).all() for t in outputs if isinstance(t, torch.Tensor) and t.is_floating_point())
(outputs[0].sum() + outputs[1].sum() * 1e-3 + outputs[2].sum() * 1e-3).backward()
assert means3d.grad is not None and torch.isfinite(means3d.grad).all()

print(json.dumps({
    "backend": backend,
    "hip": torch.version.hip,
    "cuda": torch.version.cuda,
    "torch": torch.__version__,
    "torch_device": torch.cuda.get_device_name(0),
    "open3d_version": o3d.__version__,
    "gicp_translation_norm": float(np.linalg.norm(transform[:3, 3])),
    "capabilities": [
        "sgad_fast_gicp_cpu_pcl",
        "open3d_tensor_gpu",
        "open3d_rgbd_odometry_gpu",
        "simple_knn_gpu",
        "sgad_smaller_radius_rasterizer_gpu",
    ],
}, sort_keys=True))
