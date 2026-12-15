# 7P seed search experiments

Shared facts for agents:

- Workspace: `C:\Projects\dsh-optical-design-v0.1.0\dsh-optical-design`
- Python: `C:\Users\oxyfl\.dsh\optical-design-venv\Scripts\python.exe`
- Fixed target: `examples/7p-target.json` (do not modify it to make a candidate pass)
  - 7P, EFL 5.52 mm, F/1.85, IH 5.16 mm, FOV 85 deg, TTL 7.0 mm upper bound
  - MTF minimums 0.83/0.79/0.72/0.66 at normalized fields 0/0.3/0.5/0.8, Ny/4
  - pixel pitch 1.0 um, reference design wavelengths 0.486/0.588/0.656 um
- Current library designs:
  - `7p-seed` — synthetic paraxial seed
  - `ef0e066e073b442e` — US11635587B2 Example 1 scaled (file `examples/7p-us11635587b2-ex1-seed.json`)
  - `843bae989cff4ce6` — EP4148478B1 Embodiment 2 adapted (file `examples/7p-ep4148478b1-emb2-seed.json`)
- Current known failure: real-ray spot/MTF analysis fails at some off-axis fields
  (`non-finite optical result`), and on-axis MTF is below target. Different stop,
  clear-aperture and vignetting conventions may be needed.
- IR convention: 7 lenses = 14 surfaces; first refracting surface is the stop in
  v0.1; even/odd surfaces alternate material/AIR; asphere supports A4–A30; conic
  range ±1000; semi-diameters are clear semidiameters.

## Agent rules

- Work only inside your own `experiments/<agent-name>/` directory.
- Do not modify `examples/7p-target.json`, `engine/`, `ui/`, `README.md`, or
  `examples/` seed files. If you need new engine behavior, implement it in a
  standalone script under your directory and report the limitation.
- Do not restart the optical service or run `plugin_manager` mutations.
- Good candidates: save a complete IR JSON, record metrics, and import only if
  it is validated and genuinely promising. Use `experiments/import_candidate.py`
  and tag it `search-<agent>-<seed>`.
- Use the service URL/token in `experiments/service.json`. If it is invalid,
  report it rather than restarting the service.

## Import helper

```
C:\Users\oxyfl\.dsh\optical-design-venv\Scripts\python.exe experiments\import_candidate.py <lens.json> <tag>
```
