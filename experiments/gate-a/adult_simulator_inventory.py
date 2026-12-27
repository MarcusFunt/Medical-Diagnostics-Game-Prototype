"""Generate the bounded adult simulator's developer-only baseline inventory.

The inventory describes software ownership, not independent clinical validation.
Run from the repository root with --write or --check.
"""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "experiments/gate-a"))

import body_model as body
import body_observations as observations
import body_spec as spec
import whole_body_cases as focused
import whole_body_catalogue_v18 as catalogue
import whole_body_clinical as clinical
import whole_body_population as population

BASELINE = "e299e03ed46c92ccafc566662ef7a9dc8571c646"
INVENTORY = ROOT / "docs/platform/ADULT-SIMULATOR-CAPABILITY-INVENTORY-2026-12-27.json"
FIXTURES = ROOT / "experiments/gate-a/fixtures/adult-simulator-m0-timing.json"
RULES = {rule.target: rule for rule in body.RULES}


# Planning proxies. Counts identify existing catalogue patterns touched by a
# proposed investigation. They do not establish that a new case is playable.
GAPS = {
    "haematology_process_timing": ("iron_deficiency", "chronic_inflammation", "haemolysis",
                                   "marrow_suppression", "cobalamin_deficiency",
                                   "folate_deficiency", "acute_blood_loss", "chronic_blood_loss"),
    "renal_clearance_and_erythropoiesis": ("chronic_nephropathy", "acute_tubular_injury",
                                         "renal_hypoperfusion", "volume_depletion"),
    "cardiac_rhythm_and_signal_provenance": ("systolic_dysfunction", "impaired_filling",
                                            "pulmonary_congestion"),
    "respiratory_compensation": ("airway_obstruction", "pneumonic_consolidation",
                                 "alveolar_hypoventilation"),
    "endocrine_sampling_context": ("hypothyroidism", "thyrotoxicosis",
                                   "primary_adrenal_insufficiency", "insulin_deficiency", "ketoacidosis"),
    "hepatic_nutritional_and_gut_interactions": ("hepatocellular_injury", "cholestasis",
                                                "hepatic_synthetic_failure", "protein_energy_undernutrition",
                                                "gastric_acid_loss", "gastrointestinal_alkali_loss",
                                                "chronic_blood_loss"),
    "inflammation_time_course": ("systemic_infection", "chronic_inflammation", "pneumonic_consolidation"),
    "neurological_localisation": ("cobalamin_deficiency", "folate_deficiency"),
}


def _quantity(code):
    if code in observations._CATEGORICAL:
        return {"kind": "categorical_projection", "source": "body_observations.categorical",
                "graph_unit": None, "inputs": None}
    if code in observations._COMPUTED:
        return {"kind": "calculated_projection", "source": "body_observations._COMPUTED",
                "graph_unit": None, "inputs": None}
    variable = body.VARIABLES[code]
    rule = RULES.get(code)
    return {"kind": "graph_derived" if rule else "set_point",
            "source": "body_model." + code, "graph_unit": variable.unit,
            "inputs": list(rule.inputs) if rule else []}


