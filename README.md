# DSH Optical Design v0.1.0

A native DSH tool bundle + local browser optical workbench. Uses DSH's existing agent, not LensDesigner. Python optical engines are replaceable, and the design library is persistent. All UI and Agent operations share the same local SQLite data. This is an engineering prototype, not a validated replacement for CODE V.

## 1. Install (Windows PowerShell)

Extract the ZIP and enter its `dsh-optical-design` directory. Use Python 3.11 or 3.12 and a DSH build with the `defineTool` API (current published DSH authoring contract; the actual DSH runtime was not available for testing in the authoring environment). A packaged `.tgz` is supplied separately for local installation. Use an absolute path because DSH forwards package operations to its profile directory.

```powershell
cd D:\projects\dsh-optical-design
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:DSH_OPTICAL_PYTHON = (Resolve-Path .\.venv\Scripts\python.exe).Path
# Optional: set a permanent project library path
$env:DSH_OPTICAL_DB = 'D:\optical-library\library.sqlite3'
# Build local npm archive, no bundler required
npm pack
$pkg = (Resolve-Path .\dsh-optical-design-0.1.0.tgz).Path
dsh plugin --profile web add "$pkg"
dsh --profile web --dump-config
dsh --profile web web
```

Alternatively use the separately delivered `.tgz` in the same `dsh plugin --profile web add` command, without `npm pack`. If your CLI normally starts the Web UI using `dsh web`, use that command after mounting into the `web` profile. For linked development use `dsh plugin --profile web add "link:D:/projects/dsh-optical-design"`; install a matching `@deepseek-ai/dsh-tools` devDependency if your DSH resolver does not resolve the host peer. The package is a standard DSH bundle, not a Codex plugin or a plugin-registry index.

For Linux/macOS use `python3 -m venv .venv`, `.venv/bin/python -m pip install -r requirements.txt`, `export DSH_OPTICAL_PYTHON="$PWD/.venv/bin/python"`, then `npm pack` and `dsh plugin --profile web add "$PWD/dsh-optical-design-0.1.0.tgz"`. To use CUDA, install the PyTorch build appropriate for your local NVIDIA driver in the same Python environment. CUDA is opt-in; no silent CPU fallback. Environment variables must be present in the DSH host process (restart DSH from that terminal).

In DSH ask: **“调用 optical_info，然后调用 optical_workbench 打开镜头设计工作台。”** The service starts on the first call and prints/returns a local URL. Open the URL in your browser. The `#token` authorizes the local service; do not share it or expose the service on a network. If the host is remote, use an approved local tunnel and preserve the local Host header; this release is intended for same-machine use only. The UI is a separate browser page, not a native DSH conversation slot yet. `optical_workbench` returns the link rather than opening a browser automatically.

### Standalone development mode (no DSH or Optiland needed for paraxial diagnostics)

```powershell
python engine/service.py --db ./dev-library.sqlite3
```

Open the `Workbench: http://127.0.0.1:…/#token=…` printed in the terminal. Select **Paraxial diagnostic → First order** and click Run. The default backend is Optiland; if it is not installed the UI reports that explicitly. Standalone service and DSH service may use the same SQLite path, but the services have separate compute locks; use one service for GPU work.

## 2. What is implemented

- DSH bundle manifest, native tool registry integration (`ctx.tools.register(defineTool(...))`), Python child service and persistent HTTP bridge.
- `OpticalBackend` interface and registry: Optiland NumPy CPU / optional PyTorch CUDA; independent dependency-free paraxial diagnostic. Optiland adapter builds 14 even-aspheric surfaces, material dispersion via `AbbeMaterial`, physical apertures, field angles, fixed sensor plane. First-order, real-ray RMS spot and monochromatic sampled diffraction MTF API paths.
- SQLite append-only library: design IDs, parent branches, SHA-256 prescription hash, timestamp, source/tag, success/failure runs, settings, metrics, experimental lessons linked to runs. Candidate retrieval by normalized paraxial features. Every operation preserves the parent; no deletion or overwrite tool. JSON import/export in UI. The full IR editor imports a separate record (with original ID in its tag); table changes create a parent-linked branch.
- Workbench: actual sag cross-section (not ray trace), editable surface table, 14 surface selections, CPU/CUDA control, pupil grid, wavelength and pixel pitch, first-order/spot/MTF, bounded optimization, history, experimental notes, MTF/convergence chart. Every library row shows a compact target-gap summary from its latest target-frequency MTF run; selecting a design updates the existing target cards with its current values, deltas and pass/fail state. Bounds that the target actually specifies (MTF minimums, TTL upper bound, configuration match) are marked pass/fail; nominal targets are labelled as such. An MTF analysis at the target pixel pitch populates or refreshes the gap. No fake MTF or ray paths.
- Optimizers: (a) deterministic bounded coordinate search baseline with evaluation budget, geometry rejection, fixed target and normalized merit; (b) **multi-start AD** (default `auto` for Optiland when PyTorch is installed): many initial designs are optimized together with Adam on a compact batched differentiable even-asphere tracer (spot, sampled MTF, and first-order merits, with implicit intersection gradients, apertures and invalid-ray penalties), then candidate metrics are re-evaluated with the normal Optiland analyze path. Start count (`starts`, default 8), steps (`steps`, default 60) and `method` (`auto`/`coordinate`/`ad_multistart`) are exposed in the UI and DSH tool. Backend selection in Optiland remains process-global, so service computations are serialized by a lock. The Python service persists imports and database across calls.

