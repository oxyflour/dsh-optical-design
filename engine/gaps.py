"""Compare stored design metrics with the fixed 7P design target.

The workbench shows one target-gap row per prescription.  The calculation is
kept in the engine so the browser and the DSH tools use the same definitions:

* MTF requires the target frequency (Ny/4, 125 lp/mm for the 1.0 um pixel pitch)
  and every target field.  A field passes only when both sagittal and
  tangential values meet its minimum.
* TTL is an upper bound; the target file does not give tolerances for EFL,
  F-number, or real image height, so those rows are reported as nominal gaps
  and are never silently labelled "pass".
* The plugin merit is recomputed at the target pixel pitch and is reported as a
  convenience score, not an acceptance criterion.
"""
import copy
import math

from optimize import merit


def target_frequency(target):
    """Returns the MTF frequency required by the target (Ny/4)."""
    pitch = float(target.get("pixel_pitch_um", 1.0))
    if not math.isfinite(pitch) or pitch <= 0:
        raise ValueError("target pixel_pitch_um must be positive")
    return 125.0 / pitch


def _metrics_from_run(run):
    """Extract the optical metrics from an analyze or optimize run."""
    result = run.get("result")
    if not isinstance(result, dict):
        return None
    metrics = result.get("metrics")
    if isinstance(metrics, dict):
        return metrics
    return result


def _finite_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _mtf_row(metrics, field, frequency):
    for row in metrics.get("mtf") or []:
        if not isinstance(row, dict):
            continue
        try:
            same_field = abs(float(row.get("field")) - float(field)) < 1e-9
            same_freq = abs(float(row.get("frequency_lp_mm")) - frequency) < 1e-7
        except (TypeError, ValueError):
            continue
        if same_field and same_freq:
            return row
    return None


def _complete_mtf(metrics, target):
    """True only when every target field has finite S/T values at target frequency."""
    frequency = target_frequency(target)
    for requirement in target.get("mtf", []):
        row = _mtf_row(metrics, requirement.get("field"), frequency)
        if row is None:
            return False
        if not _finite_number(row.get("sagittal")) or not _finite_number(row.get("tangential")):
            return False
    return True


def _last_error(runs):
    for run in runs:
        if run.get("status") != "error":
            continue
        result = run.get("result") if isinstance(run.get("result"), dict) else {}
        message = result.get("message") or "run failed"
        return {
            "run_id": run.get("id"),
            "kind": run.get("kind"),
            "created": run.get("created"),
            "message": str(message),
            "mode": result.get("mode"),
            "settings": result.get("settings"),
        }
    return None


def _select_run(runs, target):
    """Prefer the newest successful target-frequency MTF run.

    If none exists, the newest successful run is still useful for first-order
    gaps.  A successful run with only a subset of target MTF fields is kept as
    a fallback, and the summary marks the MTF data as incomplete.
    """
    fallback = None
    for run in runs:
        if run.get("status") != "ok":
            continue
        metrics = _metrics_from_run(run)
        if not isinstance(metrics, dict):
            continue
        if fallback is None:
            fallback = (run, metrics)
        if _complete_mtf(metrics, target):
            return run, metrics
    if fallback:
        return fallback
    return None, None


def _row(key, label, target_value, actual_value, unit, rule, delta_scale=1.0):
    """Build one comparison row.

    ``rule`` is ``nominal`` (no tolerance supplied by the target), ``upper``
    (actual must be <= target), or ``equal`` (configuration must match).
    """
    target_number = float(target_value) if _finite_number(target_value) else None
    actual_number = float(actual_value) if _finite_number(actual_value) else None
    delta = None
    delta_pct = None
    if target_number is not None and actual_number is not None:
        delta = (actual_number - target_number) * delta_scale
        if target_number != 0:
            delta_pct = delta / target_number * 100.0
    if actual_number is None or target_number is None:
        status = "missing"
    elif rule == "upper":
        status = "pass" if actual_number <= target_number + 1e-9 else "fail"
    elif rule == "equal":
        status = "pass" if abs(actual_number - target_number) <= 1e-9 else "fail"
    else:
        status = "nominal"
    return {
        "key": key,
        "label": label,
        "target": target_number,
        "actual": actual_number,
        "unit": unit,
        "rule": rule,
        "delta": delta,
        "delta_pct": delta_pct,
        "status": status,
    }


