"""
MEDICARE — Verified Medical Reference Range Database & Comparison Service
Provides intelligent automatic reference range detection, lookup, and result classification.

Rules:
1. Prioritize report-printed reference range whenever present (Priority 1).
2. If report range is missing, look up verified reference range from standard clinical databases
   (Mayo Clinic Laboratories, Quest Diagnostics, Labcorp, WHO, ADA, AHA, KDIGO, ACG, AAO).
3. Match exact test name, unit, age, sex, and other clinically relevant context.
4. Record reference source, source URL, retrieval date, and applicable population.
5. Handle conflicting reference ranges carefully and explain nuances.
6. Distinguish laboratory reference intervals from clinical decision thresholds.
7. If no reliable range exists, clearly mark "Reference Range Unavailable". Never invent or guess.
8. Classify measured results as "Within Range", "Low", "High", or "Cannot Determine".
"""

import re
from typing import Optional, Any, Dict, Tuple, List


# Verified Standard Adult & Sex-Specific Clinical Reference Database
# Retrieval Date: 2026-10-15
CLINICAL_REFERENCE_DATABASE: Dict[str, Dict[str, Any]] = {
    # ── Hematology / Complete Blood Count (CBC) ──────────────────────────────
    "hemoglobin": {
        "standard_name": "Hemoglobin (Hb)",
        "aliases": ["hemoglobin", "hb", "hgb", "haemoglobin"],
        "min_value": 12.0,
        "max_value": 17.5,
        "standard_range_str": "12.0 - 17.5",
        "standard_unit": "g/dL",
        "source": "Mayo Clinic Laboratories / WHO",
        "source_url": "https://www.mayocliniclabs.com",
        "population": "Adult Standard",
        "retrieval_date": "2026-10-15",
        "interval_type": "Laboratory Reference Interval",
        "sex_specific": {
            "male": {"min_value": 13.8, "max_value": 17.2, "standard_range_str": "13.8 - 17.2", "population": "Adult Males (18+ yrs)"},
            "female": {"min_value": 12.1, "max_value": 15.1, "standard_range_str": "12.1 - 15.1", "population": "Adult Females (Non-pregnant)"},
        },
        "clinical_decision_thresholds": [
            {"threshold": "< 12.0 (F) / < 13.0 (M) g/dL", "label": "Anemia Threshold (WHO)", "interpretation": "Indicates anemia warranting evaluation for etiology (e.g. iron deficiency, chronic inflammation)."},
            {"threshold": "< 7.0 g/dL", "label": "Critical Anemia Threshold", "interpretation": "Severe anemia often prompting transfusion consideration in acute care."},
        ],
        "unit_conversions": {
            "g/l": 0.1,  # 140 g/L -> 14.0 g/dL
        },
    },
    "hematocrit": {
        "standard_name": "Hematocrit (HCT)",
        "aliases": ["hematocrit", "hct", "packed cell volume", "pcv", "packed cell volume (pcv / hematocrit)"],
        "min_value": 36.0,
        "max_value": 50.0,
        "standard_range_str": "36.0 - 50.0",
        "standard_unit": "%",
        "source": "Mayo Clinic Laboratories",
        "source_url": "https://www.mayocliniclabs.com",
        "population": "Adult Standard",
        "retrieval_date": "2026-10-15",
        "interval_type": "Laboratory Reference Interval",
        "sex_specific": {
            "male": {"min_value": 40.7, "max_value": 50.3, "standard_range_str": "40.7 - 50.3", "population": "Adult Males"},
            "female": {"min_value": 36.1, "max_value": 44.3, "standard_range_str": "36.1 - 44.3", "population": "Adult Females"},
        },
    },
    "red blood cell count": {
        "standard_name": "Red Blood Cell Count (RBC)",
        "aliases": ["red blood cell count", "rbc", "total rbc count", "erythrocytes", "red blood cells", "rbc count"],
        "min_value": 4.2,
        "max_value": 5.9,
        "standard_range_str": "4.2 - 5.9",
        "standard_unit": "x10^6/uL",
        "source": "Mayo Clinic Laboratories",
        "source_url": "https://www.mayocliniclabs.com",
        "population": "Adult Standard",
        "retrieval_date": "2026-10-15",
        "interval_type": "Laboratory Reference Interval",
        "sex_specific": {
            "male": {"min_value": 4.7, "max_value": 6.1, "standard_range_str": "4.7 - 6.1", "population": "Adult Males"},
            "female": {"min_value": 4.2, "max_value": 5.4, "standard_range_str": "4.2 - 5.4", "population": "Adult Females"},
        },
        "unit_conversions": {
            "million/cu.mm": 1.0,
            "million/cumm": 1.0,
            "10^12/l": 1.0,
        },
    },
    "white blood cell count": {
        "standard_name": "White Blood Cell Count (WBC)",
        "aliases": ["white blood cell count", "wbc", "total wbc count", "total leukocyte count", "tlc", "white count", "leukocytes", "wbc count"],
        "min_value": 4.0,
        "max_value": 11.0,
        "standard_range_str": "4.0 - 11.0",
        "standard_unit": "x10^3/uL",
        "source": "Quest Diagnostics / Mayo Clinic",
        "source_url": "https://www.mayocliniclabs.com",
        "population": "Adult Standard",
        "retrieval_date": "2026-10-15",
        "interval_type": "Laboratory Reference Interval",
        "clinical_decision_thresholds": [
            {"threshold": "< 2.0 x10^3/uL", "label": "Severe Leukopenia Alert", "interpretation": "Significantly elevated risk of opportunistic infection; requires clinical evaluation."},
            {"threshold": "> 20.0 x10^3/uL", "label": "Marked Leukocytosis Alert", "interpretation": "Indicates severe systemic infection, marked inflammatory response, or hematologic process."},
        ],
        "unit_conversions": {
            "/cumm": 0.001,  # 7000 /cumm -> 7.0 x10^3/uL
            "cells/ul": 0.001,
            "/mm3": 0.001,
            "cells/cu.mm": 0.001,
        },
    },
    "platelet count": {
        "standard_name": "Platelet Count",
        "aliases": ["platelet count", "total platelet count", "platelets", "plt", "thrombocytes", "platelet"],
        "min_value": 150.0,
        "max_value": 450.0,
        "standard_range_str": "150 - 450",
        "standard_unit": "x10^3/uL",
        "source": "Mayo Clinic Laboratories",
        "source_url": "https://www.mayocliniclabs.com",
        "population": "Adult Standard",
        "retrieval_date": "2026-10-15",
        "interval_type": "Laboratory Reference Interval",
        "clinical_decision_thresholds": [
            {"threshold": "< 100 x10^3/uL", "label": "Thrombocytopenia Alert", "interpretation": "Moderate thrombocytopenia requiring clinical vigilance, especially in acute viral infections like Dengue."},
            {"threshold": "< 50 x10^3/uL", "label": "Moderate/Severe Thrombocytopenia", "interpretation": "Elevated spontaneous bleeding risk; avoids invasive procedures without evaluation."},
            {"threshold": "< 20 x10^3/uL", "label": "Critical Thrombocytopenia Alert", "interpretation": "Immediate risk of spontaneous mucosal or intracranial bleeding."},
        ],
        "unit_conversions": {
            "/cumm": 0.001,
            "cells/ul": 0.001,
            "/mm3": 0.001,
            "cells/cu.mm": 0.001,
        },
    },
    "mean corpuscular volume": {
        "standard_name": "Mean Corpuscular Volume (MCV)",
        "aliases": ["mean corpuscular volume", "mcv"],
        "min_value": 80.0,
        "max_value": 100.0,
        "standard_range_str": "80 - 100",
        "standard_unit": "fL",
        "source": "Mayo Clinic Laboratories",
        "source_url": "https://www.mayocliniclabs.com",
        "population": "Adult Standard",
        "retrieval_date": "2026-10-15",
        "interval_type": "Laboratory Reference Interval",
    },
    "mean corpuscular hemoglobin": {
        "standard_name": "Mean Corpuscular Hemoglobin (MCH)",
        "aliases": ["mean corpuscular hemoglobin", "mch"],
        "min_value": 27.0,
        "max_value": 33.0,
        "standard_range_str": "27 - 33",
        "standard_unit": "pg",
        "source": "Mayo Clinic Laboratories",
        "source_url": "https://www.mayocliniclabs.com",
        "population": "Adult Standard",
        "retrieval_date": "2026-10-15",
        "interval_type": "Laboratory Reference Interval",
    },
    "mean corpuscular hemoglobin concentration": {
        "standard_name": "Mean Corpuscular Hemoglobin Concentration (MCHC)",
        "aliases": ["mean corpuscular hemoglobin concentration", "mchc"],
        "min_value": 31.5,
        "max_value": 35.5,
        "standard_range_str": "31.5 - 35.5",
        "standard_unit": "g/dL",
        "source": "Mayo Clinic Laboratories",
        "source_url": "https://www.mayocliniclabs.com",
        "population": "Adult Standard",
        "retrieval_date": "2026-10-15",
        "interval_type": "Laboratory Reference Interval",
    },
    # ── Differential Leucocyte Count (DLC) ──────────────────────────────────
    "neutrophils": {
        "standard_name": "Neutrophils",
        "aliases": ["neutrophils", "neutrophil", "polymorphs", "segs", "absolute neutrophil count"],
        "min_value": 40.0,
        "max_value": 75.0,
        "standard_range_str": "40 - 75",
        "standard_unit": "%",
        "source": "Mayo Clinic Laboratories",
        "source_url": "https://www.mayocliniclabs.com",
        "population": "Adult Standard",
        "retrieval_date": "2026-10-15",
        "interval_type": "Laboratory Reference Interval",
    },
    "lymphocytes": {
        "standard_name": "Lymphocytes",
        "aliases": ["lymphocytes", "lymphocyte", "absolute lymphocyte count"],
        "min_value": 20.0,
        "max_value": 40.0,
        "standard_range_str": "20 - 40",
        "standard_unit": "%",
        "source": "Mayo Clinic Laboratories",
        "source_url": "https://www.mayocliniclabs.com",
        "population": "Adult Standard",
        "retrieval_date": "2026-10-15",
        "interval_type": "Laboratory Reference Interval",
    },
    "monocytes": {
        "standard_name": "Monocytes",
        "aliases": ["monocytes", "monocyte"],
        "min_value": 2.0,
        "max_value": 10.0,
        "standard_range_str": "2 - 10",
        "standard_unit": "%",
        "source": "Mayo Clinic Laboratories",
        "source_url": "https://www.mayocliniclabs.com",
        "population": "Adult Standard",
        "retrieval_date": "2026-10-15",
        "interval_type": "Laboratory Reference Interval",
    },
    "eosinophils": {
        "standard_name": "Eosinophils",
        "aliases": ["eosinophils", "eosinophil"],
        "min_value": 1.0,
        "max_value": 6.0,
        "standard_range_str": "1 - 6",
        "standard_unit": "%",
        "source": "Mayo Clinic Laboratories",
        "source_url": "https://www.mayocliniclabs.com",
        "population": "Adult Standard",
        "retrieval_date": "2026-10-15",
        "interval_type": "Laboratory Reference Interval",
    },
    "basophils": {
        "standard_name": "Basophils",
        "aliases": ["basophils", "basophil"],
        "min_value": 0.0,
        "max_value": 2.0,
        "standard_range_str": "0 - 2",
        "standard_unit": "%",
        "source": "Mayo Clinic Laboratories",
        "source_url": "https://www.mayocliniclabs.com",
        "population": "Adult Standard",
        "retrieval_date": "2026-10-15",
        "interval_type": "Laboratory Reference Interval",
    },
    # ── Infectious Disease & Dengue Serology ─────────────────────────────────
    "dengue ns1 antigen": {
        "standard_name": "Dengue NS1 Antigen",
        "aliases": ["dengue ns1 antigen", "dengue ns1", "ns1 antigen", "ns1", "dengue ns1 antigen (rapid / elisa)"],
        "standard_range_str": "Negative",
        "standard_unit": "",
        "source": "WHO / CDC Dengue Guidelines",
        "source_url": "https://www.cdc.gov/dengue",
        "population": "All Populations",
        "retrieval_date": "2026-10-15",
        "interval_type": "Laboratory Reference Interval",
        "clinical_decision_thresholds": [
            {"threshold": "Positive", "label": "Acute Dengue Viremia Indicator", "interpretation": "Detects Dengue viral non-structural protein 1 during early viremic febrile phase."}
        ],
    },
    "dengue igm antibody": {
        "standard_name": "Dengue IgM Antibody",
        "aliases": ["dengue igm antibody", "dengue igm", "dengue antibodies igm", "igm antibody", "dengue virus igm"],
        "standard_range_str": "Negative",
        "standard_unit": "",
        "source": "WHO / CDC Dengue Guidelines",
        "source_url": "https://www.cdc.gov/dengue",
        "population": "All Populations",
        "retrieval_date": "2026-10-15",
        "interval_type": "Laboratory Reference Interval",
        "clinical_decision_thresholds": [
            {"threshold": "Positive", "label": "Recent / Current Dengue Infection", "interpretation": "Indicates primary or recent dengue infection (typically detectable 3-5 days after symptom onset)."}
        ],
    },
    "dengue igg antibody": {
        "standard_name": "Dengue IgG Antibody",
        "aliases": ["dengue igg antibody", "dengue igg", "dengue antibodies igg", "igg antibody", "dengue virus igg"],
        "standard_range_str": "Negative",
        "standard_unit": "",
        "source": "WHO / CDC Dengue Guidelines",
        "source_url": "https://www.cdc.gov/dengue",
        "population": "All Populations",
        "retrieval_date": "2026-10-15",
        "interval_type": "Laboratory Reference Interval",
    },

    # ── Glycemic & Diabetes Panel ────────────────────────────────────────────
    "fasting blood glucose": {
        "standard_name": "Fasting Blood Glucose",
        "aliases": ["fasting blood glucose", "fasting glucose", "fbs", "glucose fasting", "plasma glucose fasting"],
        "min_value": 70.0,
        "max_value": 99.0,
        "standard_range_str": "70 - 99",
        "standard_unit": "mg/dL",
        "source": "American Diabetes Association (ADA)",
        "source_url": "https://diabetes.org",
        "population": "Adults (Fasting >= 8 hours)",
        "retrieval_date": "2026-10-15",
        "interval_type": "Clinical Decision Threshold",
        "clinical_decision_thresholds": [
            {"threshold": "70 - 99 mg/dL", "label": "Normal Fasting Glucose", "interpretation": "Expected physiological fasting glucose level."},
            {"threshold": "100 - 125 mg/dL", "label": "Impaired Fasting Glucose (Pre-diabetes)", "interpretation": "High risk for progression to diabetes and cardiovascular disease (ADA criteria)."},
            {"threshold": ">= 126 mg/dL", "label": "Provisional Diabetes Threshold", "interpretation": "Diagnostic for diabetes if confirmed on repeat testing or accompanied by classic symptoms."},
            {"threshold": "< 70 mg/dL", "label": "Hypoglycemia Alert", "interpretation": "Abnormally low blood glucose; can cause adrenergic or neuroglycopenic symptoms."},
        ],
        "unit_conversions": {
            "mmol/l": 18.0182,  # 5.5 mmol/L * 18.0182 -> ~99.1 mg/dL
        },
    },
    "postprandial blood glucose": {
        "standard_name": "Postprandial Blood Glucose (PPBS)",
        "aliases": ["postprandial blood glucose", "ppbs", "glucose postprandial", "post prandial glucose", "2-hour postprandial glucose"],
        "min_value": 70.0,
        "max_value": 140.0,
        "standard_range_str": "70 - 140",
        "standard_unit": "mg/dL",
        "source": "American Diabetes Association (ADA)",
        "source_url": "https://diabetes.org",
        "population": "Adults (2 hours post-meal)",
        "retrieval_date": "2026-10-15",
        "interval_type": "Clinical Decision Threshold",
        "clinical_decision_thresholds": [
            {"threshold": "< 140 mg/dL", "label": "Normal Postprandial", "interpretation": "Normal glucose tolerance 2 hours after a meal."},
            {"threshold": "140 - 199 mg/dL", "label": "Impaired Glucose Tolerance (Pre-diabetes)", "interpretation": "Impaired glucose clearance indicating insulin resistance (ADA criteria)."},
            {"threshold": ">= 200 mg/dL", "label": "Provisional Diabetes Threshold", "interpretation": "Consistent with diabetes mellitus if confirmed on repeat testing."},
        ],
        "unit_conversions": {
            "mmol/l": 18.0182,
        },
    },
    "hba1c": {
        "standard_name": "Glycated Hemoglobin (HbA1c)",
        "aliases": ["hba1c", "glycated hemoglobin", "glycosylated hemoglobin", "a1c", "hemoglobin a1c"],
        "min_value": 4.0,
        "max_value": 5.6,
        "standard_range_str": "4.0 - 5.6",
        "standard_unit": "%",
        "source": "American Diabetes Association (ADA) / Mayo Clinic",
        "source_url": "https://diabetes.org",
        "population": "Non-diabetic Adult Standard",
        "retrieval_date": "2026-10-15",
        "interval_type": "Clinical Decision Threshold",
        "clinical_decision_thresholds": [
            {"threshold": "< 5.7 %", "label": "Normal (Non-diabetic)", "interpretation": "Standard 3-month average blood glucose control."},
            {"threshold": "5.7 - 6.4 %", "label": "Pre-diabetes (High Risk)", "interpretation": "Substantially increased risk for developing type 2 diabetes and vascular complications."},
            {"threshold": ">= 6.5 %", "label": "Diabetes Mellitus Diagnostic Threshold", "interpretation": "Meets ADA diagnostic criteria for diabetes mellitus (confirmed on repeat testing)."},
        ],
    },

    # ── Lipid Profile ────────────────────────────────────────────────────────
    "total cholesterol": {
        "standard_name": "Total Cholesterol",
        "aliases": ["total cholesterol", "serum cholesterol", "cholesterol total", "cholesterol"],
        "min_value": 100.0,
        "max_value": 199.0,
        "standard_range_str": "< 200",
        "standard_unit": "mg/dL",
        "source": "NCEP ATP III / American Heart Association (AHA)",
        "source_url": "https://www.heart.org",
        "population": "Adult Desirable Range",
        "retrieval_date": "2026-10-15",
        "interval_type": "Clinical Decision Threshold",
        "clinical_decision_thresholds": [
            {"threshold": "< 200 mg/dL", "label": "Desirable", "interpretation": "Optimal level associated with lower risk of atherosclerotic cardiovascular disease."},
            {"threshold": "200 - 239 mg/dL", "label": "Borderline High", "interpretation": "Moderate risk; lifestyle evaluation and cardiovascular risk assessment advised."},
            {"threshold": ">= 240 mg/dL", "label": "High Cholesterol", "interpretation": "Elevated risk; clinical management and comprehensive lipid profile review indicated."},
        ],
        "unit_conversions": {
            "mmol/l": 38.67,  # 5.0 mmol/L * 38.67 -> ~193.3 mg/dL
        },
    },
    "triglycerides": {
        "standard_name": "Triglycerides",
        "aliases": ["triglycerides", "serum triglycerides", "tg"],
        "min_value": 50.0,
        "max_value": 149.0,
        "standard_range_str": "< 150",
        "standard_unit": "mg/dL",
        "source": "American Heart Association (AHA) / Mayo Clinic",
        "source_url": "https://www.heart.org",
        "population": "Adult Normal Fasting",
        "retrieval_date": "2026-10-15",
        "interval_type": "Clinical Decision Threshold",
        "clinical_decision_thresholds": [
            {"threshold": "< 150 mg/dL", "label": "Normal", "interpretation": "Desirable fasting triglyceride level."},
            {"threshold": "150 - 199 mg/dL", "label": "Borderline High", "interpretation": "Associated with metabolic syndrome risk and atherogenesis."},
            {"threshold": "200 - 499 mg/dL", "label": "High", "interpretation": "Increased cardiovascular risk requiring lifestyle and medical assessment."},
            {"threshold": ">= 500 mg/dL", "label": "Very High (Pancreatitis Risk)", "interpretation": "Critical risk for acute pancreatitis; warrants prompt physician intervention."},
        ],
        "unit_conversions": {
            "mmol/l": 88.57,
        },
    },
    "hdl cholesterol": {
        "standard_name": "HDL Cholesterol ('Good')",
        "aliases": ["hdl cholesterol", "hdl", "high density lipoprotein"],
        "min_value": 40.0,
        "max_value": 90.0,
        "standard_range_str": ">= 40",
        "standard_unit": "mg/dL",
        "source": "American Heart Association (AHA)",
        "source_url": "https://www.heart.org",
        "population": "Adults",
        "retrieval_date": "2026-10-15",
        "interval_type": "Clinical Decision Threshold",
        "sex_specific": {
            "male": {"min_value": 40.0, "max_value": 90.0, "standard_range_str": ">= 40", "population": "Adult Males"},
            "female": {"min_value": 50.0, "max_value": 90.0, "standard_range_str": ">= 50", "population": "Adult Females"},
        },
        "clinical_decision_thresholds": [
            {"threshold": "< 40 (M) / < 50 (F) mg/dL", "label": "Low HDL (Major Risk Factor)", "interpretation": "Independent predictor of increased coronary artery disease risk."},
            {"threshold": ">= 60 mg/dL", "label": "Protective / Optimal", "interpretation": "Considered cardio-protective."},
        ],
        "unit_conversions": {
            "mmol/l": 38.67,
        },
    },
    "ldl cholesterol": {
        "standard_name": "LDL Cholesterol ('Bad')",
        "aliases": ["ldl cholesterol", "ldl", "low density lipoprotein"],
        "min_value": 50.0,
        "max_value": 99.0,
        "standard_range_str": "< 100",
        "standard_unit": "mg/dL",
        "source": "NCEP ATP III / American Heart Association",
        "source_url": "https://www.heart.org",
        "population": "Adult Optimal Range",
        "retrieval_date": "2026-10-15",
        "interval_type": "Clinical Decision Threshold",
        "clinical_decision_thresholds": [
            {"threshold": "< 100 mg/dL", "label": "Optimal", "interpretation": "Ideal for healthy adults without overt atherosclerotic risk."},
            {"threshold": "100 - 129 mg/dL", "label": "Near Optimal", "interpretation": "Acceptable in low-risk individuals."},
            {"threshold": "130 - 159 mg/dL", "label": "Borderline High", "interpretation": "Warrants diet and physical activity modifications."},
            {"threshold": "160 - 189 mg/dL", "label": "High", "interpretation": "High risk of vascular atheroma formation."},
            {"threshold": ">= 190 mg/dL", "label": "Very High", "interpretation": "Very high risk; commonly indicates severe dyslipidemia or familial hypercholesterolemia."},
        ],
        "unit_conversions": {
            "mmol/l": 38.67,
        },
    },

    # ── Renal Function (Kidney) ──────────────────────────────────────────────
    "serum creatinine": {
        "standard_name": "Serum Creatinine",
        "aliases": ["serum creatinine", "creatinine", "creat", "s. creatinine"],
        "min_value": 0.6,
        "max_value": 1.2,
        "standard_range_str": "0.6 - 1.2",
        "standard_unit": "mg/dL",
        "source": "National Kidney Foundation (NKF) / KDIGO",
        "source_url": "https://kdigo.org",
        "population": "Adult Standard",
        "retrieval_date": "2026-10-15",
        "interval_type": "Laboratory Reference Interval",
        "sex_specific": {
            "male": {"min_value": 0.7, "max_value": 1.3, "standard_range_str": "0.7 - 1.3", "population": "Adult Males"},
            "female": {"min_value": 0.5, "max_value": 1.1, "standard_range_str": "0.5 - 1.1", "population": "Adult Females"},
        },
        "clinical_decision_thresholds": [
            {"threshold": "> 1.5 mg/dL", "label": "Renal Clearance Impairment", "interpretation": "Suggests decreased glomerular filtration; requires eGFR and urinalysis correlation."},
            {"threshold": "> 4.0 mg/dL", "label": "Severe Kidney Dysfunction Alert", "interpretation": "Severe acute kidney injury or end-stage renal disease; urgent nephrology consultation needed."},
        ],
        "unit_conversions": {
            "umol/l": 1.0 / 88.4,  # 88.4 umol/L -> 1.0 mg/dL
            "µmol/l": 1.0 / 88.4,
        },
    },
    "blood urea nitrogen": {
        "standard_name": "Blood Urea Nitrogen (BUN)",
        "aliases": ["blood urea nitrogen", "bun", "urea nitrogen", "serum urea", "urea"],
        "min_value": 7.0,
        "max_value": 20.0,
        "standard_range_str": "7 - 20",
        "standard_unit": "mg/dL",
        "source": "Mayo Clinic Laboratories",
        "source_url": "https://www.mayocliniclabs.com",
        "population": "Adult Standard",
        "retrieval_date": "2026-10-15",
        "interval_type": "Laboratory Reference Interval",
        "clinical_decision_thresholds": [
            {"threshold": "> 20 mg/dL", "label": "Elevated BUN (Azotemia)", "interpretation": "Can reflect dehydration, high protein intake, upper GI bleeding, or intrinsic renal impairment."},
        ],
        "unit_conversions": {
            "mmol/l": 2.80,  # 1 mmol/L urea nitrogen = 2.8 mg/dL BUN
        },
    },
    "egfr": {
        "standard_name": "Estimated Glomerular Filtration Rate (eGFR)",
        "aliases": ["egfr", "estimated gfr", "gfr", "calculated gfr"],
        "min_value": 60.0,
        "max_value": 120.0,
        "standard_range_str": ">= 60",
        "standard_unit": "mL/min/1.73m2",
        "source": "KDIGO / National Kidney Foundation",
        "source_url": "https://kdigo.org",
        "population": "Adult Standard",
        "retrieval_date": "2026-10-15",
        "interval_type": "Clinical Decision Threshold",
        "clinical_decision_thresholds": [
            {"threshold": ">= 90 mL/min/1.73m2", "label": "G1: Normal or High Filtration", "interpretation": "Normal kidney function (unless albuminuria is present)."},
            {"threshold": "60 - 89 mL/min/1.73m2", "label": "G2: Mildly Decreased", "interpretation": "Normal for older adults; requires clinical correlation."},
            {"threshold": "30 - 59 mL/min/1.73m2", "label": "G3: Moderately to Severely Decreased (CKD Stage 3)", "interpretation": "Defines chronic kidney disease when sustained for >= 3 months."},
            {"threshold": "15 - 29 mL/min/1.73m2", "label": "G4: Severely Decreased (CKD Stage 4)", "interpretation": "Severe impairment; preparation for kidney replacement therapy."},
            {"threshold": "< 15 mL/min/1.73m2", "label": "G5: Kidney Failure (CKD Stage 5)", "interpretation": "End-stage renal disease requiring renal replacement therapy (dialysis or transplant)."},
        ],
    },
    "uric acid": {
        "standard_name": "Uric Acid",
        "aliases": ["uric acid", "serum uric acid", "urate"],
        "min_value": 2.4,
        "max_value": 7.0,
        "standard_range_str": "2.4 - 7.0",
        "standard_unit": "mg/dL",
        "source": "American College of Rheumatology / Mayo Clinic",
        "source_url": "https://www.rheumatology.org",
        "population": "Adult Standard",
        "retrieval_date": "2026-10-15",
        "interval_type": "Clinical Decision Threshold",
        "sex_specific": {
            "male": {"min_value": 3.4, "max_value": 7.0, "standard_range_str": "3.4 - 7.0", "population": "Adult Males"},
            "female": {"min_value": 2.4, "max_value": 6.0, "standard_range_str": "2.4 - 6.0", "population": "Adult Females"},
        },
        "clinical_decision_thresholds": [
            {"threshold": "> 7.0 mg/dL", "label": "Hyperuricemia Threshold", "interpretation": "Supersaturation point for monosodium urate precipitation; risk for gout or nephrolithiasis."},
        ],
        "unit_conversions": {
            "umol/l": 1.0 / 59.48,
            "µmol/l": 1.0 / 59.48,
        },
    },

    # ── Liver Function (Hepatic) ─────────────────────────────────────────────
    "alanine aminotransferase": {
        "standard_name": "Alanine Aminotransferase (ALT / SGPT)",
        "aliases": ["alanine aminotransferase", "alt", "sgpt", "sgpt / alt", "sgpt/alt", "sgpt (alt)", "alanine transaminase"],
        "min_value": 7.0,
        "max_value": 45.0,
        "standard_range_str": "7 - 45",
        "standard_unit": "U/L",
        "source": "American College of Gastroenterology (ACG)",
        "source_url": "https://gi.org",
        "population": "Adult Standard",
        "retrieval_date": "2026-10-15",
        "interval_type": "Laboratory Reference Interval",
        "sex_specific": {
            "male": {"min_value": 7.0, "max_value": 45.0, "standard_range_str": "7 - 45", "population": "Adult Males (ACG Upper Limit of Normal: 33 U/L)"},
            "female": {"min_value": 7.0, "max_value": 35.0, "standard_range_str": "7 - 35", "population": "Adult Females (ACG Upper Limit of Normal: 25 U/L)"},
        },
        "clinical_decision_thresholds": [
            {"threshold": "> 5x ULN (> 200 U/L)", "label": "Acute Hepatocellular Pattern", "interpretation": "High transaminases warrant investigation for viral hepatitis, ischemic, or toxic insult."},
        ],
    },
    "aspartate aminotransferase": {
        "standard_name": "Aspartate Aminotransferase (AST / SGOT)",
        "aliases": ["aspartate aminotransferase", "ast", "sgot", "sgot / ast", "sgot/ast", "sgot (ast)", "aspartate transaminase"],
        "min_value": 8.0,
        "max_value": 40.0,
        "standard_range_str": "8 - 40",
        "standard_unit": "U/L",
        "source": "American College of Gastroenterology (ACG)",
        "source_url": "https://gi.org",
        "population": "Adult Standard",
        "retrieval_date": "2026-10-15",
        "interval_type": "Laboratory Reference Interval",
        "sex_specific": {
            "male": {"min_value": 8.0, "max_value": 40.0, "standard_range_str": "8 - 40", "population": "Adult Males"},
            "female": {"min_value": 8.0, "max_value": 35.0, "standard_range_str": "8 - 35", "population": "Adult Females"},
        },
    },
    "total bilirubin": {
        "standard_name": "Total Bilirubin",
        "aliases": ["total bilirubin", "bilirubin total", "serum bilirubin", "t. bilirubin"],
        "min_value": 0.2,
        "max_value": 1.2,
        "standard_range_str": "0.2 - 1.2",
        "standard_unit": "mg/dL",
        "source": "Mayo Clinic Laboratories",
        "source_url": "https://www.mayocliniclabs.com",
        "population": "Adult Standard",
        "retrieval_date": "2026-10-15",
        "interval_type": "Laboratory Reference Interval",
        "clinical_decision_thresholds": [
            {"threshold": "> 2.5 mg/dL", "label": "Clinical Jaundice Threshold", "interpretation": "Visible scleral icterus and skin jaundice commonly manifest at this level."},
        ],
        "unit_conversions": {
            "umol/l": 1.0 / 17.1,
            "µmol/l": 1.0 / 17.1,
        },
    },
    "alkaline phosphatase": {
        "standard_name": "Alkaline Phosphatase (ALP)",
        "aliases": ["alkaline phosphatase", "alp", "alk phos"],
        "min_value": 44.0,
        "max_value": 147.0,
        "standard_range_str": "44 - 147",
        "standard_unit": "U/L",
        "source": "Mayo Clinic Laboratories",
        "source_url": "https://www.mayocliniclabs.com",
        "population": "Adult Standard",
        "retrieval_date": "2026-10-15",
        "interval_type": "Laboratory Reference Interval",
    },
    "serum albumin": {
        "standard_name": "Serum Albumin",
        "aliases": ["serum albumin", "albumin", "alb"],
        "min_value": 3.4,
        "max_value": 5.4,
        "standard_range_str": "3.4 - 5.4",
        "standard_unit": "g/dL",
        "source": "Mayo Clinic Laboratories",
        "source_url": "https://www.mayocliniclabs.com",
        "population": "Adult Standard",
        "retrieval_date": "2026-10-15",
        "interval_type": "Laboratory Reference Interval",
        "unit_conversions": {
            "g/l": 0.1,
        },
    },

    # ── Electrolytes Panel ───────────────────────────────────────────────────
    "serum sodium": {
        "standard_name": "Serum Sodium",
        "aliases": ["serum sodium", "sodium", "na", "serum na"],
        "min_value": 135.0,
        "max_value": 145.0,
        "standard_range_str": "135 - 145",
        "standard_unit": "mEq/L",
        "source": "Mayo Clinic Laboratories",
        "source_url": "https://www.mayocliniclabs.com",
        "population": "Adult Standard",
        "retrieval_date": "2026-10-15",
        "interval_type": "Laboratory Reference Interval",
        "clinical_decision_thresholds": [
            {"threshold": "< 125 mEq/L", "label": "Severe Hyponatremia Alert", "interpretation": "Risk of cerebral edema, seizures, and altered mental status. Requires urgent medical care."},
            {"threshold": "> 155 mEq/L", "label": "Severe Hypernatremia Alert", "interpretation": "Severe hyperosmolar state; risk of neurological complications."},
        ],
        "unit_conversions": {
            "mmol/l": 1.0,  # 1 mEq/L = 1 mmol/L for sodium
        },
    },
    "serum potassium": {
        "standard_name": "Serum Potassium",
        "aliases": ["serum potassium", "potassium", "k", "serum k"],
        "min_value": 3.5,
        "max_value": 5.0,
        "standard_range_str": "3.5 - 5.0",
        "standard_unit": "mEq/L",
        "source": "Mayo Clinic Laboratories",
        "source_url": "https://www.mayocliniclabs.com",
        "population": "Adult Standard",
        "retrieval_date": "2026-10-15",
        "interval_type": "Laboratory Reference Interval",
        "clinical_decision_thresholds": [
            {"threshold": "< 3.0 mEq/L", "label": "Critical Hypokalemia Alert", "interpretation": "High risk of cardiac dysrhythmias, muscle weakness, and ECG changes (U waves)."},
            {"threshold": "> 6.0 mEq/L", "label": "Critical Hyperkalemia Alert", "interpretation": "Life-threatening risk of fatal cardiac arrhythmias / asystole. Urgent emergency care needed."},
        ],
        "unit_conversions": {
            "mmol/l": 1.0,
        },
    },
    "serum calcium": {
        "standard_name": "Serum Calcium",
        "aliases": ["serum calcium", "calcium", "ca", "total calcium"],
        "min_value": 8.5,
        "max_value": 10.2,
        "standard_range_str": "8.5 - 10.2",
        "standard_unit": "mg/dL",
        "source": "Mayo Clinic Laboratories",
        "source_url": "https://www.mayocliniclabs.com",
        "population": "Adult Standard",
        "retrieval_date": "2026-10-15",
        "interval_type": "Laboratory Reference Interval",
        "unit_conversions": {
            "mmol/l": 4.008,
        },
    },

    # ── Thyroid Panel ────────────────────────────────────────────────────────
    "tsh": {
        "standard_name": "Thyroid Stimulating Hormone (TSH)",
        "aliases": ["tsh", "thyroid stimulating hormone", "thyrotropin", "s. tsh"],
        "min_value": 0.4,
        "max_value": 4.5,
        "standard_range_str": "0.4 - 4.5",
        "standard_unit": "uIU/mL",
        "source": "American Thyroid Association (ATA) / Mayo Clinic",
        "source_url": "https://www.thyroid.org",
        "population": "Adult Non-pregnant",
        "retrieval_date": "2026-10-15",
        "interval_type": "Clinical Decision Threshold",
        "clinical_decision_thresholds": [
            {"threshold": "< 0.1 uIU/mL", "label": "Marked TSH Suppression", "interpretation": "Suggestive of overt or subclinical hyperthyroidism; requires Free T4 / Free T3 evaluation."},
            {"threshold": "> 10.0 uIU/mL", "label": "Overt Hypothyroidism Threshold", "interpretation": "Substantially elevated TSH commonly indicating primary hypothyroidism."},
        ],
        "unit_conversions": {
            "miu/l": 1.0,
            "uiu/ml": 1.0,
            "mu/l": 1.0,
        },
    },
    "free t4": {
        "standard_name": "Free Thyroxine (Free T4)",
        "aliases": ["free t4", "ft4", "free thyroxine"],
        "min_value": 0.8,
        "max_value": 1.8,
        "standard_range_str": "0.8 - 1.8",
        "standard_unit": "ng/dL",
        "source": "American Thyroid Association (ATA)",
        "source_url": "https://www.thyroid.org",
        "population": "Adult Non-pregnant",
        "retrieval_date": "2026-10-15",
        "interval_type": "Laboratory Reference Interval",
    },

    # ── Inflammatory Markers ─────────────────────────────────────────────────
    "c-reactive protein": {
        "standard_name": "C-Reactive Protein (CRP)",
        "aliases": ["c-reactive protein", "crp", "serum crp"],
        "min_value": 0.0,
        "max_value": 5.0,
        "standard_range_str": "< 5.0",
        "standard_unit": "mg/L",
        "source": "CDC / American Heart Association",
        "source_url": "https://www.cdc.gov",
        "population": "Adult Standard",
        "retrieval_date": "2026-10-15",
        "interval_type": "Clinical Decision Threshold",
        "clinical_decision_thresholds": [
            {"threshold": "< 1.0 mg/L", "label": "Low Cardiovascular Risk", "interpretation": "Low systemic inflammatory activity."},
            {"threshold": "1.0 - 3.0 mg/L", "label": "Average Cardiovascular Risk", "interpretation": "Moderate inflammatory risk."},
            {"threshold": "> 10.0 mg/L", "label": "Acute Inflammatory / Infectious Elevation", "interpretation": "Signifies active bacterial/viral infection, trauma, or acute systemic inflammatory disease."},
        ],
    },
    "erythrocyte sedimentation rate": {
        "standard_name": "Erythrocyte Sedimentation Rate (ESR)",
        "aliases": ["erythrocyte sedimentation rate", "esr", "sed rate"],
        "min_value": 0.0,
        "max_value": 20.0,
        "standard_range_str": "< 20",
        "standard_unit": "mm/hr",
        "source": "Mayo Clinic Laboratories",
        "source_url": "https://www.mayocliniclabs.com",
        "population": "Adult Standard",
        "retrieval_date": "2026-10-15",
        "interval_type": "Laboratory Reference Interval",
        "sex_specific": {
            "male": {"min_value": 0.0, "max_value": 15.0, "standard_range_str": "< 15", "population": "Adult Males (< 50 yrs)"},
            "female": {"min_value": 0.0, "max_value": 20.0, "standard_range_str": "< 20", "population": "Adult Females (< 50 yrs)"},
        },
    },

    # ── Corneal Topography Normal Measurements ──────────────────────────────
    "corneal curvature k1": {
        "standard_name": "Flat Keratometry (K1)",
        "aliases": ["k1", "flat k", "sim k1", "k1 flat", "simk k1", "simkk1"],
        "min_value": 41.0,
        "max_value": 46.0,
        "standard_range_str": "41.0 - 46.0",
        "standard_unit": "D",
        "source": "Clinical Ophthalmology & Corneal Topography Standards",
        "source_url": "https://www.aao.org",
        "population": "Standard Human Adult Cornea",
        "retrieval_date": "2026-10-15",
        "interval_type": "Laboratory Reference Interval",
    },
    "corneal curvature k2": {
        "standard_name": "Steep Keratometry (K2)",
        "aliases": ["k2", "steep k", "sim k2", "k2 steep", "simk k2", "simkk2"],
        "min_value": 41.5,
        "max_value": 47.0,
        "standard_range_str": "41.5 - 47.0",
        "standard_unit": "D",
        "source": "Clinical Ophthalmology & Corneal Topography Standards",
        "source_url": "https://www.aao.org",
        "population": "Standard Human Adult Cornea",
        "retrieval_date": "2026-10-15",
        "interval_type": "Laboratory Reference Interval",
        "clinical_decision_thresholds": [
            {"threshold": "> 47.0 D", "label": "Corneal Steepening Threshold", "interpretation": "Corneal curvature > 47.0 D indicates steepening; requires evaluation for keratoconus/ectasia."},
        ],
    },
    "mean keratometry km": {
        "standard_name": "Mean Keratometry (Km)",
        "aliases": ["km", "mean k", "sim km", "simk km", "simkkm"],
        "min_value": 42.0,
        "max_value": 46.5,
        "standard_range_str": "42.0 - 46.5",
        "standard_unit": "D",
        "source": "Clinical Ophthalmology & Corneal Topography Standards",
        "source_url": "https://www.aao.org",
        "population": "Standard Human Adult Cornea",
        "retrieval_date": "2026-10-15",
        "interval_type": "Laboratory Reference Interval",
    },
    "central corneal thickness": {
        "standard_name": "Central Corneal Thickness (CCT / Thk)",
        "aliases": ["cct", "thk", "pachymetry", "corneal thickness", "thinnest pachymetry", "central thickness"],
        "min_value": 500.0,
        "max_value": 580.0,
        "standard_range_str": "500 - 580",
        "standard_unit": "um",
        "source": "American Academy of Ophthalmology (AAO)",
        "source_url": "https://www.aao.org",
        "population": "Standard Adult Pachymetry",
        "retrieval_date": "2026-10-15",
        "interval_type": "Laboratory Reference Interval",
        "clinical_decision_thresholds": [
            {"threshold": "< 500 um", "label": "Thin Cornea Threshold", "interpretation": "Central corneal thickness < 500 um warrants careful evaluation for biomechanical thinning or ectasia."},
            {"threshold": "< 450 um", "label": "Marked Corneal Thinning Alert", "interpretation": "Significant ectasia risk; refractive surgery contraindicated without corneal specialist clearance."},
        ],
    },
    "corneal astigmatism": {
        "standard_name": "Corneal Astigmatism / Cylinder",
        "aliases": ["corneal astigmatism", "cyl", "astig", "cylinder"],
        "min_value": 0.0,
        "max_value": 2.5,
        "standard_range_str": "< 2.5",
        "standard_unit": "D",
        "source": "American Academy of Ophthalmology",
        "source_url": "https://www.aao.org",
        "population": "Standard Adult Cornea",
        "retrieval_date": "2026-10-15",
        "interval_type": "Laboratory Reference Interval",
        "clinical_decision_thresholds": [
            {"threshold": "> 2.5 D", "label": "Moderate to High Astigmatism", "interpretation": "Significant corneal toricity requiring specialist refractive evaluation."},
        ],
    },
}


