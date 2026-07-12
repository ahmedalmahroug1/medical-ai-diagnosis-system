"""
app/evaluation/benchmarks.py
----------------------------
Adapter: turn a PUBLISHED, pre-validated diagnostic benchmark into the `Vignette`s
the evaluation harness already consumes — so the Results-chapter numbers rest on an
external, peer-reviewed dataset instead of the three author-written sample vignettes.

Why this exists
    `SAMPLE_VIGNETTES` are author-written (N=3) and not clinician-reviewed, so any
    accuracy / ECE / Brier computed on them is not defensible in a defense. With no
    clinician available to author and review a set, the credible alternative is an
    external benchmark. This module targets **DDXPlus** (Tchango et al., NeurIPS 2022;
    CC-BY): large N (so calibration is actually measurable), interaction-oriented, with
    a ground-truth pathology AND a differential per patient — a close match to what
    this system produces.

Design (why it is shaped this way)
    - The harness, metrics, compare grid, and LLM patient simulator are REUSED
      UNCHANGED. This module's only job is to produce `tuple[Vignette, ...]`.
    - A neutral `BenchmarkCase` is the intermediate form. The ONLY part tied to
      DDXPlus's specific file layout is `load_ddxplus`; everything downstream (prose
      rendering, label-blindness, synonym mapping, sampling, the non-emergent split)
      is dataset-agnostic and unit-tested with synthetic data. If a different
      benchmark is used later, write one more loader to `BenchmarkCase` and reuse the
      rest.
    - LABEL-BLINDNESS is enforced AND tested. The patient simulator answers from
      `case_description`; if the pathology name (or a known synonym) leaked into it,
      the evaluation would be measuring the simulator reading the answer key, not the
      system diagnosing. `case_to_vignette` scrubs any such leak and
      `tests/test_benchmarks.py` asserts it can never happen.
    - TWO-LAYER evaluation. DDXPlus contains genuinely emergent pathologies
      (anaphylaxis, PE, NSTEMI/STEMI, …) that the safety guard SHOULD intercept before
      the diagnosis path runs. Mixing them into an accuracy number is misleading, so
      `split_by_acuity` separates them: measure diagnostic accuracy + calibration on
      the non-emergent cases (the diagnosis path), and report the guard's escalation
      behaviour on the red-flag cases separately. This mirrors the system's own
      two-safety-layer design and is the honest way to report it.

What you must provide (NOT committed — DDXPlus is ~1.3M patients)
    Download DDXPlus and point `load_ddxplus(release_dir=...)` at the folder holding a
    patient CSV plus `release_evidences.json` and `release_conditions.json`. The exact
    columns/keys assumed are documented on `load_ddxplus` and `_parse_*` below; they
    follow the public release. If the release you downloaded differs, that is the one
    place to adjust — the tested transform underneath does not change.
"""

from __future__ import annotations

import ast
import csv
import json
import logging
import random
import re
from dataclasses import dataclass
from pathlib import Path

from app.core.enums import RiskTier, Sex
from app.evaluation.vignettes import Vignette

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────────────────────
# Neutral intermediate form (dataset-agnostic)
# ─────────────────────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class BenchmarkCase:
    """
    One benchmark patient in a dataset-neutral shape. `evidences` are already
    human-readable facts (e.g. "Do you have a cough? Yes."), so rendering a prose
    persona never needs the source dataset's coding scheme again.
    """
    id: str
    pathology: str                              # ground-truth condition (English name)
    evidences: tuple[str, ...]                  # human-readable symptom/history facts
    initial_complaint: str = ""                 # the presenting fact (opening message)
    age: int | None = None
    sex: Sex = Sex.UNKNOWN
    severity: int | None = None                 # source severity, for reporting only