## 3. Example target and initial prescription

`examples/7p-target.json` contains the user's exact requested 7P, EFL 5.52 mm, F/1.85, IH 5.16 mm, FOV 85 deg, TTL 7.0 mm, MTF >0.83 at 0F, >0.79 at 0.3F, >0.72 at 0.5F and >0.66 at 0.8F @ Ny/4. The original synthetic prescription was a paraxial fit, not a full-field design. `examples/7p-seed.json` is that synthetic air-spaced 7P seed (d-line 587.56 nm), conic = -1, generic nd/Vd materials. It has EFL 5.5000000065 mm, F/1.8500000022, TTL 7.0 mm, sampled minimum common-aperture separation 0.055 mm, paraxial focus offset approximately 0. No MTF or real IH has been validated. `examples/7p-us11635587b2-ex1-seed.json` is a patent-derived candidate (US11635587B2 Example 1, uniformly scaled to f=5.52 mm); the patent does not publish clear apertures and its stop/filter conventions differ from this IR, so the candidate is only a starting point and is not validated at full field. A closer Largan candidate from EP4148478B1 Embodiment 2 is `examples/7p-ep4148478b1-emb2-seed.json`; it is also scaled to the target and has the same caveat (multiple stops, unpublished lens clear apertures, no full-field validation). The sensor size and FOV in the IR are configuration values, not measured achieved coverage. No IRCF or sensor cover glass modeled yet.

Ny/4 = 125 / pixel_pitch_um lp/mm. The target records pixel pitch 1.0 µm (50 MP 1/1.56-inch 1.0 µm sensor class, e.g. Sony IMX890 in OPPO Find N2 Flip) and reference design wavelengths F/d/C = 486/588/656 nm (d-line reference), based on the cited sensor and patent sources; spectral weights are not supplied. The Optiland analysis is still monochromatic and uses the wavelength in settings (UI default 550 nm), not a polychromatic combination. The Optiland backend now defaults to `robust` ray aiming (settings key `ray_aiming`: `robust`, `paraxial`, or `iterative`); the former paraxial default gives substantially wrong off-axis spots for steep-field patent seeds. Fields use normalized object angle and TTL as an upper bound provisionally. Acceptance tolerances, CRA, RI, manufacturing limits and spectral weights need user confirmation. No result is certified as passing. The diagnostic backend always uses material nd at d-line; its notes state this even when UI wavelength differs.

IR convention: +z toward image; curvature c = 1/R; after-surface axial thickness; material after surface; first refracting surface is the stop, aperture EPD in mm; image is immediately after final thickness. Even asphere uses `asphere:[A4,A6,...]` in physical mm coordinates, currently A4–A30 (up to 14 coefficients); adapter prepends A2=0. Generic Abbe material is an approximate dispersion model, not a vendor-qualified plastic. Centered rotationally symmetric air-spaced lenses only in v0.1; 2–60 surfaces. The target and example require 7P; other IR counts can be stored and retrieved, but the default objective is 7P and not a general user-defined merit editor.

## 4. Agent tools

| Tool | Description |
|---|---|
| optical_info | target and backend availability |
| optical_workbench | local UI URL |
| optical_list / optical_search | list/search library; similarity is not MTF quality; rows include a target-gap summary from the latest target-frequency MTF run |
| optical_get | inspect complete prescription |
| optical_import | append new IR |
| optical_branch | patch surface variables on a child |
| optical_geometry | sampled separation and TTL |
| optical_analyze | persistent first_order / spot / mtf run |
| optical_optimize | coordinate search or multi-start batched AD (method/starts/steps), result branch and history |
| optical_runs | analyses and errors |
| optical_record_lesson / optical_lessons | evidence-linked, unreviewed notes |

