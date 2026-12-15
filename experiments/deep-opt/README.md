# Deep optimization of the 7P research seed (continued)

Fixed target: `examples/7p-target.json` (unchanged). Primary MTF comparison is
550 nm, 125 lp/mm, **chief_ray** (fixed image plane), 32x32 final validation.
588 nm is reported as reference; at F/1.85 the 588 nm diffraction limit at
125 lp/mm is below the 0.83 target, so 550 nm is the working wavelength.

Seed: `experiments/stop-aperture/candidates/ep4148478b1-emb5-liveopt-beamap.json`
(library ID `421c95467ae64df1`). Clear apertures, EPD, and stop are unchanged
by these shape-only runs; ground truth is the engine-style optic with robust
ray aiming and the vectorized even-asphere first-root fallback.

## Runs

Each run uses `experiments/optimizer/optimize_live_mtf.py` with live-pupil MTF
fields 0/0.3/0.5/0.8, 550 nm, chief_ray, 16x16 optimization grid (unless
noted), 32x32 on-axis validation grid, on-axis margin +0.002 and weight 20.
The command lines are recorded in the job logs; the same optimizer writes a
candidate JSON and a detailed `.log.json`.

| run | variableset | vars | grid | parity |
|---|---|---:|---:|---|
| `beamap-curvasp16-wl550-live` | `curv_asphere16` (14 curvatures + A4–A10 on S1/S7/S14) | 26 | 16 | 32 |
| `beamap-asp16-wl550-live` | `asphere16` (A4–A16 on S1/S2/S7/S8/S14) | 35 | 16 | 32 |
| `beamap-curvthickconic-wl550-live` | `deep_curv_thick_conic` (14 curvatures + S4/S8/S12/S14 thicknesses + S2/S8/S12/S14 conics + A6 on S2/S12) | 24 | 12 | 16 |
| `beamap-asp16-high18-30-wl550-live` | `asphere_high` (A18–A30 on S1/S2/S7/S14), starting from the improved A4–A16 candidate | 28 | 16 | 32 |
| `asp16-curvthickasp-wl550-live` | `deep_curv_thick_asphere` (14 curvatures + S4/S8/S12/S14 thicknesses + A4/A6/A8 on S1/S2/S7/S8/S14), starting from the improved A4–A16 candidate | 33 | 12 | 16 |

Candidates are written to `candidates/`; logs to `logs/`. A candidate is only
imported if it gives a net target-comparable improvement (0.3/0.5/0.8F) without
losing the 0F floor. Otherwise it is retained here as a negative result.

## Results so far (550 nm chief_ray, 125 lp/mm, 32x32 validation)

- `beamap-curvthickconic-wl550-live`: no improvement; score same as 421c.
- `beamap-curvasp16-wl550-live`: target deficit score about −1.8%, but 0F
  dropped to 0.8294 (below the 0.83 floor); not imported.
- `beamap-asp16-wl550-live`: target deficit score about −1.8% (−5% of the
  min-MTF/fill score); 0F kept at 0.8349; 0.5F T +~0.009, 0.8F T +~0.018,
  but 0.3F T −~0.002. Imported as library ID **`c927175b14ce4f8e`** (research
  seed; still far from target at 0.3F/0.5F/0.8F). Clear apertures/EPD/stop
  were unchanged.
- `beamap-asp16-high18-30-wl550-live` (A18–A30): 550 nm 0F 0.833, 0.3F
  0.725/0.653, 0.5F 0.760/0.702, 0.8F 0.277/0.148; 588 nm 0.8F fell to
  0.287/0.170. It did not improve the target-comparable 0.3F/0.5F T and 588
  reference; not imported.
- `asp16-curvthickasp-wl550-live`: no improvement over the c927 seed; not
  imported.
- `asp16-coord-curvthickconic-wl550` (bounded coordinate search on c927 with
  curvature/thickness/conic/A6, 24 variables, 12x12 search grid) completed.
  Final 550 nm chief_ray: 0F 0.838, 0.3F 0.727/0.662, 0.5F 0.747/0.725
  (both 0.5F directions satisfy target 0.72), 0.8F 0.254/0.211; 588 nm 0.3F T
  regressed to 0.645. Imported as library ID **`fe3da64ecea444f6`**
  (`search-deep-ep5-coord`); 0.3F/0.8F remain far from target.

## Decision rules

- Do not mix centroid and chief_ray values; centroid re-fits the reference
  sphere and is not the fixed-image-plane target metric.
- Report pupil fill with every MTF value; a low fill is not full-NA compliance.
- Do not modify the target to make a candidate pass; a design that fails 0.3F,
  0.5F, or 0.8F is still a research seed, not a target-qualified lens.

## Target caveat

The target does not specify an MTF acceptance wavelength. At 588 nm (d-line)
the F/1.85, 125 lp/mm axial diffraction limit is about 0.827, below the 0.83
target; at 550 nm it is about 0.8385. This remains a user decision.