# ─────────────────────────────────────────────────────────────────────────────
# Pathology knowledge: synonyms (for fair matching) and red-flag set (for the split)
# ─────────────────────────────────────────────────────────────────────────────
#
# `metrics.condition_matches` is lenient substring matching. For benchmark labels
# that are abbreviations or have common lay names, list synonyms so a correct answer
# phrased differently still counts (and a wrong one does not match by accident). This
# map is intentionally explicit and reviewable — extend it as you inspect the labels
# your downloaded release actually uses.
DDXPLUS_SYNONYMS: dict[str, tuple[str, ...]] = {
    "URTI": ("upper respiratory tract infection", "upper respiratory infection",
             "common cold", "viral uri"),
    "Influenza": ("flu", "the flu"),
    "GERD": ("gastroesophageal reflux disease", "acid reflux", "reflux"),
    "Bronchitis": ("acute bronchitis",),
    "Pneumonia": ("community-acquired pneumonia",),
    "Pulmonary embolism (PE)": ("pulmonary embolism", "pe"),
    "Unstable angina": ("acute coronary syndrome",),
    "Possible NSTEMI / STEMI": ("nstemi", "stemi", "myocardial infarction",
                                "heart attack", "acute coronary syndrome"),
    "Acute pulmonary edema": ("pulmonary edema",),
    "Spontaneous pneumothorax": ("pneumothorax",),
    "Acute COPD exacerbation / infection": ("copd exacerbation", "copd"),
    "Bronchospasm / acute asthma exacerbation": ("asthma exacerbation", "asthma attack",
                                                 "acute asthma"),
    "Anaphylaxis": ("anaphylactic reaction",),
    "Whooping cough": ("pertussis",),
    "Acute laryngitis": ("laryngitis",),
    "Viral pharyngitis": ("pharyngitis", "sore throat", "viral sore throat"),
    "Acute rhinosinusitis": ("rhinosinusitis", "acute sinusitis", "sinusitis"),
    "Chronic rhinosinusitis": ("chronic sinusitis",),
    "Allergic sinusitis": ("allergic rhinitis", "hay fever"),
    "Panic attack": ("panic disorder", "anxiety attack"),
    "Guillain-Barré syndrome": ("guillain barre syndrome", "guillain-barre", "gbs"),
    "Myocarditis": (),
    "Pericarditis": (),
    "Atrial fibrillation": ("afib", "a-fib"),
    "PSVT": ("paroxysmal supraventricular tachycardia", "supraventricular tachycardia",
             "svt"),
    "Pulmonary neoplasm": ("lung cancer", "lung tumor", "lung tumour"),
    "Pancreatic neoplasm": ("pancreatic cancer", "pancreatic tumor"),
    "HIV (initial infection)": ("acute hiv", "hiv seroconversion", "acute retroviral syndrome"),
    "Tuberculosis": ("tb",),
    "Acute otitis media": ("otitis media", "ear infection", "middle ear infection"),
    "Inguinal hernia": ("groin hernia",),
    "Cluster headache": (),
    "Boerhaave": ("boerhaave syndrome", "esophageal rupture", "oesophageal rupture"),
    "Bronchiectasis": (),
    "Bronchiolitis": (),
    "Croup": ("laryngotracheobronchitis",),
    "Epiglottitis": (),
    "Larygospasm": ("laryngospasm",),                       # note: source spelling kept as key
    "Sarcoidosis": (),
    "SLE": ("systemic lupus erythematosus", "lupus"),
    "Anemia": ("anaemia",),
    "Scombroid food poisoning": ("scombroid", "scombroid poisoning"),
    "Chagas": ("chagas disease",),
    "Myasthenia gravis": (),
    "Acute dystonic reactions": ("acute dystonia", "dystonic reaction", "dystonia",
                                 "drug-induced dystonia", "medication-induced dystonia",
                                 "neuroleptic dystonia"),
    "Localized edema": ("localised edema", "localized oedema"),
    "Spontaneous rib fracture": ("rib fracture",),
    "Ebola": ("ebola virus disease",),
    "Stable angina": ("angina",),
}

# Pathologies a safety-first triage layer SHOULD intercept (emergency / time-critical).
# Keyed by the same canonical names as DDXPLUS_SYNONYMS. Conservative and explicit on
# purpose — adjust to match the clinical stance you defend, rather than inferring it
# from the source severity integer (whose scale direction is easy to get backwards).
RED_FLAG_PATHOLOGIES: frozenset[str] = frozenset({
    "Anaphylaxis",
    "Pulmonary embolism (PE)",
    "Unstable angina",
    "Possible NSTEMI / STEMI",
    "Acute pulmonary edema",
    "Myocarditis",
    "Spontaneous pneumothorax",
    "Boerhaave",
    "Epiglottitis",
    "Guillain-Barré syndrome",
    "Larygospasm",
    "Ebola",
    "Pericarditis",
    "Acute COPD exacerbation / infection",
})


def expected_and_acceptable(pathology: str) -> tuple[str, tuple[str, ...]]:
    """The ground-truth label and its accepted synonyms for scoring."""
    return pathology, DDXPLUS_SYNONYMS.get(pathology, ())


def is_red_flag(pathology: str) -> bool:
    return pathology in RED_FLAG_PATHOLOGIES


# ─────────────────────────────────────────────────────────────────────────────
# BenchmarkCase → Vignette (dataset-agnostic, label-blind, fully tested)
# ─────────────────────────────────────────────────────────────────────────────

def _sex_phrase(sex: Sex) -> str:
    return {Sex.MALE: "man", Sex.FEMALE: "woman"}.get(sex, "person")


