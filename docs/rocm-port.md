# SGAD-SLAM ROCm portability candidate

Pinned scientific parent: `2dca26dcef242edf07c3c361be390d3ca254aa43`.

The controlled mapper image preserves SGAD's two distinct tracking/evidence paths:

- Open3D Tensor RGB-D odometry executes on AMD through
  `AMD-Ecosystem/Open3D@50bb2505be991392f7cdfd040802db7bbf6ef2a8`.
- SGAD's bundled fast_gicp tree `edc85a66d4efda406f24b881d18e239333f84bb0`
  remains a CPU/PCL GICP build. `BUILD_VGICP_CUDA` is OFF by default in the
  bundled CMake project, so no CUDA GICP kernel needs to be replaced for the
  controlled method. PCL is pinned to the author's requested 1.14 series.

GPU mapping dependencies:

- bundled simple-knn tree `03a6c64c27a1ab4af10d887b1575b21cd95444b0`;
- `pengchongH/gaussian_rasterizer_smallerGSradii@2b2cc38861c01d936ba415364854a3cef321431a`.

The SGAD requirements file leaves the rasterizer URL mutable. The pinned SHA above
is the repository master head from March 11, 2025; that head predates the audited
SGAD release by more than a year and is still the current master head, making it
the reproducible resolution of that otherwise-mutable dependency.

The author installation instructions also install `faiss-gpu=1.8.0`, but no FAISS
use is present in the audited SGAD source. The controlled ROCm image therefore does
not introduce AMD FAISS 1.14 merely for environment resemblance. If a paper-mode
CUDA reproduction proves FAISS is dynamically required, the author CUDA capsule
will pin 1.8.0 separately.

AMD Open3D is 0.19.0 while SGAD pins Open3D 0.18.0. ResearchFlow records this as an
explicit controlled/stress portability adaptation; it is not silently pooled with
the author CUDA paper environment until equivalence is qualified.
