"""
build_openworld_kb.py
----------------------
Assemble the OPEN-WORLD curated KB (data/kb_openworld.json) from three hand-authored
groups so the naive-Bayes ranker must discriminate the true DDXPlus condition against a
realistic field of ~180 diseases instead of only the 36 answers:

  (a) the 36 curated non-emergent DDXPlus conditions, copied POSITIVES-ONLY from
      data/kb_curated.json (the 'atypical'/negatives field is dropped — it netted neutral);
  (b) the 13 emergent DDXPlus conditions, so the KB covers all 49 DDXPlus pathologies
      (these are filtered out of the 108-case eval by non_emergent_only=True, so they do
      not change the score — they only complete the KB and add competitors);
  (c) ~110 clinically-adjacent DISTRACTOR diseases, authored from clinical knowledge (NOT
      the noise in data/diseases/*.json, which is used only as a name list). Each is chosen
      to SHARE symptoms with the 49 so it is a genuine competitor, and named so the lenient
      substring matcher (condition_matches) can never score it as one of the 36 tested
      labels or their synonyms (no '...pneumonia', '...anemia', '...angina', 'asthma',
      'reflux', '...pharyngitis', 'Ventricular tachycardia' (collides with PSVT's
      'supraventricular tachycardia'), etc.).

All probabilities are P(symptom | disease): cardinal ~0.8-0.95, common ~0.4-0.7,
occasional ~0.15-0.4. Vocabulary is REUSED from the 36 wherever clinically real so the
Bayes math stays comparable; new terms are added only for features the 36 never needed.

    set PYTHONUTF8=1
    python build_openworld_kb.py
"""
from __future__ import annotations

import json
from pathlib import Path

SRC = "data/kb_curated.json"
OUT = "data/kb_openworld.json"

# ─────────────────────────────────────────────────────────────────────────────
# (b) The 13 emergent DDXPlus conditions (completes all 49). Names MUST match the
#     DDXPlus labels (incl. the source's 'Larygospasm' spelling) so they would score.
# ─────────────────────────────────────────────────────────────────────────────
EMERGENT: dict[str, dict] = {
    # NOTE: "Pulmonary embolism" is already one of the curated 36 (a known name-mismatch
    # with RED_FLAG_PATHOLOGIES' "Pulmonary embolism (PE)"), so it is NOT repeated here.
    "Possible NSTEMI / STEMI": {"category": "cardiac_ischemic", "symptoms": {
        "chest_pressure": 0.85, "radiation_to_arm_jaw": 0.6, "sweating": 0.6, "dyspnea": 0.5,
        "nausea": 0.5, "prolonged_chest_pain": 0.6, "not_relieved_by_rest": 0.6, "cardiac_risk_factors": 0.6,
        "sudden_onset": 0.6, "fear_of_dying": 0.3}},
    "Unstable angina": {"category": "cardiac_ischemic", "symptoms": {
        "chest_pressure": 0.8, "rest_pain": 0.6, "crescendo_pattern": 0.6, "radiation_to_arm_jaw": 0.5,
        "dyspnea": 0.5, "sweating": 0.4, "cardiac_risk_factors": 0.6, "not_relieved_by_rest": 0.5,
        "prolonged_chest_pain": 0.4}},
    "Acute pulmonary edema": {"category": "cardiac", "symptoms": {
        "sudden_dyspnea": 0.85, "worse_lying_down": 0.7, "paroxysmal_nocturnal_dyspnea": 0.6, "crackles": 0.7,
        "frothy_sputum": 0.5, "tachycardia": 0.6, "anxiety": 0.5, "leg_swelling": 0.4, "hypoxia": 0.5}},
    "Myocarditis": {"category": "cardiac", "symptoms": {
        "chest_pain": 0.6, "dyspnea": 0.6, "fatigue": 0.6, "palpitations": 0.5, "recent_uri": 0.6,
        "fever": 0.4, "tachycardia": 0.5, "exercise_intolerance": 0.5}},
    "Pericarditis": {"category": "cardiac", "symptoms": {
        "pleuritic_chest_pain": 0.8, "worse_lying_down": 0.7, "relieved_sitting_forward": 0.7, "chest_pain": 0.6,
        "recent_uri": 0.5, "fever": 0.4, "dyspnea": 0.4, "radiation_to_trapezius": 0.3}},
    "Spontaneous pneumothorax": {"category": "respiratory", "symptoms": {
        "sudden_dyspnea": 0.8, "pleuritic_chest_pain": 0.8, "sudden_onset": 0.8, "reduced_breath_sounds": 0.6,
        "tachycardia": 0.5, "tall_thin_male": 0.4, "dry_cough": 0.3, "chest_pain": 0.6}},
    "Boerhaave": {"category": "gastrointestinal", "symptoms": {
        "chest_pain": 0.7, "vomiting": 0.7, "after_forceful_vomiting": 0.7, "epigastric_pain": 0.6,
        "dyspnea": 0.5, "subcutaneous_emphysema": 0.4, "tachycardia": 0.5, "sweating": 0.4}},
    "Anaphylaxis": {"category": "allergic", "symptoms": {
        "trigger_exposure": 0.8, "urticaria": 0.7, "dyspnea": 0.7, "wheezing": 0.6, "throat_tightness": 0.7,
        "hypotension": 0.6, "angioedema": 0.6, "rapid_onset_after_exposure": 0.8, "allergy_history": 0.5}},
    "Epiglottitis": {"category": "ent", "symptoms": {
        "sore_throat": 0.8, "drooling": 0.7, "pain_swallowing": 0.8, "high_fever": 0.7, "muffled_voice": 0.6,
        "stridor": 0.6, "respiratory_distress": 0.5, "sudden_onset": 0.6, "tripod_position": 0.4}},
    "Guillain-Barré syndrome": {"category": "neurological", "symptoms": {
        "ascending_weakness": 0.85, "muscle_weakness": 0.8, "areflexia": 0.7, "recent_uri": 0.6,
        "paresthesia": 0.7, "progressive_over_days": 0.7, "difficulty_swallowing": 0.3, "facial_weakness": 0.3}},
    "Larygospasm": {"category": "respiratory", "symptoms": {
        "sudden_dyspnea": 0.8, "stridor": 0.7, "voice_loss": 0.5, "choking_sensation": 0.7, "throat_tightness": 0.6,
        "trigger_exposure": 0.5, "sudden_onset": 0.8, "resolves_within_hours": 0.5}},
    "Ebola": {"category": "infectious_systemic", "symptoms": {
        "fever": 0.9, "fatigue": 0.8, "myalgia": 0.7, "headache": 0.7, "vomiting": 0.6, "diarrhea": 0.6,
        "bleeding": 0.4, "endemic_exposure": 0.7, "sore_throat": 0.5, "anorexia": 0.6}},
    "Acute COPD exacerbation / infection": {"category": "respiratory_obstructive", "symptoms": {
        "dyspnea": 0.85, "productive_cough": 0.8, "wheezing": 0.6, "chronic_cough": 0.6, "smoking_history": 0.8,
        "chest_tightness": 0.5, "older_age": 0.6, "purulent_sputum": 0.5, "prolonged_expiration": 0.5}},
}