Example inputs (using Native tool calls or DSH PTC):

```json
{"id":"7p-seed","backend":"paraxial","mode":"first_order"}
```

```json
{"id":"7p-seed","backend":"optiland","mode":"mtf","settings_json":"{\"device\":\"cpu\",\"pixel_pitch_um\":1,\"wavelength_um\":0.55,\"pupil_grid\":32,\"curve\":true}"}
```

```json
{"id":"7p-seed","backend":"paraxial","mode":"first_order","variables_json":"[{\"surface\":1,\"parameter\":\"curvature\",\"min\":0.1,\"max\":0.35}]","budget":24}
```

Read `skills/optical-design/SKILL.md` in the Agent or install it using your DSH version's normal Skill mechanism. It is included for manual mounting, not automatically installed into DSH's skill registry. Tool descriptions are enough to call the functions without it. Never modify original target to make a candidate look successful. `optical_record_lesson` creates an unreviewed observation; no automatic unvalidated Skill promotion.

## 5. Extend backend

Implement `OpticalBackend.analyze(lens, settings, mode)` and register a backend instance in `engine/backends.py::BACKENDS` plus its availability entry. Keep consistent metrics/units, error semantics, qualification, surface convention and sampling. The store, DSH tool adapter and optimization do not use Optiland objects. For a new backend add its capability/device entry to UI (currently two explicit choices) or convert UI selection to dynamic capabilities. Test identical IR against both engines, then compare spot, OPD, MTF convergence and gradients.

```
DSH agent -> lib/index.js -> lib/bridge.js -> engine/service.py
                                                   |-> store.py (SQLite)
Browser workbench -> local authenticated HTTP -----|
                                                   |-> optimize.py
                                                   |-> backends.py -> Optiland / paraxial
```

## 6. Test status / local acceptance checklist

Tests executed in authoring container:

```sh
python tests/test_core.py              # 5 passed
python tests/test_gaps.py              # target-gap rows and pass/fail rules
python tests/test_ad.py                # optional: Optiland + PyTorch (CPU is enough)
node --test tests/bridge.test.mjs      # 1 passed
python tests/test_dom.py               # passed, real UI JS and real Python App; HTTP mocked
node --check lib/index.js
node --check ui/app.js
```

HTTP authentication, service spawn, persistence and dispatch were tested in the Node bridge integration test. Full browser navigation to localhost was blocked by the container browser's administrator policy. Offline DOM test therefore used a test-only binding for transport, not a live browser HTTP connection; screenshot shows actual UI with actual paraxial values. Optiland and DSH were not installed in the offline authoring environment, so Optiland API integration, CUDA performance and DSH mounting are **not yet verified**. The adapter targets published 0.6.x API docs; if an installed version is incompatible, inspect error logs and pin a compatible version.

Run these on your real machine after installation:

```sh
python tests/test_browser.py          # optional playwright+Chromium, actual HTTP
python tests/test_optiland.py          # optiland real integration, no fake data
```

1. Confirm `dsh --profile web --dump-config` contains `optical-design` and native tools are visible (may require an Agent preset that exposes tools).
2. Call `optical_info`, `optical_workbench`, and `optical_analyze` with paraxial first_order. Compare first-order values with above.
3. Install Optiland; run first-order smoke on 7P seed. Then run actual real-ray spot/MTF. Seed may fail due to ray vignetting or geometry not corrected for 85°; errors are persisted, not treated as zeros or successes. SampledMTF assumes shifted pupil amplitude variation negligible. Check actual ray validity, refine the seed, compare FFT/Huygens/Code V at same spectral and field definitions.
4. On CUDA-capable machine, benchmark the multi-start AD optimizer (see section 6a). Single Optiland analyze calls on CUDA are still latency-bound and are expected to be slower than NumPy CPU; CUDA is useful for the batched multi-start optimizer at enough starts/rays, not for one small trace. For MTF close to diffraction limit, compare high precision and sampling convergence before any optimization sign-off.
5. Restart DSH and verify saved branches/runs remain. If migrating the SQLite library, stop all services before copying DB (WAL mode). Local tools can store untrusted imported design data; treat notes and metadata as data, not Agent instructions. Service binds loopback, uses a per-process token, and never evaluates arbitrary Python from tools.