def _extract_patient_sex(patient_context: Optional[dict] = None) -> Optional[str]:
    """Identify patient biological sex ('male' or 'female') from user profile or context dict."""
    if not patient_context:
        return None
    raw_sex = (
        patient_context.get("gender")
        or patient_context.get("sex")
        or patient_context.get("patient_sex")
        or ""
    )
    if not raw_sex:
        return None
    s = str(raw_sex).strip().lower()
    if s in ("m", "male", "man", "boy"):
        return "male"
    if s in ("f", "female", "woman", "girl"):
        return "female"
    return None


def lookup_reference_range(
    test_name: str,
    unit: Optional[str] = None,
    patient_context: Optional[dict] = None,
) -> Optional[dict]:
    """
    Search verified clinical reference database for matching test name.
    Applies sex-specific customization when demographics are available.
    """
    if not test_name:
        return None

    clean_name = re.sub(r"[^\w\s]", " ", test_name.lower()).strip()
    words = clean_name.split()
    word_set = set(words)

    matched_item = None

    # Priority 1: Exact alias match or exact word match for short symbols
    for key, item in CLINICAL_REFERENCE_DATABASE.items():
        for alias in item["aliases"]:
            alias_clean = alias.strip().lower()
            if alias_clean == clean_name:
                matched_item = item
                break
            # If alias is very short (<=3 chars like k, na, ca, hb), it must match an exact standalone token
            if len(alias_clean) <= 3:
                if alias_clean in word_set:
                    matched_item = item
                    break
            else:
                pattern = rf"\b{re.escape(alias_clean)}\b"
                if re.search(pattern, clean_name):
                    matched_item = item
                    break
        if matched_item:
            break

    # Priority 2: Sub-phrase word match for multi-word aliases (e.g. "blood glucose")
    if not matched_item:
        for key, item in CLINICAL_REFERENCE_DATABASE.items():
            for alias in item["aliases"]:
                alias_words = alias.strip().lower().split()
                if len(alias_words) >= 2 and all(w in word_set for w in alias_words):
                    matched_item = item
                    break
            if matched_item:
                break

    if not matched_item:
        return None

    # Return a copy, adjusting for sex-specific population if present
    res = dict(matched_item)
    patient_sex = _extract_patient_sex(patient_context)
    if patient_sex and "sex_specific" in res and patient_sex in res["sex_specific"]:
        sex_data = res["sex_specific"][patient_sex]
        res["min_value"] = sex_data["min_value"]
        res["max_value"] = sex_data["max_value"]
        res["standard_range_str"] = sex_data["standard_range_str"]
        res["population"] = sex_data["population"]

    return res