# ─────────────────────────────────────────────────────────────────────────────
# (c) ~110 clinically-adjacent distractors. Authored to share symptoms with the 49.
# ─────────────────────────────────────────────────────────────────────────────
DISTRACTORS: dict[str, dict] = {
    # ── Respiratory (compete with pneumonia / bronchitis / asthma / PE / TB / lung ca) ──
    "Pleural effusion": {"category": "respiratory", "symptoms": {
        "dyspnea": 0.8, "pleuritic_chest_pain": 0.6, "dry_cough": 0.5, "reduced_breath_sounds": 0.6,
        "fatigue": 0.4, "orthopnea": 0.4, "chest_discomfort": 0.4}},
    "Atelectasis": {"category": "respiratory", "symptoms": {
        "dyspnea": 0.7, "reduced_breath_sounds": 0.6, "cough": 0.5, "low_grade_fever": 0.3,
        "tachypnea": 0.4, "chest_discomfort": 0.3, "hypoxia": 0.4}},
    "Lung abscess": {"category": "respiratory_infection", "symptoms": {
        "productive_cough": 0.8, "fever": 0.7, "foul_smelling_sputum": 0.6, "weight_loss": 0.5,
        "night_sweats": 0.4, "pleuritic_chest_pain": 0.5, "fatigue": 0.5, "hemoptysis": 0.3}},
    "Emphysema": {"category": "respiratory_chronic", "symptoms": {
        "dyspnea": 0.85, "chronic_cough": 0.6, "smoking_history": 0.8, "prolonged_expiration": 0.6,
        "wheezing": 0.5, "barrel_chest": 0.4, "exercise_intolerance": 0.6, "older_age": 0.5}},
    "Idiopathic pulmonary fibrosis": {"category": "respiratory_chronic", "symptoms": {
        "dyspnea_on_exertion": 0.85, "dry_cough": 0.7, "chronic_cough_months": 0.7, "crackles": 0.7,
        "fatigue": 0.5, "weight_loss": 0.3, "older_age": 0.6, "clubbing": 0.4}},
    "Pulmonary hypertension": {"category": "vascular", "symptoms": {
        "dyspnea_on_exertion": 0.8, "fatigue": 0.6, "exercise_intolerance": 0.6, "syncope": 0.4,
        "leg_swelling": 0.5, "chest_discomfort": 0.4, "palpitations": 0.3}},
    "Cystic fibrosis": {"category": "respiratory_chronic", "symptoms": {
        "chronic_productive_cough": 0.8, "recurrent_infections": 0.8, "large_volume_sputum": 0.6,
        "dyspnea": 0.5, "weight_loss": 0.4, "child_age": 0.5, "chronic_cough_months": 0.7}},
    "Legionnaires disease": {"category": "respiratory_infection", "symptoms": {
        "high_fever": 0.8, "dry_cough": 0.6, "dyspnea": 0.6, "myalgia": 0.6, "headache": 0.5,
        "diarrhea": 0.5, "confusion": 0.4, "malaise": 0.6}},
    "Pneumoconiosis": {"category": "respiratory_chronic", "symptoms": {
        "dyspnea_on_exertion": 0.7, "chronic_cough": 0.6, "occupational_exposure": 0.7, "fatigue": 0.4,
        "chest_discomfort": 0.3, "older_age": 0.5}},
    # NB: no "Obstructive sleep apnea" distractor — "**sle**ep" contains "sle", which is
    # the normalized form of the 3-letter expected label "SLE" → would mis-score lupus cases.
    "Pleurisy": {"category": "respiratory", "symptoms": {
        "pleuritic_chest_pain": 0.85, "pain_worse_with_breathing": 0.8, "dry_cough": 0.4,
        "dyspnea": 0.4, "recent_uri": 0.4, "low_grade_fever": 0.3}},

    # ── Cardiac (compete with angina / AF / PSVT / pericarditis / MI / PE) ──
    "Congestive heart failure": {"category": "cardiac", "symptoms": {
        "dyspnea_on_exertion": 0.8, "orthopnea": 0.7, "paroxysmal_nocturnal_dyspnea": 0.6, "leg_swelling": 0.7,
        "fatigue": 0.6, "exercise_intolerance": 0.6, "crackles": 0.5, "older_age": 0.6, "weight_gain": 0.4}},
    "Dilated cardiomyopathy": {"category": "cardiac", "symptoms": {
        "dyspnea": 0.7, "fatigue": 0.6, "leg_swelling": 0.5, "palpitations": 0.5, "exercise_intolerance": 0.6,
        "orthopnea": 0.5, "chest_discomfort": 0.3, "syncope": 0.3}},
    "Aortic stenosis": {"category": "cardiac", "symptoms": {
        "exertional_chest_pain": 0.6, "syncope": 0.5, "dyspnea_on_exertion": 0.7, "exercise_intolerance": 0.6,
        "older_age": 0.7, "dizziness": 0.4, "fatigue": 0.4}},
    "Mitral regurgitation": {"category": "cardiac", "symptoms": {
        "dyspnea_on_exertion": 0.6, "fatigue": 0.5, "palpitations": 0.5, "orthopnea": 0.4,
        "exercise_intolerance": 0.5, "leg_swelling": 0.3}},
    # NB: no "Atrial flutter" distractor — "flu**tter**" contains the substring "flu",
    # which is an Influenza synonym, so the lenient matcher would mis-score Influenza cases.
    "Cardiac arrhythmia": {"category": "cardiac_arrhythmia", "symptoms": {
        "palpitations": 0.8, "dizziness": 0.5, "dyspnea": 0.4, "chest_discomfort": 0.4, "syncope": 0.4,
        "fatigue": 0.4, "irregular_pulse": 0.5}},
    "Abdominal aortic aneurysm": {"category": "vascular", "symptoms": {
        "abdominal_pain": 0.6, "back_pain": 0.6, "pulsatile_abdominal_mass": 0.5, "older_age": 0.7,
        "smoking_history": 0.6, "flank_pain": 0.4, "syncope": 0.2}},
    "Aortic dissection": {"category": "vascular", "symptoms": {
        "sudden_onset": 0.8, "tearing_chest_pain": 0.8, "back_pain": 0.7, "radiation_to_back": 0.6,
        "sweating": 0.5, "hypertension_history": 0.6, "syncope": 0.3, "chest_pain": 0.7}},
    "Deep vein thrombosis": {"category": "vascular", "symptoms": {
        "unilateral_swelling": 0.8, "leg_swelling": 0.8, "calf_pain": 0.7, "redness": 0.5,
        "skin_tightness": 0.4, "immobility_risk_factor": 0.6, "warmth": 0.5}},
    "Hypertensive crisis": {"category": "cardiac", "symptoms": {
        "headache": 0.6, "dyspnea": 0.4, "chest_discomfort": 0.4, "blurred_vision": 0.4,
        "dizziness": 0.4, "hypertension_history": 0.7, "epistaxis": 0.3}},
    "Coronary artery disease": {"category": "cardiac_ischemic", "symptoms": {
        "exertional_chest_pain": 0.6, "chest_pressure": 0.6, "dyspnea_on_exertion": 0.5,
        "cardiac_risk_factors": 0.7, "radiation_to_arm_jaw": 0.4, "older_age": 0.6, "fatigue": 0.3}},
    "Mitral valve prolapse": {"category": "cardiac", "symptoms": {
        "palpitations": 0.6, "atypical_chest_pain": 0.5, "anxiety": 0.4, "dizziness": 0.4,
        "fatigue": 0.4, "dyspnea": 0.3}},
    "Infective endocarditis": {"category": "infectious_systemic", "symptoms": {
        "fever": 0.8, "fatigue": 0.6, "night_sweats": 0.5, "weight_loss": 0.4, "myalgia": 0.4,
        "new_murmur": 0.4, "iv_drug_use": 0.3, "malaise": 0.5}},
    "Cardiac tamponade": {"category": "cardiac", "symptoms": {
        "dyspnea": 0.7, "tachycardia": 0.7, "chest_discomfort": 0.5, "hypotension": 0.5,
        "fatigue": 0.4, "jugular_venous_distension": 0.5, "syncope": 0.3}},

    # ── GI (compete with GERD / pancreatic ca / hernia / Boerhaave) ──
    "Peptic ulcer disease": {"category": "gastrointestinal", "symptoms": {
        "epigastric_pain": 0.8, "burning_stomach_pain": 0.7, "worse_after_meals": 0.5, "nausea": 0.5,
        "bloating": 0.4, "relieved_by_antacid": 0.5, "melena": 0.3, "anorexia": 0.3}},
    "Gastritis": {"category": "gastrointestinal", "symptoms": {
        "epigastric_pain": 0.7, "nausea": 0.6, "bloating": 0.5, "anorexia": 0.4, "worse_after_meals": 0.4,
        "vomiting": 0.3, "early_satiety": 0.3}},
    "Acute cholecystitis": {"category": "gastrointestinal", "symptoms": {
        "right_upper_quadrant_pain": 0.85, "fever": 0.6, "nausea": 0.6, "vomiting": 0.5, "murphy_sign": 0.6,
        "worse_after_fatty_meals": 0.6, "radiation_to_back": 0.3, "anorexia": 0.4}},
    "Cholelithiasis": {"category": "gastrointestinal", "symptoms": {
        "right_upper_quadrant_pain": 0.7, "worse_after_fatty_meals": 0.6, "nausea": 0.5, "bloating": 0.4,
        "epigastric_pain": 0.4, "intermittent_pain": 0.5}},
    "Acute pancreatitis": {"category": "gastrointestinal", "symptoms": {
        "epigastric_pain": 0.85, "radiation_to_back": 0.7, "nausea": 0.7, "vomiting": 0.7,
        "worse_after_meals": 0.4, "alcohol_use": 0.5, "abdominal_distension": 0.4, "fever": 0.3}},
    "Appendicitis": {"category": "gastrointestinal", "symptoms": {
        "right_lower_quadrant_pain": 0.85, "migrating_periumbilical_pain": 0.6, "anorexia": 0.7, "nausea": 0.6,
        "low_grade_fever": 0.5, "rebound_tenderness": 0.5, "vomiting": 0.4}},
    "Viral hepatitis": {"category": "infectious_systemic", "symptoms": {
        "jaundice": 0.6, "fatigue": 0.7, "anorexia": 0.6, "nausea": 0.6, "dark_urine": 0.6,
        "right_upper_quadrant_pain": 0.5, "low_grade_fever": 0.4, "myalgia": 0.4}},
    "Liver cirrhosis": {"category": "gastrointestinal", "symptoms": {
        "fatigue": 0.6, "jaundice": 0.5, "abdominal_distension": 0.6, "leg_swelling": 0.5, "anorexia": 0.5,
        "weight_loss": 0.4, "easy_bruising": 0.4, "alcohol_use": 0.5}},
    "Irritable bowel syndrome": {"category": "gastrointestinal", "symptoms": {
        "abdominal_pain": 0.8, "bloating": 0.7, "altered_bowel_habit": 0.7, "relieved_by_defecation": 0.6,
        "diarrhea": 0.4, "constipation": 0.4, "chronic_symptoms": 0.6}},
    "Viral gastroenteritis": {"category": "infectious_gi", "symptoms": {
        "diarrhea": 0.85, "nausea": 0.7, "vomiting": 0.7, "abdominal_pain": 0.6, "low_grade_fever": 0.4,
        "malaise": 0.5, "anorexia": 0.5, "myalgia": 0.3}},
    "Esophagitis": {"category": "gastrointestinal", "symptoms": {
        "pain_swallowing": 0.7, "difficulty_swallowing": 0.6, "retrosternal_burning": 0.6, "chest_discomfort": 0.4,
        "regurgitation": 0.4, "worse_after_meals": 0.3}},
    "Achalasia": {"category": "gastrointestinal", "symptoms": {
        "difficulty_swallowing": 0.85, "regurgitation": 0.6, "chest_discomfort": 0.4, "weight_loss": 0.5,
        "worse_lying_down": 0.4, "pain_swallowing": 0.3}},
    "Hiatal hernia": {"category": "gastrointestinal", "symptoms": {
        "heartburn": 0.6, "regurgitation": 0.5, "chest_discomfort": 0.4, "worse_lying_down": 0.5,
        "worse_after_meals": 0.4, "difficulty_swallowing": 0.2}},
    "Diverticulitis": {"category": "gastrointestinal", "symptoms": {
        "left_lower_quadrant_pain": 0.8, "fever": 0.6, "altered_bowel_habit": 0.5, "nausea": 0.4,
        "anorexia": 0.4, "abdominal_pain": 0.6, "older_age": 0.5}},
    "Small bowel obstruction": {"category": "gastrointestinal", "symptoms": {
        "abdominal_pain": 0.8, "abdominal_distension": 0.7, "vomiting": 0.7, "constipation": 0.6,
        "nausea": 0.6, "prior_surgery": 0.5, "bloating": 0.5}},
    "Colorectal cancer": {"category": "neoplasm", "symptoms": {
        "altered_bowel_habit": 0.6, "bloody_stool": 0.5, "weight_loss": 0.6, "fatigue": 0.5, "older_age": 0.7,
        "abdominal_pain": 0.4, "anorexia": 0.4, "iron_deficiency": 0.4}},
    "Gastric cancer": {"category": "neoplasm", "symptoms": {
        "epigastric_pain": 0.6, "weight_loss": 0.7, "anorexia": 0.6, "early_satiety": 0.5, "nausea": 0.5,
        "melena": 0.3, "older_age": 0.6, "fatigue": 0.5}},
    "Mesenteric ischemia": {"category": "gastrointestinal", "symptoms": {
        "abdominal_pain": 0.8, "pain_out_of_proportion": 0.6, "nausea": 0.5, "vomiting": 0.5, "older_age": 0.6,
        "bloody_stool": 0.3, "cardiac_risk_factors": 0.4}},
    "Inflammatory bowel disease": {"category": "gastrointestinal", "symptoms": {
        "chronic_diarrhea": 0.7, "abdominal_pain": 0.7, "bloody_stool": 0.5, "weight_loss": 0.5,
        "fatigue": 0.5, "low_grade_fever": 0.3, "chronic_symptoms": 0.6}},

    # ── Neuro (compete with cluster headache / dystonia / MG / panic) ──
    "Migraine": {"category": "headache", "symptoms": {
        "throbbing_headache": 0.8, "unilateral_headache": 0.6, "photophobia": 0.7, "phonophobia": 0.6,
        "nausea": 0.6, "aura": 0.3, "worse_with_activity": 0.5, "female": 0.6}},
    "Tension headache": {"category": "headache", "symptoms": {
        "bilateral_headache": 0.8, "band_like_pressure": 0.7, "mild_to_moderate_pain": 0.6, "neck_tension": 0.5,
        "stress_related": 0.5, "no_nausea": 0.4}},
    "Bacterial meningitis": {"category": "infectious_neuro", "symptoms": {
        "headache": 0.8, "neck_stiffness": 0.8, "high_fever": 0.8, "photophobia": 0.6, "altered_mental_status": 0.5,
        "nausea": 0.5, "rash": 0.3, "sudden_onset": 0.6}},
    "Subarachnoid hemorrhage": {"category": "neuro_vascular", "symptoms": {
        "thunderclap_headache": 0.85, "sudden_onset": 0.8, "worst_headache_of_life": 0.7, "neck_stiffness": 0.5,
        "nausea": 0.5, "photophobia": 0.4, "altered_mental_status": 0.4, "syncope": 0.3}},
    "Transient ischemic attack": {"category": "neuro_vascular", "symptoms": {
        "focal_neurological_deficit": 0.8, "sudden_onset": 0.8, "transient_symptoms": 0.8, "facial_droop": 0.4,
        "slurred_speech": 0.4, "unilateral_weakness": 0.5, "older_age": 0.6, "cardiac_risk_factors": 0.5}},
    "Ischemic stroke": {"category": "neuro_vascular", "symptoms": {
        "focal_neurological_deficit": 0.85, "sudden_onset": 0.8, "facial_droop": 0.6, "slurred_speech": 0.6,
        "unilateral_weakness": 0.7, "older_age": 0.6, "cardiac_risk_factors": 0.5, "vision_loss": 0.3}},
    "Benign paroxysmal positional vertigo": {"category": "neurological", "symptoms": {
        "vertigo": 0.85, "triggered_by_head_movement": 0.8, "brief_episodes": 0.7, "nausea": 0.5,
        "nystagmus": 0.5, "dizziness": 0.6}},
    "Bell palsy": {"category": "neurological", "symptoms": {
        "facial_weakness": 0.85, "unilateral_facial_droop": 0.8, "inability_to_close_eye": 0.6, "recent_uri": 0.4,
        "ear_discomfort": 0.3, "altered_taste": 0.3, "sudden_onset": 0.6}},
    "Multiple sclerosis": {"category": "neurological", "symptoms": {
        "focal_neurological_deficit": 0.6, "fatigue": 0.6, "paresthesia": 0.6, "vision_loss": 0.4,
        "muscle_weakness": 0.5, "diplopia": 0.3, "gait_instability": 0.4, "female": 0.6, "relapsing_pattern": 0.6}},
    "Epilepsy": {"category": "neurological", "symptoms": {
        "seizure": 0.85, "loss_of_consciousness": 0.6, "postictal_confusion": 0.6, "tongue_biting": 0.4,
        "incontinence": 0.3, "convulsions": 0.6, "aura": 0.3}},
    "Parkinson disease": {"category": "neurological", "symptoms": {
        "tremor": 0.7, "bradykinesia": 0.7, "rigidity": 0.6, "gait_instability": 0.5, "older_age": 0.7,
        "masked_face": 0.4, "postural_instability": 0.4}},
    "Trigeminal neuralgia": {"category": "neurological", "symptoms": {
        "severe_unilateral_facial_pain": 0.85, "brief_episodes": 0.7, "triggered_by_touch": 0.6,
        "electric_shock_pain": 0.7, "facial_pain": 0.7}},
    "Giant cell arteritis": {"category": "autoimmune", "symptoms": {
        "headache": 0.7, "scalp_tenderness": 0.6, "jaw_claudication": 0.5, "vision_loss": 0.4, "older_age": 0.8,
        "temporal_pain": 0.6, "fatigue": 0.4, "weight_loss": 0.3}},
    "Vestibular neuritis": {"category": "neurological", "symptoms": {
        "vertigo": 0.85, "continuous_vertigo": 0.6, "nausea": 0.6, "vomiting": 0.5, "gait_instability": 0.5,
        "recent_uri": 0.4, "nystagmus": 0.5}},
    "Essential tremor": {"category": "neurological", "symptoms": {
        "tremor": 0.85, "action_tremor": 0.7, "worse_with_activity": 0.5, "improves_with_rest": 0.5,
        "family_history": 0.4, "older_age": 0.4}},

    # ── Infectious / systemic (compete with HIV / influenza / TB / Chagas / Ebola) ──
    "Infectious mononucleosis": {"category": "infectious_systemic", "symptoms": {
        "sore_throat": 0.8, "fatigue": 0.8, "lymphadenopathy": 0.7, "fever": 0.6, "tonsillar_exudate": 0.5,
        "splenomegaly": 0.4, "malaise": 0.6, "tender_cervical_nodes": 0.6}},
    "Dengue fever": {"category": "infectious_systemic", "symptoms": {
        "high_fever": 0.85, "severe_myalgia": 0.7, "retro_orbital_pain": 0.6, "headache": 0.7, "rash": 0.5,
        "endemic_exposure": 0.7, "fatigue": 0.6, "nausea": 0.4}},
    "Malaria": {"category": "infectious_systemic", "symptoms": {
        "cyclical_fever": 0.8, "chills": 0.7, "sweating": 0.6, "headache": 0.6, "myalgia": 0.5,
        "endemic_exposure": 0.8, "fatigue": 0.6, "nausea": 0.4, "anorexia": 0.4}},
    "COVID-19": {"category": "respiratory_infection", "symptoms": {
        "fever": 0.7, "dry_cough": 0.7, "fatigue": 0.6, "anosmia": 0.5, "ageusia": 0.4, "dyspnea": 0.5,
        "myalgia": 0.5, "sore_throat": 0.4, "headache": 0.4}},
    "Bacterial tonsillitis": {"category": "respiratory_infection", "symptoms": {
        "sore_throat": 0.85, "pain_swallowing": 0.7, "tonsillar_exudate": 0.7, "fever": 0.6,
        "tender_cervical_nodes": 0.6, "no_cough": 0.4, "headache": 0.3}},
    "Peritonsillar abscess": {"category": "ent", "symptoms": {
        "severe_sore_throat": 0.8, "muffled_voice": 0.6, "drooling": 0.5, "trismus": 0.5, "fever": 0.6,
        "unilateral_throat_pain": 0.6, "pain_swallowing": 0.7}},
    "Cellulitis": {"category": "infectious", "symptoms": {
        "redness": 0.85, "localized_swelling": 0.7, "warmth": 0.7, "skin_tenderness": 0.7, "fever": 0.4,
        "unilateral_swelling": 0.6, "recent_trigger": 0.3}},
    "Sepsis": {"category": "infectious_systemic", "symptoms": {
        "fever": 0.7, "tachycardia": 0.7, "tachypnea": 0.6, "altered_mental_status": 0.5, "hypotension": 0.5,
        "malaise": 0.6, "chills": 0.5}},
    "Typhoid fever": {"category": "infectious_systemic", "symptoms": {
        "prolonged_fever": 0.8, "headache": 0.6, "abdominal_pain": 0.5, "constipation": 0.4, "diarrhea": 0.4,
        "endemic_exposure": 0.7, "malaise": 0.6, "anorexia": 0.5}},
    "Lyme disease": {"category": "infectious_systemic", "symptoms": {
        "erythema_migrans": 0.6, "fatigue": 0.6, "myalgia": 0.5, "joint_pain": 0.5, "low_grade_fever": 0.5,
        "headache": 0.4, "tick_exposure": 0.6}},
    "Cytomegalovirus infection": {"category": "infectious_systemic", "symptoms": {
        "fever": 0.6, "fatigue": 0.7, "lymphadenopathy": 0.5, "myalgia": 0.4, "sore_throat": 0.4,
        "malaise": 0.5, "mononucleosis_like": 0.5}},
    # named "Rubeola" (the medical synonym for measles) — "mea**sle**s" contains "sle" (= SLE).
    "Rubeola": {"category": "infectious_systemic", "symptoms": {
        "fever": 0.8, "maculopapular_rash": 0.7, "cough": 0.6, "coryza": 0.6, "conjunctivitis": 0.5,
        "koplik_spots": 0.4, "malaise": 0.5}},
    "Varicella": {"category": "infectious_systemic", "symptoms": {
        "vesicular_rash": 0.85, "fever": 0.6, "itching": 0.7, "malaise": 0.5, "lesions_different_stages": 0.5,
        "headache": 0.3, "anorexia": 0.3}},
    "Septic arthritis": {"category": "infectious", "symptoms": {
        "joint_pain": 0.85, "joint_swelling": 0.8, "warmth": 0.6, "fever": 0.6, "reduced_range_of_motion": 0.6,
        "monoarticular": 0.6, "redness": 0.5}},
    "Osteomyelitis": {"category": "infectious", "symptoms": {
        "localized_bone_pain": 0.8, "fever": 0.5, "localized_swelling": 0.5, "warmth": 0.4, "redness": 0.4,
        "reduced_range_of_motion": 0.4, "recent_trigger": 0.3}},
    "Urinary tract infection": {"category": "infectious", "symptoms": {
        "dysuria": 0.85, "urinary_frequency": 0.7, "urinary_urgency": 0.6, "suprapubic_pain": 0.5,
        "hematuria": 0.3, "low_grade_fever": 0.3, "cloudy_urine": 0.5}},
    "Pyelonephritis": {"category": "infectious", "symptoms": {
        "flank_pain": 0.8, "high_fever": 0.7, "chills": 0.6, "dysuria": 0.6, "nausea": 0.5, "vomiting": 0.4,
        "urinary_frequency": 0.5, "costovertebral_tenderness": 0.6}},

    # ── ENT / allergic (compete with rhinosinusitis / otitis / laryngitis / allergic sinusitis) ──
    "Vasomotor rhinitis": {"category": "ent", "symptoms": {
        "nasal_congestion": 0.8, "rhinorrhea": 0.7, "postnasal_drip": 0.5, "triggered_by_irritants": 0.5,
        "sneezing": 0.4, "no_itching": 0.4}},
    "Nasal polyps": {"category": "ent", "symptoms": {
        "nasal_congestion": 0.8, "reduced_smell": 0.7, "postnasal_drip": 0.5, "rhinorrhea": 0.5,
        "facial_pressure": 0.3, "mouth_breathing": 0.4}},
    "Otitis externa": {"category": "ent", "symptoms": {
        "ear_pain": 0.85, "ear_discharge": 0.5, "ear_canal_itching": 0.5, "pain_with_ear_traction": 0.7,
        "hearing_reduced": 0.4, "recent_water_exposure": 0.5}},
    "Labyrinthitis": {"category": "ent", "symptoms": {
        "vertigo": 0.8, "hearing_reduced": 0.6, "tinnitus": 0.5, "nausea": 0.6, "recent_uri": 0.4,
        "gait_instability": 0.5, "nystagmus": 0.4}},
    "Laryngeal cancer": {"category": "neoplasm", "symptoms": {
        "hoarseness": 0.8, "persistent_symptoms_weeks": 0.7, "smoking_history": 0.7, "difficulty_swallowing": 0.4,
        "throat_irritation": 0.4, "weight_loss": 0.4, "older_age": 0.6, "neck_lump": 0.3}},
    "Eustachian tube dysfunction": {"category": "ent", "symptoms": {
        "ear_fullness": 0.8, "hearing_reduced": 0.5, "ear_popping": 0.6, "recent_uri": 0.5,
        "mild_ear_discomfort": 0.4, "nasal_congestion": 0.4}},

    # ── Rheum / autoimmune (compete with SLE / sarcoid / MG) ──
    "Rheumatoid arthritis": {"category": "autoimmune", "symptoms": {
        "joint_pain": 0.85, "symmetric_joint_swelling": 0.7, "morning_stiffness": 0.7, "fatigue": 0.5,
        "small_joint_involvement": 0.6, "female": 0.6, "low_grade_fever": 0.3}},
    "Polymyalgia rheumatica": {"category": "autoimmune", "symptoms": {
        "shoulder_girdle_pain": 0.8, "hip_girdle_pain": 0.6, "morning_stiffness": 0.7, "older_age": 0.8,
        "fatigue": 0.5, "low_grade_fever": 0.3, "weight_loss": 0.3}},
    "Fibromyalgia": {"category": "rheumatologic", "symptoms": {
        "widespread_pain": 0.85, "fatigue": 0.7, "sleep_disturbance": 0.6, "tender_points": 0.6,
        "cognitive_difficulty": 0.4, "female": 0.7, "chronic_symptoms": 0.7}},
    "ANCA vasculitis": {"category": "autoimmune", "symptoms": {
        "fatigue": 0.5, "weight_loss": 0.5, "joint_pain": 0.5, "hemoptysis": 0.3, "purulent_nasal_discharge": 0.3,
        "low_grade_fever": 0.4, "hematuria": 0.4, "rash": 0.3}},
    "Dermatomyositis": {"category": "autoimmune", "symptoms": {
        "proximal_muscle_weakness": 0.8, "heliotrope_rash": 0.5, "fatigue": 0.5, "difficulty_swallowing": 0.3,
        "joint_pain": 0.4, "muscle_weakness": 0.7, "photosensitivity": 0.3}},
    "Sjogren syndrome": {"category": "autoimmune", "symptoms": {
        "dry_eyes": 0.8, "dry_mouth": 0.8, "fatigue": 0.5, "joint_pain": 0.4, "female": 0.7,
        "dental_caries": 0.3, "parotid_swelling": 0.3}},
    "Ankylosing spondylitis": {"category": "autoimmune", "symptoms": {
        "chronic_back_pain": 0.8, "morning_stiffness": 0.7, "improves_with_activity": 0.6, "young_male": 0.5,
        "buttock_pain": 0.5, "reduced_spine_mobility": 0.5, "fatigue": 0.4}},
    "Gout": {"category": "rheumatologic", "symptoms": {
        "acute_monoarthritis": 0.8, "joint_swelling": 0.7, "severe_joint_pain": 0.8, "redness": 0.6,
        "great_toe_involvement": 0.6, "warmth": 0.6, "male": 0.6, "sudden_onset": 0.6}},
    "Scleroderma": {"category": "autoimmune", "symptoms": {  # not "Systemic sclerosis": "sy-stemi-c" matches the STEMI synonym
        "raynaud": 0.7, "skin_thickening": 0.7, "difficulty_swallowing": 0.4, "joint_pain": 0.4,
        "fatigue": 0.4, "female": 0.6, "heartburn": 0.4}},

    # ── Endocrine / metabolic (compete with anemia / AF / panic / fatigue) ──
    "Hyperthyroidism": {"category": "endocrine", "symptoms": {
        "palpitations": 0.7, "weight_loss": 0.6, "heat_intolerance": 0.7, "tremor": 0.5, "anxiety": 0.5,
        "sweating": 0.5, "tachycardia": 0.6, "exercise_intolerance": 0.4, "diarrhea": 0.3}},
    "Hypothyroidism": {"category": "endocrine", "symptoms": {
        "fatigue": 0.8, "cold_intolerance": 0.6, "weight_gain": 0.6, "constipation": 0.5, "dry_skin": 0.5,
        "hair_loss": 0.4, "bradycardia": 0.3, "depression": 0.3}},
    "Diabetic ketoacidosis": {"category": "endocrine", "symptoms": {
        "polyuria": 0.7, "polydipsia": 0.7, "nausea": 0.6, "vomiting": 0.5, "abdominal_pain": 0.5,
        "deep_breathing": 0.5, "altered_mental_status": 0.4, "fatigue": 0.6, "hyperglycemia": 0.7}},
    "Type 2 diabetes mellitus": {"category": "endocrine", "symptoms": {
        "polyuria": 0.6, "polydipsia": 0.6, "fatigue": 0.5, "weight_loss": 0.4, "blurred_vision": 0.4,
        "obesity": 0.5, "older_age": 0.5}},
    "Adrenal insufficiency": {"category": "endocrine", "symptoms": {
        "fatigue": 0.8, "weight_loss": 0.6, "anorexia": 0.5, "dizziness": 0.5, "nausea": 0.4,
        "hyperpigmentation": 0.4, "salt_craving": 0.3, "weakness": 0.6}},
    "Hypoglycemia": {"category": "endocrine", "symptoms": {
        "sweating": 0.7, "trembling": 0.6, "palpitations": 0.6, "dizziness": 0.6, "confusion": 0.5,
        "hunger": 0.6, "anxiety": 0.5, "resolves_with_food": 0.6}},
    "Pheochromocytoma": {"category": "endocrine", "symptoms": {
        "episodic_palpitations": 0.7, "sweating": 0.7, "headache": 0.7, "hypertension_episodes": 0.6,
        "anxiety": 0.5, "tremor": 0.4, "pallor": 0.3}},

    # ── Heme / onc (compete with anemia / lung ca / pancreatic ca / TB) ──
    "Leukemia": {"category": "neoplasm", "symptoms": {
        "fatigue": 0.7, "pallor": 0.5, "easy_bruising": 0.6, "recurrent_infections": 0.5, "weight_loss": 0.4,
        "night_sweats": 0.4, "bleeding": 0.4, "lymphadenopathy": 0.4, "bone_pain": 0.3}},
    "Lymphoma": {"category": "neoplasm", "symptoms": {
        "lymphadenopathy": 0.8, "night_sweats": 0.6, "weight_loss": 0.6, "fatigue": 0.6, "low_grade_fever": 0.5,
        "pruritus": 0.3, "painless_nodes": 0.6}},
    "Multiple myeloma": {"category": "neoplasm", "symptoms": {
        "bone_pain": 0.7, "back_pain": 0.6, "fatigue": 0.6, "weight_loss": 0.4, "older_age": 0.7,
        "recurrent_infections": 0.4, "pallor": 0.4}},
    "Polycythemia vera": {"category": "hematologic", "symptoms": {
        "headache": 0.5, "dizziness": 0.5, "pruritus_after_bath": 0.4, "facial_redness": 0.4, "fatigue": 0.5,
        "blurred_vision": 0.3, "splenomegaly": 0.3}},

    # ── Vascular / chest-wall / psych (compete with edema / PE / rib fracture / panic) ──
    "Lymphedema": {"category": "vascular", "symptoms": {
        "localized_swelling": 0.8, "unilateral_swelling": 0.6, "skin_tightness": 0.6, "limb_heaviness": 0.5,
        "pitting_edema": 0.4, "chronic_symptoms": 0.6}},
    "Chronic venous insufficiency": {"category": "vascular", "symptoms": {
        "leg_swelling": 0.7, "leg_heaviness": 0.6, "worse_standing": 0.6, "varicose_veins": 0.5,
        "skin_discoloration": 0.4, "pitting_edema": 0.5, "older_age": 0.4}},
    "Angioedema": {"category": "allergic", "symptoms": {
        "localized_swelling": 0.7, "facial_swelling": 0.6, "lip_swelling": 0.6, "rapid_onset": 0.6,
        "no_itching": 0.3, "throat_tightness": 0.3, "trigger_exposure": 0.4}},
    "Costochondritis": {"category": "musculoskeletal", "symptoms": {
        "localized_chest_wall_pain": 0.8, "point_tenderness": 0.8, "pain_with_movement": 0.6,
        "pain_worse_with_breathing": 0.5, "reproducible_pain": 0.7}},
    "Hyperventilation syndrome": {"category": "psychiatric", "symptoms": {
        "dyspnea": 0.7, "paresthesia": 0.6, "dizziness": 0.6, "chest_tightness": 0.5, "anxiety": 0.6,
        "palpitations": 0.5, "perioral_numbness": 0.4}},
    "Generalized anxiety disorder": {"category": "psychiatric", "symptoms": {
        "excessive_worry": 0.8, "restlessness": 0.6, "fatigue": 0.5, "poor_concentration": 0.5, "irritability": 0.5,
        "muscle_tension": 0.5, "sleep_disturbance": 0.5, "chronic_symptoms": 0.6}},
    "Major depressive disorder": {"category": "psychiatric", "symptoms": {
        "low_mood": 0.8, "anhedonia": 0.7, "fatigue": 0.6, "sleep_disturbance": 0.6, "appetite_change": 0.5,
        "poor_concentration": 0.5, "weight_loss": 0.3, "hopelessness": 0.5}},
    "Somatization disorder": {"category": "psychiatric", "symptoms": {
        "multiple_unexplained_symptoms": 0.7, "chronic_symptoms": 0.6, "fatigue": 0.5, "abdominal_pain": 0.4,
        "headache": 0.4, "anxiety": 0.4}},
    "Acute stress reaction": {"category": "psychiatric", "symptoms": {
        "anxiety": 0.7, "recent_stressor": 0.8, "palpitations": 0.5, "trembling": 0.5, "sleep_disturbance": 0.5,
        "irritability": 0.4, "dizziness": 0.4}},
}