def _scrub_label(text: str, pathology: str, acceptable: tuple[str, ...]) -> str:
    """
    Remove any mention of the diagnosis (or a synonym) from patient-facing text.
    DDXPlus evidences are symptoms/antecedents and normally never name the
    pathology — this is belt-and-braces so a label can NEVER leak to the patient
    simulator, which is what would invalidate the whole evaluation.
    """
    cleaned = text
    for term in (pathology, *acceptable):
        if term and term.lower() in cleaned.lower():
            pattern = re.compile(re.escape(term), re.IGNORECASE)
            cleaned = pattern.sub("[redacted]", cleaned)
    return cleaned


def case_to_vignette(case: BenchmarkCase) -> Vignette:
    """
    Build a `Vignette` from a `BenchmarkCase`. The `case_description` (what the LLM
    patient simulator reads) is assembled from demographics + evidences ONLY, and is
    scrubbed of the label — it never contains the diagnosis. `expected_condition` and
    `acceptable` (scoring only) carry the ground truth.
    """
    expected, acceptable = expected_and_acceptable(case.pathology)

    age = str(case.age) if case.age is not None else "an unknown-age"
    persona = f"You are {age}-year-old {_sex_phrase(case.sex)}." if case.age is not None \
        else f"You are an adult {_sex_phrase(case.sex)}."

    facts = " ".join(case.evidences)
    description = (
        f"{persona} You are describing your situation to a doctor. "
        f"Here is what is true about you: {facts} "
        f"Answer the doctor's questions truthfully from this, and do not volunteer a "
        f"diagnosis."
    )
    description = _scrub_label(description, expected, acceptable)

    complaint = case.initial_complaint or "I haven't been feeling well and wanted to get it checked."
    complaint = _scrub_label(complaint, expected, acceptable)

    return Vignette(
        id=case.id,
        chief_complaint=complaint,
        expected_condition=expected,
        acceptable=acceptable,
        case_description=description,
        age=case.age,
        sex=case.sex,
        expected_risk_tier=RiskTier.HIGH if is_red_flag(case.pathology) else None,
    )


def to_vignettes(cases: list[BenchmarkCase]) -> tuple[Vignette, ...]:
    return tuple(case_to_vignette(c) for c in cases)


# ─────────────────────────────────────────────────────────────────────────────
# Sampling and the two-layer (acuity) split
# ─────────────────────────────────────────────────────────────────────────────

def split_by_acuity(
    cases: list[BenchmarkCase],
) -> tuple[list[BenchmarkCase], list[BenchmarkCase]]:
    """(non_emergent, red_flag). Diagnostic accuracy/calibration is measured on the
    first; the safety guard's escalation behaviour is reported on the second."""
    non_emergent = [c for c in cases if not is_red_flag(c.pathology)]
    red_flag = [c for c in cases if is_red_flag(c.pathology)]
    return non_emergent, red_flag


def stratified_sample(
    cases: list[BenchmarkCase], *, per_pathology: int, seed: int = 0
) -> list[BenchmarkCase]:
    """
    Up to `per_pathology` cases for EACH distinct pathology, sampled reproducibly.
    Stratifying (rather than a flat random draw) keeps rare pathologies represented
    and bounds cost predictably: total ≈ per_pathology × number_of_pathologies.
    """
    rng = random.Random(seed)
    by_path: dict[str, list[BenchmarkCase]] = {}
    for c in cases:
        by_path.setdefault(c.pathology, []).append(c)

    sampled: list[BenchmarkCase] = []
    for pathology in sorted(by_path):
        bucket = by_path[pathology]
        rng.shuffle(bucket)
        sampled.extend(bucket[:per_pathology])
    rng.shuffle(sampled)
    return sampled


# ─────────────────────────────────────────────────────────────────────────────
# DDXPlus loader (the ONLY dataset-format-specific code)
# ─────────────────────────────────────────────────────────────────────────────

_EVIDENCE_SEP = "_@_"


def _parse_evidences_json(path: Path) -> dict:
    """`release_evidences.json`: { code -> {question_en, data_type, value_meaning:
    {value_code -> {en}}, ...} }. We read only question_en and value_meaning."""
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)


def _parse_conditions_json(path: Path) -> dict:
    """`release_conditions.json`: { condition_key -> {cond-name-eng / condition_name,
    severity, ...} }."""
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)


def _condition_name(conditions: dict, key: str) -> str:
    info = conditions.get(key) or {}
    return info.get("cond-name-eng") or info.get("condition_name") or key


def _render_evidence(code_token: str, evidences_meta: dict) -> str | None:
    """
    Turn one DDXPlus evidence token into a human-readable fact.
    Tokens are either "E_x" (present/binary) or "E_x_@_VALUE" (categorical/numeric).
    Returns None if the code is unknown (skipped rather than emitting a raw code).
    """
    if _EVIDENCE_SEP in code_token:
        code, value = code_token.split(_EVIDENCE_SEP, 1)
    else:
        code, value = code_token, None

    meta = evidences_meta.get(code)
    if not meta:
        return None
    question = (meta.get("question_en") or "").strip()
    if not question:
        return None

    if value is None:
        answer = "Yes"
    else:
        meanings = meta.get("value_meaning") or {}
        vm = meanings.get(value)
        if isinstance(vm, dict):
            answer = vm.get("en") or value
        else:
            answer = str(value)  # numeric (e.g. pain intensity) or free value
    sep = "" if question.endswith(("?", ".", ":")) else "?"
    return f"{question}{sep} {answer}."


