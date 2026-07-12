"""
tests/test_benchmarks.py
------------------------
Standalone tests for the benchmark adapter (app/evaluation/benchmarks.py). Run:

    python -m tests.test_benchmarks

No real DDXPlus download is needed: a tiny synthetic release (same file shapes as
the public dataset) is written to a temp dir and parsed, so the loader is exercised
end to end offline.

What these tests PROVE:
    1. LABEL-BLINDNESS — the `case_description` the patient simulator reads never
       contains the diagnosis or a known synonym (the property that keeps the whole
       evaluation honest). The scrub works even if a synonym sneaks into an evidence.
    2. Scoring fields — expected_condition + acceptable synonyms are set from the map.
    3. The two-layer split — red-flag pathologies are separated from non-emergent.
    4. Stratified sampling — bounded per pathology and reproducible by seed.
    5. DDXPlus parsing — CSV rows + evidence/condition JSON render to label-blind
       Vignettes, binary and valued evidences both translate to readable facts.
"""

from __future__ import annotations

import csv
import inspect
import json
import tempfile
import traceback
from pathlib import Path

from app.core.enums import RiskTier, Sex
from app.evaluation.benchmarks import (
    BenchmarkCase,
    case_to_vignette,
    is_red_flag,
    load_ddxplus,
    split_by_acuity,
    stratified_sample,
)


def _case(id: str, pathology: str, evidences=(), **kw) -> BenchmarkCase:
    return BenchmarkCase(id=id, pathology=pathology, evidences=tuple(evidences), **kw)


# ─────────────────────────────────────────────────────────────────────────────
# Pure-transform tests (no IO)
# ─────────────────────────────────────────────────────────────────────────────

def test_case_description_is_label_blind() -> None:
    # An evidence text deliberately contains a SYNONYM of the label ("common cold"
    # is a synonym of "URTI"); the scrub must remove it from the patient-facing text.
    case = _case(
        "c1", "URTI",
        evidences=("Do you have a runny nose? Yes.",
                   "Have you been told this is a common cold? Yes."),
        age=30, sex=Sex.FEMALE,
    )
    v = case_to_vignette(case)
    blob = (v.case_description + " " + v.chief_complaint).lower()
    assert "urti" not in blob, "the label must not appear in patient-facing text"
    assert "common cold" not in blob, "a known synonym must not leak either"
    assert "[redacted]" in v.case_description, "the synonym should have been scrubbed"
    # Scoring fields still carry the truth.
    assert v.expected_condition == "URTI"
    assert "common cold" in v.acceptable


def test_runny_nose_fact_survives_but_diagnosis_does_not() -> None:
    case = _case("c2", "Influenza",
                 evidences=("Do you have a fever? Yes.", "Do you have body aches? Yes."),
                 age=40, sex=Sex.MALE)
    v = case_to_vignette(case)
    assert "fever" in v.case_description.lower()       # symptom kept
    assert "influenza" not in v.case_description.lower()  # label absent
    assert "flu" in v.acceptable


def test_split_by_acuity_separates_red_flags() -> None:
    cases = [
        _case("a", "URTI"),
        _case("b", "Anaphylaxis"),
        _case("c", "Pulmonary embolism (PE)"),
        _case("d", "Viral pharyngitis"),
    ]
    non_emergent, red_flag = split_by_acuity(cases)
    assert {c.id for c in non_emergent} == {"a", "d"}
    assert {c.id for c in red_flag} == {"b", "c"}
    assert is_red_flag("Anaphylaxis") and not is_red_flag("URTI")


def test_stratified_sample_is_bounded_and_reproducible() -> None:
    cases = (
        [_case(f"u{i}", "URTI") for i in range(5)]
        + [_case("m0", "Migraine")]
        + [_case(f"f{i}", "Influenza") for i in range(4)]
    )
    s1 = stratified_sample(cases, per_pathology=2, seed=7)
    s2 = stratified_sample(cases, per_pathology=2, seed=7)
    assert [c.id for c in s1] == [c.id for c in s2], "same seed must be reproducible"
    counts: dict[str, int] = {}
    for c in s1:
        counts[c.pathology] = counts.get(c.pathology, 0) + 1
    assert counts["URTI"] == 2 and counts["Influenza"] == 2 and counts["Migraine"] == 1


# ─────────────────────────────────────────────────────────────────────────────
# DDXPlus loader test (synthetic release written to a temp dir)
# ─────────────────────────────────────────────────────────────────────────────

def _write_synthetic_release(root: Path) -> None:
    evidences = {
        "E1": {"question_en": "Do you have a cough?", "data_type": "B"},
        "E2": {
            "question_en": "How severe is your pain?",
            "data_type": "C",
            "value_meaning": {"V3": {"en": "severe"}},
        },
    }
    conditions = {
        "cold": {"cond-name-eng": "URTI", "severity": 5},
        "ana": {"cond-name-eng": "Anaphylaxis", "severity": 1},
    }
    (root / "release_evidences.json").write_text(json.dumps(evidences), encoding="utf-8")
    (root / "release_conditions.json").write_text(json.dumps(conditions), encoding="utf-8")

    rows = [
        # AGE, SEX, PATHOLOGY, EVIDENCES, INITIAL_EVIDENCE, DIFFERENTIAL_DIAGNOSIS
        ["30", "F", "cold", "['E1', 'E2_@_V3']", "E1", "[['URTI', 0.8]]"],
        ["45", "M", "ana", "['E1']", "E1", "[['Anaphylaxis', 0.9]]"],
    ]
    with (root / "release_test_patients.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["AGE", "SEX", "PATHOLOGY", "EVIDENCES", "INITIAL_EVIDENCE",
                    "DIFFERENTIAL_DIAGNOSIS"])
        w.writerows(rows)


def test_load_ddxplus_parses_and_filters() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _write_synthetic_release(root)

        # Non-emergent only: the anaphylaxis case is filtered out → just the cold.
        vignettes = load_ddxplus(root, per_pathology=5, non_emergent_only=True)
        assert len(vignettes) == 1
        v = vignettes[0]
        assert v.expected_condition == "URTI"
        assert v.sex is Sex.FEMALE and v.age == 30
        # Both a binary and a valued evidence rendered to readable facts.
        assert "Do you have a cough? Yes." in v.case_description
        assert "How severe is your pain? severe." in v.case_description
        # Label-blind, as always.
        assert "urti" not in v.case_description.lower()

        # Including red-flags returns both, and the red-flag carries the HIGH tier hint.
        both = load_ddxplus(root, per_pathology=5, non_emergent_only=False)
        assert len(both) == 2
        ana = next(x for x in both if x.expected_condition == "Anaphylaxis")
        assert ana.expected_risk_tier is RiskTier.HIGH


# ─────────────────────────────────────────────────────────────────────────────
# Runner
# ─────────────────────────────────────────────────────────────────────────────

ALL_TESTS = [
    test_case_description_is_label_blind,
    test_runny_nose_fact_survives_but_diagnosis_does_not,
    test_split_by_acuity_separates_red_flags,
    test_stratified_sample_is_bounded_and_reproducible,
    test_load_ddxplus_parses_and_filters,
]


def main() -> None:
    passed = failed = 0
    for test in ALL_TESTS:
        try:
            result = test()
            if inspect.iscoroutine(result):
                import asyncio
                asyncio.run(result)
            print(f"PASS  {test.__name__}")
            passed += 1
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print(f"FAIL  {test.__name__}: {exc}")
            traceback.print_exc()
    print(f"\n{passed} passed, {failed} failed")
    raise SystemExit(1 if failed else 0)


if __name__ == "__main__":
    main()