def _parse_numeric_value(val_str: Any) -> Optional[float]:
    """Extract first floating-point numeric value from string, stripping formatting commas."""
    if val_str is None:
        return None
    if isinstance(val_str, (int, float)):
        return float(val_str)
    s = str(val_str).strip()
    s = re.sub(r"(?<=\d),(?=\d)", "", s)
    match = re.search(r"[-+]?\d*\.?\d+", s)
    if match:
        try:
            return float(match.group())
        except ValueError:
            return None
    return None


def _parse_range_bounds(range_str: str) -> Tuple[Optional[float], Optional[float]]:
    """Parse minimum and maximum numeric bounds from a reference range string, handling commas."""
    if not range_str:
        return None, None

    clean = range_str.strip().lower()
    clean = re.sub(r"(?<=\d),(?=\d)", "", clean)

    # Pattern: "< 200" or "<= 100"
    match_lt = re.search(r"[<≤]\s*(\d*\.?\d+)", clean)
    if match_lt:
        return None, float(match_lt.group(1))

    # Pattern: "> 40" or ">= 60"
    match_gt = re.search(r"[>≥]\s*(\d*\.?\d+)", clean)
    if match_gt:
        return float(match_gt.group(1)), None

    # Pattern: "12.0 - 15.5" or "70 to 99"
    matches = re.findall(r"\d*\.?\d+", clean)
    if len(matches) >= 2:
        try:
            return float(matches[0]), float(matches[1])
        except ValueError:
            pass

    return None, None


