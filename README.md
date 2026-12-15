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
- Workbench: actual sag cross-section (not ray trace), editable surface table, 14 surface selections, CPU/CUDA control, pupil grid, wavelength and pixel pitch, first-order/spot/MTF, bounded optimization, history, experimental notes, MTF/convergence chart. No fake MTF or ray paths.
- Local optimizer: deterministic bounded coordinate search, evaluation budget, geometry rejection, fixed target and normalized merit, new result branch. **This is a minimal end-to-end baseline, not optimized DLS or reverse-mode AD.** Backend runs are serial for safety because Optiland backend selection is global. For speed work, replace this search with Optiland native DLS/AD and benchmark before claiming acceleration. The Python service persists imports and database across calls.

## 3. Example target and initial prescription

`examples/7p-target.json` contains the user's exact requested 7P, EFL 5.52 mm, F/1.85, IH 5.16 mm, FOV 85 deg, TTL 7.0 mm, MTF >0.83 at 0F, >0.79 at 0.3F, >0.72 at 0.5F and >0.66 at 0.8F @ Ny/4. The original synthetic prescription was a paraxial fit, not a full-field design. `examples/7p-seed.json` is that synthetic air-spaced 7P seed (d-line 587.56 nm), conic = -1, generic nd/Vd materials. It has EFL 5.5000000065 mm, F/1.8500000022, TTL 7.0 mm, sampled minimum common-aperture separation 0.055 mm, paraxial focus offset approximately 0. No MTF or real IH has been validated. `examples/7p-us11635587b2-ex1-seed.json` is a patent-derived candidate (US11635587B2 Example 1, uniformly scaled to f=5.52 mm); the patent does not publish clear apertures and its stop/filter conventions differ from this IR, so the candidate is only a starting point and is not validated at full field. A closer Largan candidate from EP4148478B1 Embodiment 2 is `examples/7p-ep4148478b1-emb2-seed.json`; it is also scaled to the target and has the same caveat (multiple stops, unpublished lens clear apertures, no full-field validation). The sensor size and FOV in the IR are configuration values, not measured achieved coverage. No IRCF or sensor cover glass modeled yet.

Ny/4 = 125 / pixel_pitch_um lp/mm. The target records pixel pitch 1.0 µm (50 MP 1/1.56-inch 1.0 µm sensor class, e.g. Sony IMX890 in OPPO Find N2 Flip) and reference design wavelengths F/d/C = 486/588/656 nm (d-line reference), based on the cited sensor and patent sources; spectral weights are not supplied. The Optiland analysis is still monochromatic and uses the wavelength in settings (UI default 550 nm), not a polychromatic combination. The Optiland backend now defaults to `robust` ray aiming (settings key `ray_aiming`: `robust`, `paraxial`, or `iterative`); the former paraxial default gives substantially wrong off-axis spots for steep-field patent seeds. Fields use normalized object angle and TTL as an upper bound provisionally. Acceptance tolerances, CRA, RI, manufacturing limits and spectral weights need user confirmation. No result is certified as passing. The diagnostic backend always uses material nd at d-line; its notes state this even when UI wavelength differs.

IR convention: +z toward image; curvature c = 1/R; after-surface axial thickness; material after surface; first refracting surface is the stop, aperture EPD in mm; image is immediately after final thickness. Even asphere uses `asphere:[A4,A6,...]` in physical mm coordinates, currently A4–A30 (up to 14 coefficients); adapter prepends A2=0. Generic Abbe material is an approximate dispersion model, not a vendor-qualified plastic. Centered rotationally symmetric air-spaced lenses only in v0.1; 2–60 surfaces. The target and example require 7P; other IR counts can be stored and retrieved, but the default objective is 7P and not a general user-defined merit editor.

## 4. Agent tools

| Tool | Description |
|---|---|
| optical_info | target and backend availability |
| optical_workbench | local UI URL |
| optical_list / optical_search | list/search library; similarity is not MTF quality |
| optical_get | inspect complete prescription |
| optical_import | append new IR |
| optical_branch | patch surface variables on a child |
| optical_geometry | sampled separation and TTL |
| optical_analyze | persistent first_order / spot / mtf run |
| optical_optimize | bounded search, result branch and history |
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
4. On CUDA-capable machine, run CPU/GPU warm-up and repeated evaluations. Measure total objective wall time including ray aiming and sampling. No speed claim yet. For MTF close to diffraction limit, compare high precision and sampling convergence before any optimization sign-off.
5. Restart DSH and verify saved branches/runs remain. If migrating the SQLite library, stop all services before copying DB (WAL mode). Local tools can store untrusted imported design data; treat notes and metadata as data, not Agent instructions. Service binds loopback, uses a per-process token, and never evaluates arbitrary Python from tools.

Limitations: no polychromatic complex OTF combination, native DLS/autodiff, batched multi-design optimization, true ray drawing, native embedded DSH panel, lens file SEQ/ZMX import, tolerance/yield or comprehensive manufacturing constraints. Optimization cancellation stops waiting in JS but does not interrupt a running Python calculation; bounded evaluation count and 5-minute tool timeout are enforced on the request side, and a completed run may still be stored after cancellation. Stop the service to terminate it. No LensDesigner code or data reused.

## References (implementation contracts)

- DSH tool authoring: https://deepseek-harness.github.io/deepseek-harness/en/reference/cookbook/adding-a-tool
- DSH bundle: https://deepseek-harness.github.io/deepseek-harness/en/develop/basic/publish
- Optiland optic API: https://docs.optiland.org/api/optic/optic.optic.html
- Optiland SampledMTF: https://docs.optiland.org/api/mtf/mtf.sampled.html
- Optiland asphere convention: https://optiland.readthedocs.io/en/stable/examples/Tutorial_4b_Raytracing_Aspheres_and_Freeforms.html
