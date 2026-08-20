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


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--image", required=True)
    p.add_argument("--digest", required=True)
    p.add_argument("--gpu-arch", required=True)
    p.add_argument("--amd-port-audit-sha256", required=True)
    p.add_argument("--output", required=True)
    a = p.parse_args()
    if not OCI.fullmatch(a.digest):
        raise SystemExit("--digest must be OCI sha256")
    if not SHA.fullmatch(a.amd_port_audit_sha256):
        raise SystemExit("--amd-port-audit-sha256 must be 64 hex")

    payload = {
        "schema_version": "researchflow-container-qualification/v1",
        "method": "sgad_slam",
        "backend": "rocm",
        "backend_version": "7.2.4",
        "image": a.image,
        "digest": a.digest,
        "gpu_arch": a.gpu_arch,
        "status": "qualified",
        "scope": "controlled_mapper_core",
        "base_image_digest": "sha256:9c9592175fece788d6c0b86059012f49b568dc95c98c13879dfdf89c30342559",
        "amd_port_audit_sha256": a.amd_port_audit_sha256,
        "moat_revision": "f69bb67d70e7a47af00095dab7029c230a30be73",
        "upstream_revision": "2dca26dcef242edf07c3c361be390d3ca254aa43",
        "dependencies": {
            "open3d": {
                "repository": "AMD-Ecosystem/Open3D",
                "revision": "50bb2505be991392f7cdfd040802db7bbf6ef2a8",
                "author_version": "0.18.0",
                "portability_version": "0.19.0",
                "scientific_adaptation": True,
            },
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
        "capabilities": [
            "sgad_fast_gicp_cpu_pcl",
            "open3d_tensor_gpu",
            "open3d_rgbd_odometry_gpu",
            "simple_knn_gpu",
            "sgad_smaller_radius_rasterizer_gpu",
        ],
        "github": {
            "repository": os.getenv("GITHUB_REPOSITORY"),
            "sha": os.getenv("GITHUB_SHA"),
            "run_id": os.getenv("GITHUB_RUN_ID"),
        },
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    payload["qualification_id"] = hashlib.sha256(raw).hexdigest()
    Path(a.output).write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