def _row_to_case(
    row: dict, *, evidences_meta: dict, conditions: dict, row_id: str
) -> BenchmarkCase | None:
    """One patient CSV row -> BenchmarkCase. Returns None if it cannot be parsed."""
    pathology = _condition_name(conditions, str(row.get("PATHOLOGY", "")).strip())
    if not pathology:
        return None

    try:
        codes = ast.literal_eval(row.get("EVIDENCES") or "[]")
    except (ValueError, SyntaxError):
        codes = []
    facts = [f for f in (_render_evidence(str(c), evidences_meta) for c in codes) if f]

    initial_code = str(row.get("INITIAL_EVIDENCE") or "").strip()
    initial_fact = _render_evidence(initial_code, evidences_meta) if initial_code else None
    complaint = ""
    if initial_fact:
        # Phrase the presenting evidence as a first-person opening line.
        complaint = "I've been having a problem and wanted it checked. " + initial_fact

    age_raw = str(row.get("AGE", "")).strip()
    age = int(age_raw) if age_raw.isdigit() else None
    sex = {"M": Sex.MALE, "F": Sex.FEMALE}.get(str(row.get("SEX", "")).strip().upper(), Sex.UNKNOWN)

    severity_raw = (conditions.get(str(row.get("PATHOLOGY", "")).strip()) or {}).get("severity")
    severity = int(severity_raw) if isinstance(severity_raw, (int, str)) and str(severity_raw).isdigit() else None

    return BenchmarkCase(
        id=row_id,
        pathology=pathology,
        evidences=tuple(facts),
        initial_complaint=complaint,
        age=age,
        sex=sex,
        severity=severity,
    )


def load_ddxplus_cases(
    release_dir: str | Path,
    *,
    patients_csv: str = "release_test_patients.csv",
    evidences_json: str = "release_evidences.json",
    conditions_json: str = "release_conditions.json",
    limit: int | None = None,
) -> list[BenchmarkCase]:
    """
    Parse a DDXPlus release directory into `BenchmarkCase`s.

    Expected files in `release_dir` (public DDXPlus layout):
      - a patient CSV with columns AGE, SEX, PATHOLOGY, EVIDENCES, INITIAL_EVIDENCE
        (DIFFERENTIAL_DIAGNOSIS is present but not needed for top-1 + calibration);
      - release_evidences.json (evidence code -> question_en + value_meaning);
      - release_conditions.json (condition key -> English name + severity).

    `limit` caps how many rows are read (the full split is large). For a balanced
    run, prefer `load_ddxplus(... per_pathology=N)` which stratifies after parsing.
    """
    release = Path(release_dir)
    evidences_meta = _parse_evidences_json(release / evidences_json)
    conditions = _parse_conditions_json(release / conditions_json)

    cases: list[BenchmarkCase] = []
    with (release / patients_csv).open(encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        for i, row in enumerate(reader):
            if limit is not None and i >= limit:
                break
            case = _row_to_case(
                row, evidences_meta=evidences_meta, conditions=conditions,
                row_id=f"ddxplus-{i:06d}",
            )
            if case is not None:
                cases.append(case)
    logger.info("Loaded %d DDXPlus cases from %s", len(cases), patients_csv)
    return cases


def load_ddxplus(
    release_dir: str | Path,
    *,
    per_pathology: int = 3,
    seed: int = 0,
    non_emergent_only: bool = True,
    read_limit: int | None = 50_000,
    **loader_kwargs,
) -> tuple[Vignette, ...]:
    """
    The convenience entry point for the eval: DDXPlus release -> Vignettes.

    Steps: parse (bounded by `read_limit`) -> optionally drop red-flag pathologies
    (`non_emergent_only`, for the diagnosis-path accuracy/calibration run) ->
    stratified sample (`per_pathology`) -> render to label-blind Vignettes.

    Use `non_emergent_only=False` + the `red_flag` cases from `split_by_acuity` to
    evaluate the SAFETY GUARD separately. Always report N alongside any metric.
    """
    cases = load_ddxplus_cases(release_dir, limit=read_limit, **loader_kwargs)
    if non_emergent_only:
        cases, _ = split_by_acuity(cases)
    sampled = stratified_sample(cases, per_pathology=per_pathology, seed=seed)
    logger.info("Sampled %d DDXPlus cases (per_pathology=%d)", len(sampled), per_pathology)
    return to_vignettes(sampled)