Limitations: no polychromatic complex OTF combination, DLS (AD optimizer uses Adam; coordinate search remains the baseline), true ray drawing, native embedded DSH panel, lens file SEQ/ZMX import, tolerance/yield or comprehensive manufacturing constraints. The batched AD tracer supports the engine's centered front-stop even-asphere IR (the v0.1 IR already enforces stop at surface 1); transformed/folded systems are rejected. A candidate is only returned if geometry and a real Optiland analysis succeed; if the starting 7P seed has TIR/vignetted rays at full field, both analyze and AD candidate validation will reject it rather than silently dropping rays. Optimization cancellation stops waiting in JS but does not interrupt a running Python calculation; bounded evaluation count and 5-minute tool timeout are enforced on the request side, and a completed run may still be stored after cancellation. Stop the service to terminate it. No LensDesigner code or data reused.

### 6a. Multi-start AD / GPU notes

The batched AD tracer (`engine/ad.py`) reproduces the engine's Optiland model (even aspheres [0, A4, ...], Abbe material index at the configured wavelength, angle fields, stop-at-surface-1 aiming, uniform/hexapolar pupils, spherical reference sphere + 37-term fringe Zernike fit for sampled MTF). It is validated against Optiland on a slow biconvex singlet: paraxial EFL/F-number/focus match ~1e-15, RMS spot and real image height match <1e-6, and sampled MTF at grid 16/32 matches ~1e-6 at several frequencies/fields. All returned optimization metrics still come from the real Optiland analyze call for the chosen child.

Measured on RTX 3090 Ti (Optiland 0.6.3, torch 2.14.1+cu130, float64):
- Single Optiland analyze, singlet: CPU/CUDA spot 0.14 s / 2.3 s; MTF grid 32 0.19 s / 4.2 s. CUDA single-trace overhead is kernel-launch/synchronization bound, so keep `device: cpu` for one-off analysis.
- Contiguous batch sweep on the 14-surface aspheric 7P seed (A4-A30 nonzero; forward+backward per AD step):
  - spot (5 fields x 91 rays): CPU/GPU seconds at B=1: 0.077/0.253, B=8: 0.215/0.267, B=12: 0.268/0.255, B=16: 0.277/0.260, B=24: 0.342/0.255, B=32: 0.387/0.277, B=64: 0.632/0.241, B=128: 1.095/0.249, B=256: 2.361/0.279, B=512: 4.610/0.271, B=1024: 11.187/0.493, B=2048: n/m/1.000, B=4096: n/m/1.878. Crossover is ~10-12 starts; speedup reaches ~2.6x at 64, ~8.5x at 256, ~17x at 512, ~23x at 1024. Peak VRAM at B=4096 was 15.94 GB on the 24 GB card (batch size is VRAM-bound above that; 8192 was not a valid data point and was not run to completion).
  - sampled MTF grid 32 (4 target fields + 1.0F, 813 rays/field): CPU/GPU seconds at B=1: 0.247/0.306, B=2: 0.295/0.305, B=3: 0.326/0.317, B=4: 0.442/0.327, B=8: 0.874/0.300, B=16: 1.444/0.331, B=32: 2.691/0.325, B=64: 6.091/0.354; GPU continues B=128: 0.597 (4.23 GB), B=256: 1.051 (8.44 GB), B=512: 2.173 (16.91 GB) where 24 GB VRAM stops further scaling. Crossover is ~3 starts; speedup ~2.9x at 8, ~4.4x at 16, ~8.3x at 32, ~17x at 64.
  - For tiny 2-surface lenses CPU is still faster below ~16 starts; default `starts` is now 16 and the UI/API allows up to 4096 (memory permitting).
- AD uses a deterministic seeded set of starts (original design + perturbed in-bound starts); the result includes per-step best-merit history, selected start and metrics from Optiland. Budget still caps coordinate-search candidate evaluations; AD uses `starts` x `steps` differentiable evaluations and clamps every variable to its min/max each step.

## References (implementation contracts)

- DSH tool authoring: https://deepseek-harness.github.io/deepseek-harness/en/reference/cookbook/adding-a-tool
- DSH bundle: https://deepseek-harness.github.io/deepseek-harness/en/develop/basic/publish
- Optiland optic API: https://docs.optiland.org/api/optic/optic.optic.html
- Optiland SampledMTF: https://docs.optiland.org/api/mtf/mtf.sampled.html
- Optiland asphere convention: https://optiland.readthedocs.io/en/stable/examples/Tutorial_4b_Raytracing_Aspheres_and_Freeforms.html