def inventory():
    panels = {}
    for panel, rows in sorted(observations.PANELS.items()):
        panel_id = "wb_" + panel
        panels[panel_id] = {
            "label": clinical.PANELS[panel_id]["label"],
            "release_delay_ms": clinical.PANELS[panel_id]["delay_ms"],
            "method": clinical.METHODS[panel_id],
            "limitation": "Fictional projection with illustrative reference intervals; no assay validation.",
            "measurements": [
                {"code": code, "label": label, "display_unit": unit, "decimal_places": places,
                 "reference_interval": reference, **_quantity(code)}
                for code, label, unit, places, reference in rows
            ],
        }
    conditions = {}
    for condition in catalogue.CONDITIONS:
        conditions[condition.condition_id] = {
            "label": condition.label, "mechanisms": dict(condition.mechanisms),
            "durations_hours": dict(condition.durations), "defining": list(condition.defining),
            "exposures": dict(condition.exposures),
            "source": "whole_body_catalogue_v18.py",
            "available_panels": sorted(panels),
            "limitation": "Severity and duration ranges are authored fictional parameters.",
        }
    mechanisms = {}
    for name, component in sorted(body.MECHANISMS.items()):
        mechanisms[name] = {
            "effects": [{"target": effect.target, "unit": effect.unit, "change": effect.change}
                        for effect in component.effects],
            "clock_domains": sorted(body.clocks_of(name)),
            "source": "body_model._MECHANISM_EFFECTS",
        }
    focused_cases = []
    for seed, (mechanism, labels) in enumerate(focused.SCENARIOS):
        model = focused.profile(seed, focused.VERSION_V2)
        focused_cases.append({"seed": seed, "labels": list(labels),
                              "patient_spec": model["patient_spec"],
                              "source": "whole_body_cases.SCENARIOS"})
    gaps = []
    for gap, related in GAPS.items():
        affected = sorted(condition.condition_id for condition in catalogue.CONDITIONS
                          if set(condition.mechanisms).intersection(related))
        gaps.append({"gap": gap, "related_mechanisms": list(related),
                     "affected_existing_patterns": affected, "count": len(affected),
                     "new_playable_patterns": "not yet measured"})
    gaps.sort(key=lambda row: (-row["count"], row["gap"]))
    return {
        "schema": "adult-simulator-inventory/1", "baseline_commit": BASELINE,
        "scope": "Whole-body v18 catalogue and v19 focused patterns; software availability only.",
        "model": body.MODEL, "spec_schema": spec.SPEC_SCHEMA,
        "versions": [population.VERSION, focused.VERSION_V2],
        "provenance": {
            "modeled": "Numeric graph outputs from body_model.py and pathology_composition.py.",
            "projected": "Panel rounding, calculated counts and categorical bins in body_observations.py.",
            "authored": "Catalogue severity, duration, labels and teaching gates are authored.",
            "recorded": "No real patient observations in this inventory.",
            "validation": "No independent clinical validation or assay calibration is established.",
            "limitations": [
                "Clock domains are shared maxima and can mask the age of a mechanism in a mixture.",
                "Panel release delay is distinct from physiological mechanism age and sample time.",
                "Imaging, histology, microbiology, treatment response and clinical decision support are outside this scope.",
                "The v19 focused set has additional version-specific projections; see whole_body_cases.py.",
            ],
        },
        "mechanisms": mechanisms, "conditions_v18": conditions, "panels_v18": panels,
        "ranked_planning_gaps": gaps,
        "focused_v19": {"patterns": focused_cases, "panel_map": dict(focused.PANEL_MAP),
                        "extra_panels": focused.EXTRA_PANELS,
                        "source": "whole_body_cases.py"},
    }


def timing_fixtures():
    constitution = spec.Constitution(45, "female", 172, 72,
                                     {"baseline_haemoglobin": 135, "baseline_ferritin": 75})
    scenarios = {
        "well": ({}, {}),
        "iron_90d": ({"iron_deficiency": 0.8}, {"iron_deficiency": 2160}),
        "inflammation_1d": ({"chronic_inflammation": 0.7}, {"chronic_inflammation": 24}),
        "inflammation_90d": ({"chronic_inflammation": 0.7}, {"chronic_inflammation": 2160}),
        "iron_90d_inflammation_1d": ({"iron_deficiency": 0.8, "chronic_inflammation": 0.7},
                                    {"iron_deficiency": 2160, "chronic_inflammation": 24}),
        "iron_90d_inflammation_90d": ({"iron_deficiency": 0.8, "chronic_inflammation": 0.7},
                                     {"iron_deficiency": 2160, "chronic_inflammation": 2160}),
    }
    result = {}
    for name, (mechanisms, durations) in scenarios.items():
        samples = []
        for elapsed in (0, 6):
            aged = {key: value + elapsed for key, value in durations.items()}
            patient = spec.PatientSpec(constitution, spec.DiseaseLoad(mechanisms, 24 + elapsed, aged))
            values = body.evaluate(spec.mechanisms_for(patient), spec.baselines_for(patient)).values
            samples.append({
                "elapsed_hours": elapsed, "durations_hours": aged,
                "explicit_clocks_hours": spec.clocks_for(patient),
                "internal": {key: round(values[key], 6) for key in
                             ("anaemia_progress", "marrow_output", "iron_availability",
                              "inflammation_drive", "red_cell_mass_ratio", "dilution_factor")},
                "panels": {panel: list(observations.panel(values, panel, "female"))
                           for panel in ("cbc", "iron_studies")},
            })
        result[name] = {"mechanisms": mechanisms, "samples": samples}
    return {"schema": "adult-simulator-timing-fixture/1", "model": body.MODEL,
            "baseline_commit": BASELINE,
            "constitution": {"age_years": 45, "sex": "female", "height_cm": 172,
                             "weight_kg": 72, "baselines": dict(constitution.baselines)},
            "provenance": "Controlled fictional probes, no real patient or clinical reference targets.",
            "scenarios": result}


def render(value):
    return json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--write", action="store_true")
    args = parser.parse_args()
    for path, data in ((INVENTORY, inventory()), (FIXTURES, timing_fixtures())):
        expected = render(data)
        if args.check:
            if not path.exists() or path.read_text(encoding="utf-8") != expected:
                parser.exit(1, f"Inventory differs: {path}\n")
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(expected, encoding="utf-8", newline="\n")
        print(("Checked " if args.check else "Wrote ") + str(path.relative_to(ROOT)))


if __name__ == "__main__":
    main()