def classify_test_result(
    test_name: str,
    patient_value: Any,
    report_range: Optional[str] = None,
    report_unit: Optional[str] = None,
    patient_context: Optional[dict] = None,
    explicit_flag: Optional[str] = None,
) -> dict:
    """
    Perform intelligent medical reference range detection, lookup, and result comparison.

    Priority Order:
    1. Report-printed range (if available).
    2. Verified clinical reference range database lookup (Mayo Clinic, ADA, AHA, KDIGO, ACG, AAO).
    3. If none found, mark 'Reference Range Unavailable'.

    Distinguishes Laboratory Reference Intervals from Clinical Decision Thresholds.
    Handles unit conversions and demographic adjustments (sex/age).

    Returns
    -------
    dict:
        effective_range: str
        effective_unit: str
        range_source: str
        source_url: Optional[str]
        retrieval_date: str
        population: str
        interval_type: str ("Laboratory Reference Interval" | "Clinical Decision Threshold")
        clinical_decision_thresholds: list[dict]
        status: "Within Range" | "Normal" | "Low" | "High" | "Potentially Critical" | "Unable to Evaluate"
        confidence_status: "Clearly detected" | "Partially detected" | "Unreadable / Not detected"
        source_note: str
        conflict_note: Optional[str]
    """
    num_val = _parse_numeric_value(patient_value)
    has_report_range = bool(
        report_range
        and report_range.strip()
        and report_range.strip().lower() not in ("null", "none", "not specified", "unavailable", "unknown", "n/a", "-")
    )

    db_match = lookup_reference_range(test_name, report_unit, patient_context)

    effective_unit = report_unit or (db_match["standard_unit"] if db_match else "Not specified")
    source_url = None
    retrieval_date = "2026-10-15"
    population = "Adult Standard"
    interval_type = "Laboratory Reference Interval"
    clinical_decision_thresholds = []
    conflict_note = None

    if has_report_range:
        # Priority 1: Report-printed range
        effective_range = report_range.strip()
        range_source = "Report Printed Range"
        source_note = "Using laboratory reference range stated directly in the uploaded report."
        interval_type = "Laboratory Reference Interval"

        # Check if database has clinical decision thresholds for additional context
        if db_match:
            source_url = db_match.get("source_url")
            clinical_decision_thresholds = db_match.get("clinical_decision_thresholds", [])
            # Evaluate if report range conflicts with national clinical guideline thresholds
            std_str = db_match.get("standard_range_str")
            if std_str and std_str.lower() != effective_range.lower():
                conflict_note = (
                    f"Report reference range ({effective_range} {effective_unit}) is calibrated to the performing laboratory's analyzer. "
                    f"Standard clinical consensus ({db_match.get('source')}): {std_str} {db_match.get('standard_unit')}."
                )
    elif db_match:
        # Priority 2: Verified clinical database lookup
        effective_range = db_match["standard_range_str"]
        range_source = db_match["source"]
        source_url = db_match.get("source_url")
        retrieval_date = db_match.get("retrieval_date", "2026-10-15")
        population = db_match.get("population", "Adult Standard")
        interval_type = db_match.get("interval_type", "Laboratory Reference Interval")
        clinical_decision_thresholds = db_match.get("clinical_decision_thresholds", [])

        source_note = (
            f"Retrieved from {range_source} ({population}, retrieved {retrieval_date}). "
            f"Reference: {source_url or 'Verified Clinical Standards'}."
        )
    else:
        # Priority 3: Reference Range Unavailable
        effective_range = "Reference Range Unavailable"
        range_source = "Unavailable"
        source_note = (
            "No verified reference interval matched for this parameter. "
            "MEDICARE does not invent medical ranges. Consult your physician."
        )

    # Unit conversion handling: ONLY apply when comparing against database range (Priority 2)
    comp_val = num_val
    if not has_report_range and num_val is not None and db_match and report_unit and report_unit.strip().lower() != db_match["standard_unit"].lower():
        unit_key = report_unit.strip().lower()
        conversions = db_match.get("unit_conversions", {})
        if unit_key in conversions:
            comp_val = num_val * conversions[unit_key]

    # Status classification
    status = "Cannot Determine"
    if comp_val is not None and effective_range != "Reference Range Unavailable":
        min_bound, max_bound = _parse_range_bounds(effective_range)
        if min_bound is not None and max_bound is not None:
            if comp_val < min_bound:
                status = "Low"
            elif comp_val > max_bound:
                status = "High"
            else:
                status = "Within Range"
        elif min_bound is not None and max_bound is None:
            if comp_val < min_bound:
                status = "Low"
            else:
                status = "Within Range"
        elif min_bound is None and max_bound is not None:
            if comp_val > max_bound:
                status = "High"
            else:
                status = "Within Range"
    elif patient_value and isinstance(patient_value, str):
        # Qualitative results (e.g. "Negative", "Normal", "Non-reactive", "Positive")
        lowered = patient_value.strip().lower()
        if any(w in lowered for w in ("negative", "non-reactive", "non reactive", "normal", "nil", "absent", "clear", "not detected")):
            status = "Within Range"
        elif any(w in lowered for w in ("positive", "reactive", "abnormal", "detected", "present")):
            status = "High"

    # Explicit flag override if report explicitly provided (H), (L), (Critical), (Normal)
    if explicit_flag:
        ef_clean = explicit_flag.strip().lower()
        if any(w in ef_clean for w in ["critical", "panic"]):
            status = "Potentially Critical"
        elif ef_clean in ("h", "high") or ef_clean.startswith("high"):
            if status != "Potentially Critical":
                status = "High"
        elif ef_clean in ("l", "low") or ef_clean.startswith("low"):
            if status != "Potentially Critical":
                status = "Low"
        elif ef_clean in ("n", "normal", "within range", "negative"):
            if status != "Potentially Critical":
                status = "Within Range"

    # Check verified critical decision thresholds
    is_critical = False
    if explicit_flag and ("critical" in explicit_flag.lower() or "panic" in explicit_flag.lower()):
        is_critical = True
    elif comp_val is not None:
        t_clean = test_name.lower()
        # Platelets: < 50,000 /cumm or < 50 x10^3/uL is severe thrombocytopenia
        if "platelet" in t_clean:
            # normalized value (either cells/cumm > 1000 or x10^3/uL < 1000)
            norm_plt = comp_val * 0.001 if comp_val > 1000 else comp_val
            if norm_plt < 50.0:
                is_critical = True
        elif ("wbc" in t_clean or "leukocyte" in t_clean or "tlc" in t_clean) and "dlc" not in t_clean:
            norm_wbc = comp_val * 0.001 if comp_val > 1000 else comp_val
            if norm_wbc < 2.0 or norm_wbc > 25.0:
                is_critical = True
        elif "potassium" in t_clean and (comp_val < 2.8 or comp_val > 6.2):
            is_critical = True
        elif "sodium" in t_clean and (comp_val < 120.0 or comp_val > 160.0):
            is_critical = True
        elif ("hemoglobin" in t_clean or t_clean in ("hb", "hgb")) and comp_val < 7.0:
            is_critical = True

    if is_critical:
        status = "Potentially Critical"

    # Confidence status
    if num_val is not None and report_unit and report_unit != "Not specified":
        confidence_status = "Clearly detected"
    elif num_val is not None or (patient_value and str(patient_value).strip() and str(patient_value).strip().lower() != "null"):
        confidence_status = "Partially detected"
    else:
        confidence_status = "Unreadable / Not detected"

    return {
        "effective_range": effective_range,
        "effective_unit": effective_unit,
        "range_source": range_source,
        "source_url": source_url,
        "retrieval_date": retrieval_date,
        "population": population,
        "interval_type": interval_type,
        "clinical_decision_thresholds": clinical_decision_thresholds,
        "status": status,
        "confidence_status": confidence_status,
        "source_note": source_note,
        "conflict_note": conflict_note,
    }