def main() -> None:
    raw = json.load(open(SRC, encoding="utf-8"))
    kb: dict[str, dict] = {}

    # (a) the 36, positives only (drop 'atypical')
    n36 = 0
    for name, d in raw.items():
        if name.startswith("_"):
            continue
        kb[name] = {"category": d.get("category", "unknown"), "symptoms": dict(d.get("symptoms", {}))}
        n36 += 1

    # (b) + (c)
    for src in (EMERGENT, DISTRACTORS):
        for name, d in src.items():
            if name in kb:
                raise SystemExit(f"duplicate disease name: {name!r}")
            kb[name] = d

    vocab = sorted({s for d in kb.values() for s in d["symptoms"]})
    out = {
        "_meta": {
            "description": ("Open-world hand-curated clinical KB (expert prior, POSITIVES-ONLY). "
                            "'symptoms' = P(symptom|disease): cardinal ~0.8-0.95, common ~0.4-0.7, "
                            "occasional ~0.15-0.4. Source: Claude's clinical knowledge (NOT empirical, "
                            "NOT DDXPlus). Groups: 36 non-emergent DDXPlus + 13 emergent DDXPlus + "
                            "clinically-adjacent distractors so the ranker searches an open field, not "
                            "just the 49 answers."),
            "author": "curated by Claude (clinical reasoning), 2026-06-19, open-world v1",
            "counts": {"non_emergent_36": n36, "emergent_13": len(EMERGENT),
                       "distractors": len(DISTRACTORS), "total": len(kb), "vocab": len(vocab)},
        }
    }
    out.update(kb)
    Path(OUT).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {OUT}: {len(kb)} diseases "
          f"({n36} curated-36 + {len(EMERGENT)} emergent + {len(DISTRACTORS)} distractors), "
          f"{len(vocab)} vocab terms")


if __name__ == "__main__":
    main()