def build_gap(lens, target, runs):
    """Build a complete target-gap description for one prescription."""
    runs = list(runs or [])
    run, metrics = _select_run(runs, target)
    last_error = _last_error(runs)
    target_mtf = target.get("mtf", [])
    frequency = target_frequency(target)
    settings = {}
    notes = []
    mtf_complete = False
    source = None
    if run is not None and isinstance(metrics, dict):
        settings = dict(metrics.get("settings") or {})
        if not settings:
            settings = dict((run.get("result") or {}).get("settings") or {})
        notes = list(metrics.get("notes") or [])
        mtf_complete = _complete_mtf(metrics, target)
        source = {
            "run_id": run.get("id"),
            "kind": run.get("kind"),
            "created": run.get("created"),
            "mode": metrics.get("mode"),
            "backend": metrics.get("backend"),
            "settings": settings,
            "notes": notes,
        }

    lens_count = len(lens.get("surfaces", [])) // 2
    configuration = [
        _row("lens_count", "Lens count", target.get("lens_count"), lens_count, "P", "equal"),
        _row("fov_deg", "FOV", target.get("fov_deg"), lens.get("fov_deg"), "deg", "equal"),
        _row("sensor_image_height_mm", "Sensor IH (config)", target.get("image_height_mm"),
             lens.get("image_height_mm"), "mm", "equal"),
    ]
    measurements = [
        _row("efl_mm", "EFL", target.get("efl_mm"),
             (metrics or {}).get("efl_mm"), "mm", "nominal"),
        _row("f_number", "F/#", target.get("f_number"),
             (metrics or {}).get("f_number"), "", "nominal"),
        _row("image_height_real_mm", "Real IH", target.get("image_height_mm"),
             (metrics or {}).get("image_height_real_mm"), "mm", "nominal"),
        _row("ttl_mm", "TTL", target.get("ttl_mm"),
             (metrics or {}).get("ttl_mm") or (metrics or {}).get("geometry", {}).get("ttl_mm"),
             "mm", "upper"),
    ]

    mtf_rows = []
    worst_gap = None
    worst_field = None
    worst_orientation = None
    mtf_fields_pass = 0
    mtf_rows_pass = 0
    for requirement in target_mtf:
        field = requirement.get("field")
        minimum = requirement.get("minimum")
        row = _mtf_row(metrics, field, frequency) if isinstance(metrics, dict) else None
        if row is None:
            mtf_rows.append({
                "field": field,
                "minimum": minimum,
                "frequency_lp_mm": frequency,
                "available": False,
                "sagittal": None,
                "tangential": None,
                "gap_sagittal": None,
                "gap_tangential": None,
                "pass": False,
                "status": "missing",
            })
            continue
        sagittal = row.get("sagittal")
        tangential = row.get("tangential")
        sagittal_number = float(sagittal) if _finite_number(sagittal) else None
        tangential_number = float(tangential) if _finite_number(tangential) else None
        sagittal_gap = None
        tangential_gap = None
        if sagittal_number is not None and _finite_number(minimum):
            sagittal_gap = sagittal_number - float(minimum)
        if tangential_number is not None and _finite_number(minimum):
            tangential_gap = tangential_number - float(minimum)
        for orientation, gap_value in (("sagittal", sagittal_gap), ("tangential", tangential_gap)):
            if gap_value is not None and (worst_gap is None or gap_value < worst_gap):
                worst_gap = gap_value
                worst_field = field
                worst_orientation = orientation
        if sagittal_gap is not None and sagittal_gap >= -1e-9:
            mtf_rows_pass += 1
        if tangential_gap is not None and tangential_gap >= -1e-9:
            mtf_rows_pass += 1
        passed = (sagittal_gap is not None and tangential_gap is not None
                  and sagittal_gap >= -1e-9 and tangential_gap >= -1e-9)
        if passed:
            mtf_fields_pass += 1
        mtf_rows.append({
            "field": field,
            "minimum": minimum,
            "frequency_lp_mm": frequency,
            "available": sagittal_number is not None or tangential_number is not None,
            "sagittal": sagittal_number,
            "tangential": tangential_number,
            "gap_sagittal": sagittal_gap,
            "gap_tangential": tangential_gap,
            "pass": passed,
            "status": "pass" if passed else ("fail" if sagittal_number is not None or tangential_number is not None else "missing"),
        })

    # The target file does not define a merit.  Recompute the plugin's own
    # merit at the target pixel pitch so the browser can compare all designs
    # with the same scalar; it is not an acceptance standard.
    target_merit = None
    if mtf_complete and isinstance(metrics, dict):
        try:
            candidate_metrics = copy.deepcopy(metrics)
            target_settings = dict(settings)
            target_settings["pixel_pitch_um"] = float(target.get("pixel_pitch_um", 1.0))
            candidate_metrics["settings"] = target_settings
            value = merit(candidate_metrics, target, "mtf")
            if math.isfinite(value):
                target_merit = float(value)
        except Exception:
            target_merit = None

    ttl_row = next((row for row in measurements if row["key"] == "ttl_mm"), None)
    ttl_pass = (None if ttl_row is None or ttl_row["status"] == "missing"
                else ttl_row["status"] == "pass")
    config_pass = all(row["status"] == "pass" for row in configuration)
    mtf_all_pass = bool(mtf_complete and len(target_mtf) and mtf_fields_pass == len(target_mtf))
    summary = {
        "available": source is not None,
        "run_id": source["run_id"] if source else None,
        "kind": source["kind"] if source else None,
        "mode": source["mode"] if source else None,
        "created": source["created"] if source else None,
        "mtf_complete": mtf_complete,
        "mtf_fields_total": len(target_mtf),
        "mtf_fields_pass": mtf_fields_pass,
        "mtf_rows_total": len(target_mtf) * 2,
        "mtf_rows_pass": mtf_rows_pass,
        "mtf_all_pass": mtf_all_pass,
        "worst_gap": worst_gap,
        "worst_field": worst_field,
        "worst_orientation": worst_orientation,
        "ttl_pass": ttl_pass,
        "config_pass": config_pass,
        "merit": target_merit,
        "error": last_error["message"] if last_error and source is None else None,
    }
    return {
        "target": {
            "lens_count": target.get("lens_count"),
            "efl_mm": target.get("efl_mm"),
            "f_number": target.get("f_number"),
            "image_height_mm": target.get("image_height_mm"),
            "fov_deg": target.get("fov_deg"),
            "ttl_mm": target.get("ttl_mm"),
            "mtf_frequency_lp_mm": frequency,
            "pixel_pitch_um": target.get("pixel_pitch_um"),
            "mtf": target_mtf,
            "wavelengths_um": target.get("wavelengths_um"),
            "ttl_interpretation": target.get("ttl_interpretation"),
            "field_definition": target.get("field_definition"),
            "notes": target.get("notes"),
        },
        "configuration": configuration,
        "measurements": measurements,
        "mtf": mtf_rows,
        "source": source,
        "last_error": last_error,
        "summary": summary,
    }
