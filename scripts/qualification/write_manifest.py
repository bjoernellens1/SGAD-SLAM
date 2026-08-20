#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
from pathlib import Path

OCI = re.compile(r"^sha256:[0-9a-f]{64}$")
SHA = re.compile(r"^[0-9a-f]{64}$")
CAPABILITIES = [
    "sgad_fast_gicp_cpu_pcl",
    "open3d_tensor_gpu",
    "open3d_rgbd_odometry_gpu",
    "simple_knn_gpu",
    "sgad_smaller_radius_rasterizer_gpu",
]


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--image", required=True)
    p.add_argument("--digest", required=True)
    p.add_argument("--gpu-arch", required=True)
    p.add_argument("--backend", choices=("rocm", "cuda"), required=True)
    p.add_argument("--backend-version", required=True)
    p.add_argument("--amd-port-audit-sha256")
    p.add_argument("--output", required=True)
    a = p.parse_args()
    if not OCI.fullmatch(a.digest):
        raise SystemExit("--digest must be OCI sha256")
    if a.backend == "rocm":
        if not a.amd_port_audit_sha256 or not SHA.fullmatch(a.amd_port_audit_sha256):
            raise SystemExit("ROCm qualification requires --amd-port-audit-sha256")
    elif a.amd_port_audit_sha256 is not None:
        raise SystemExit("CUDA qualification must not carry an AMD port audit")

    payload = {
        "schema_version": "researchflow-container-qualification/v1",
        "method": "sgad_slam",
        "backend": a.backend,
        "backend_version": a.backend_version,
        "image": a.image,
        "digest": a.digest,
        "gpu_arch": a.gpu_arch,
        "status": "qualified",
        "upstream_revision": "2dca26dcef242edf07c3c361be390d3ca254aa43",
        "capabilities": CAPABILITIES,
        "dependencies": {
            "gaussian_rasterizer_smallerGSradii": {
                "repository": "pengchongH/gaussian_rasterizer_smallerGSradii",
                "revision": "2b2cc38861c01d936ba415364854a3cef321431a",
                "pin_reason": "master head already fixed before audited SGAD release",
            },
            "fast_gicp": {
                "source": "vendored SGAD tree",
                "tree": "edc85a66d4efda406f24b881d18e239333f84bb0",
                "gpu_variant": False,
                "pcl_version": "1.14.*",
            },
            "simple_knn": {
                "source": "vendored SGAD tree",
                "tree": "03a6c64c27a1ab4af10d887b1575b21cd95444b0",
            },
        },
        "github": {
            "repository": os.getenv("GITHUB_REPOSITORY"),
            "sha": os.getenv("GITHUB_SHA"),
            "run_id": os.getenv("GITHUB_RUN_ID"),
        },
    }
    if a.backend == "rocm":
        payload.update(
            {
                "scope": "controlled_mapper_core",
                "base_image": "rocm/pytorch:rocm7.2.4_ubuntu22.04_py3.10_pytorch_release_2.9.1",
                "base_image_digest": "sha256:9c9592175fece788d6c0b86059012f49b568dc95c98c13879dfdf89c30342559",
                "amd_port_audit_sha256": a.amd_port_audit_sha256,
                "moat_revision": "f69bb67d70e7a47af00095dab7029c230a30be73",
            }
        )
        payload["dependencies"]["open3d"] = {
            "repository": "AMD-Ecosystem/Open3D",
            "revision": "50bb2505be991392f7cdfd040802db7bbf6ef2a8",
            "author_version": "0.18.0",
            "portability_version": "0.19.0",
            "scientific_adaptation": True,
        }
    else:
        payload.update(
            {
                "scope": "author_reference_full",
                "base_image": "nvidia/cuda:11.8.0-cudnn8-devel-ubuntu22.04",
                "author_environment": {
                    "python": "3.9.21",
                    "torch": "2.0.0",
                    "torchvision": "0.15.1",
                    "torchaudio": "2.0.1",
                    "cuda": "11.8",
                    "gpu": "RTX 4090",
                    "open3d": "0.18.0",
                    "numpy": "1.26.4",
                    "faiss_gpu": "1.8.0",
                    "pcl": "1.14.*",
                },
            }
        )
        payload["dependencies"].update(
            {
                "open3d": {
                    "package": "open3d==0.18.0",
                    "provenance": "author-requirement",
                },
                "faiss": {
                    "repository": "facebookresearch/faiss",
                    "revision": "v1.8.0",
                    "provenance": "source-built equivalent of author faiss-gpu=1.8.0",
                },
            }
        )

    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    payload["qualification_id"] = hashlib.sha256(raw).hexdigest()
    Path(a.output).write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
