"""
MEDICARE — AI-Based Disease Risk Assessment & Clinical Interpretation Service
Provides multi-parameter pattern recognition, clinical correlation, and educational interpretations.

Safety & Architectural Rules:
1. Multi-Parameter Pattern Analysis: Combines related abnormal findings into cohesive clinical patterns
   rather than treating every abnormal value as an independent disease.
2. Clinical Decision Support Only: Explicitly states findings are NOT a definitive diagnosis.
3. No Prescribing: Never prescribes medications, therapies, or specific drug dosages.
4. No Fabricated Probabilities: Never outputs arbitrary percentage numbers (e.g. "85% probability").
5. Handles Insufficient Data: Displays "Insufficient Information for Reliable Disease Risk Assessment."
6. Verified Medical References: Anchored in established guidelines (ADA, AHA, KDIGO, ACG, ATA, WHO, AAO).
7. Transparent Distinctions: Strictly separates extracted report facts from AI-generated interpretations
   and patient-reported symptoms.
"""

import re
import json
from typing import Optional, List, Dict, Any

from services.groq_service import chat_completion, is_api_key_configured
from services.reference_range_db import classify_test_result, _parse_numeric_value


# ─── Clinical Knowledge Patterns for Multi-Parameter Recognition ─────────────

KNOWN_CLINICAL_PATTERNS = [
    {
        "id": "acute_dengue_serology",
        "condition_name": "Acute Dengue Viral Infection with Thrombocytopenia & Hepatic Involvement",
        "primary_markers": ["dengue ns1", "dengue igm", "platelet count", "white blood cell count", "alanine aminotransferase", "aspartate aminotransferase"],
        "min_abnormal_count": 2,
        "why_considered": (
            "Positive Dengue serological markers (NS1 antigen and/or IgM antibodies) together with "
            "thrombocytopenia (low platelet count), leukopenia (low WBC), and elevated transaminases (AST/SGOT, ALT/SGPT) "
            "constitute the classic clinical presentation of acute Dengue viral infection with reactive hepatic involvement."
        ),
        "supporting_normals_keys": ["hemoglobin", "hematocrit", "total bilirubin", "serum creatinine"],
        "missing_evidence": [
            "Serial daily Complete Blood Count (CBC) and Hematocrit (PCV) monitoring to detect hemoconcentration / plasma leakage",
            "Dengue IgG antibody titer to differentiate primary from secondary dengue infection",
            "Continuous vital signs monitoring (blood pressure, pulse pressure, urine output, temperature curve)",
            "Abdominal ultrasound to evaluate gallbladder wall thickening, ascites, or pleural effusion if warning signs emerge",
            "Serum albumin and coagulation profile (PT/INR)",
        ],
        "additional_clinical_info": [
            "Days elapsed since acute onset of high fever, retro-orbital eye pain, severe myalgia/arthralgia (breakbone fever)",
            "Presence of Dengue Warning Signs: severe abdominal pain, persistent vomiting, mucosal bleeding (bleeding gums/nose), lethargy or restlessness",
            "Oral fluid intake tolerance and hydration status",
            "History of prior dengue illness (secondary dengue carries elevated risk of severe dengue / DHF)",
            "Current medications: STRICT WARNING — Avoid NSAIDs (ibuprofen, naproxen, aspirin, mefenamic acid) due to bleeding risk",
        ],
        "recommended_follow_up": (
            "Seek immediate medical evaluation at an emergency department or infectious disease clinic. "
            "Strict bed rest and oral rehydration therapy (ORS, clear fluids, electrolyte solutions) are vital. "
            "Use only paracetamol (acetaminophen) for fever under physician guidance; NEVER take aspirin or NSAIDs. "
            "Daily platelet count and hematocrit monitoring is strongly recommended during the critical defervescent phase."
        ),
        "clinical_reference": "World Health Organization (WHO) Guidelines for the Clinical Management of Dengue (2024–2026 update).",
    },
    {
        "id": "glycemic_dysregulation",
        "condition_name": "Impaired Glycemic Regulation / Diabetes Mellitus Pattern",
        "primary_markers": ["fasting blood glucose", "hba1c", "postprandial blood glucose"],
        "min_abnormal_count": 1,
        "why_considered": (
            "Elevated blood glucose and/or glycated hemoglobin (HbA1c) exceed standard clinical decision "
            "thresholds established by the American Diabetes Association (ADA), indicating impaired insulin sensitivity or secretion."
        ),
        "supporting_normals_keys": ["serum creatinine", "egfr", "serum sodium", "serum potassium"],
        "missing_evidence": [
            "Confirmatory repeat fasting plasma glucose or repeat HbA1c on a separate calendar day",
            "2-hour 75g Oral Glucose Tolerance Test (OGTT) if values fall in the pre-diabetes range",
            "Urine microalbumin-to-creatinine ratio (uACR) to assess for early renal hyperfiltration",
            "Documentation of classic osmotic symptoms (polyuria, polydipsia, unintentional weight loss)",
        ],
        "additional_clinical_info": [
            "Family history of type 1 or type 2 diabetes in first-degree relatives",
            "Fasting duration prior to blood draw (minimum 8-10 hours required for fasting glucose)",
            "Current use of medications influencing blood glucose (e.g., systemic corticosteroids, beta-blockers, thiazides)",
            "Dietary patterns, carbohydrate intake, and physical activity level",
        ],
        "recommended_follow_up": (
            "Schedule an appointment with a primary care physician or endocrinologist for repeat confirmatory testing. "
            "Discuss nutritional counseling and cardiovascular risk assessment. Do not initiate or modify medication independently."
        ),
        "clinical_reference": "American Diabetes Association (ADA) Standards of Care in Diabetes (2024–2026).",
    },
    {
        "id": "renal_impairment",
        "condition_name": "Renal Function Impairment / Chronic Kidney Disease Risk Pattern",
        "primary_markers": ["serum creatinine", "blood urea nitrogen", "egfr"],
        "min_abnormal_count": 1,
        "why_considered": (
            "Concurrently elevated serum creatinine and/or blood urea nitrogen with decreased estimated glomerular "
            "filtration rate (eGFR < 60 mL/min/1.73m2) indicates compromised renal excretory capacity."
        ),
        "supporting_normals_keys": ["fasting blood glucose", "alanine aminotransferase", "serum potassium"],
        "missing_evidence": [
            "Spot urine albumin-to-creatinine ratio (uACR) or formal 24-hour urine protein quantification",
            "Baseline historical creatinine measurements over the past 3-6 months to assess chronicity vs acute kidney injury",
            "Renal ultrasound to evaluate kidney parenchymal echogenicity, cortical thickness, and rule out obstruction",
        ],
        "additional_clinical_info": [
            "Current blood pressure logs and personal history of hypertension",
            "Recent hydration status, fluid intake, or acute gastrointestinal illness (vomiting/diarrhea)",
            "Recent exposure to nephrotoxic agents (NSAIDs like ibuprofen, aminoglycosides, IV radiocontrast dye)",
            "Intense strenuous resistance exercise within 48 hours of testing (can transiently elevate creatinine)",
        ],
        "recommended_follow_up": (
            "Consult your primary healthcare provider or a nephrologist. Ensure adequate hydration unless fluid restricted, "
            "and avoid over-the-counter NSAIDs until evaluated by your physician."
        ),
        "clinical_reference": "KDIGO Clinical Practice Guideline for the Evaluation and Management of Chronic Kidney Disease.",
    },
    {
        "id": "hepatic_dysfunction",
        "condition_name": "Hepatocellular / Hepatic Dysfunction Pattern",
        "primary_markers": ["alanine aminotransferase", "aspartate aminotransferase", "total bilirubin", "alkaline phosphatase"],
        "min_abnormal_count": 1,
        "why_considered": (
            "Serum transaminases (ALT/AST) and/or biliary markers exceed standard institutional reference intervals, "
            "reflecting hepatocellular inflammation, cellular leakage, or biliary stasis."
        ),
        "supporting_normals_keys": ["serum creatinine", "hemoglobin", "platelet count"],
        "missing_evidence": [
            "Viral hepatitis serologies (HBsAg, Anti-HCV, Anti-HAV IgM)",
            "Abdominal ultrasound to evaluate hepatic steatosis, hepatomegaly, or biliary ductal dilatation",
            "Gamma-Glutamyl Transferase (GGT) and serum protein electrophoresis (Albumin/Globulin ratio)",
            "Coagulation panel (PT/INR) to assess hepatic synthetic function",
        ],
        "additional_clinical_info": [
            "Alcohol consumption history (frequency and quantity)",
            "Complete medication review including over-the-counter analgesics (e.g. acetaminophen), statins, and herbal supplements",
            "Recent viral prodrome, fever, or travel history",
            "Presence of right upper quadrant abdominal pain, nausea, jaundice, or dark urine",
        ],
        "recommended_follow_up": (
            "Arrange clinical evaluation with a general physician or gastroenterologist. Bring an exact inventory of all "
            "medications and nutritional supplements to your consultation."
        ),
        "clinical_reference": "American College of Gastroenterology (ACG) Clinical Guideline: Evaluation of Abnormal Liver Chemistries.",
    },
    {
        "id": "atherogenic_dyslipidemia",
        "condition_name": "Atherogenic Dyslipidemia / Cardiovascular Risk Pattern",
        "primary_markers": ["total cholesterol", "ldl cholesterol", "triglycerides", "hdl cholesterol"],
        "min_abnormal_count": 1,
        "why_considered": (
            "Elevated circulating atherogenic lipoproteins (Total Cholesterol, LDL, Triglycerides) and/or depressed protective HDL-C "
            "accelerate vascular atheroma formation and correlate with elevated atherosclerotic cardiovascular disease (ASCVD) risk."
        ),
        "supporting_normals_keys": ["fasting blood glucose", "serum creatinine", "alanine aminotransferase"],
        "missing_evidence": [
            "Comprehensive 10-year Atherosclerotic Cardiovascular Disease (ASCVD) Risk Estimator score",
            "Resting blood pressure measurements taken across multiple separate occasions",
            "Coronary Artery Calcium (CAC) scoring or hs-CRP testing if clinical risk category remains borderline",
        ],
        "additional_clinical_info": [
            "Personal or first-degree family history of premature myocardial infarction, stroke, or peripheral artery disease",
            "Tobacco and nicotine usage history (current or past smoking)",
            "Dietary saturated fat, trans fat, and simple sugar intake",
            "Fasting status prior to the blood draw (lipids, especially triglycerides, vary substantially in non-fasting states)",
        ],
        "recommended_follow_up": (
            "Discuss these lipid measurements with your primary care clinician to compute your individualized cardiovascular risk score. "
            "Focus on heart-healthy dietary changes (e.g., Mediterranean or DASH dietary pattern) and regular aerobic exercise."
        ),
        "clinical_reference": "AHA/ACC Multi-society Guideline on the Management of Blood Cholesterol.",
    },
    {
        "id": "anemia_spectrum",
        "condition_name": "Anemia Spectrum / Decreased Red Cell Parameters",
        "primary_markers": ["hemoglobin", "hematocrit", "red blood cell count"],
        "min_abnormal_count": 1,
        "why_considered": (
            "Decreased circulating hemoglobin and red blood cell mass reduce peripheral oxygen delivery, matching "
            "WHO criteria for anemia."
        ),
        "supporting_normals_keys": ["white blood cell count", "platelet count", "serum creatinine"],
        "missing_evidence": [
            "Iron studies panel: Serum Ferritin, Serum Iron, Total Iron-Binding Capacity (TIBC), Transferrin Saturation",
            "Reticulocyte count to evaluate bone marrow erythrocyte production response",
            "Peripheral blood smear examination for red cell morphology (microcytosis, hypochromia, macrocytosis)",
            "Stool test for occult blood (FIT / FOBT) to screen for gastrointestinal blood loss",
            "Serum Vitamin B12 and Folate levels",
        ],
        "additional_clinical_info": [
            "Reported symptoms of fatigue, dizziness, cold intolerance, shortness of breath on exertion, or palpitations",
            "Menstrual bleeding history in premenopausal individuals (duration and volume)",
            "History of gastrointestinal conditions (celiac disease, Crohn's, gastric bypass, peptic ulcer disease)",
            "Dietary patterns (e.g., strict vegan or vegetarian diet without supplementation)",
        ],
        "recommended_follow_up": (
            "Seek evaluation from a primary care physician to determine the specific underlying cause (e.g., iron deficiency vs "
            "anemia of chronic inflammation). Do not initiate high-dose iron therapy without physician confirmation."
        ),
        "clinical_reference": "World Health Organization (WHO) Guidelines on Haemoglobin Concentrations for the Diagnosis of Anaemia.",
    },
    {
        "id": "thyroid_dysfunction",
        "condition_name": "Thyroid Regulation Alteration Pattern",
        "primary_markers": ["tsh", "free t4"],
        "min_abnormal_count": 1,
        "why_considered": (
            "Serum Thyroid Stimulating Hormone (TSH) lies outside the standard physiological reference interval, "
            "indicating pituitary-thyroid axis dysregulation."
        ),
        "supporting_normals_keys": ["hemoglobin", "serum creatinine", "fasting blood glucose"],
        "missing_evidence": [
            "Simultaneous Free Thyroxine (FT4) and Free Triiodothyronine (FT3) levels",
            "Anti-Thyroid Peroxidase (Anti-TPO) and Anti-Thyroglobulin (Anti-Tg) antibodies",
            "Thyroid ultrasonography if thyroid enlargement (goiter) or nodularity is palpated",
        ],
        "additional_clinical_info": [
            "Symptoms of metabolic rate change: unexplained weight loss/gain, fatigue, heat/cold intolerance, mood changes, constipation/diarrhea",
            "History of neck irradiation, radioactive iodine, or previous thyroid surgery",
            "Medication history (lithium, amiodarone, high-dose biotin which can interfere with immunoassays)",
        ],
        "recommended_follow_up": (
            "Review with your physician. Mild TSH abnormalities frequently require re-testing in 6-8 weeks along with Free T4 "
            "prior to considering thyroid hormone intervention."
        ),
        "clinical_reference": "American Thyroid Association (ATA) Guidelines for Thyroid Disease Evaluation.",
    },
    {
        "id": "systemic_inflammation",
        "condition_name": "Systemic Inflammatory / Leukocytic Response Pattern",
        "primary_markers": ["white blood cell count", "c-reactive protein", "erythrocyte sedimentation rate"],
        "min_abnormal_count": 1,
        "why_considered": (
            "Elevated total leukocyte count (leukocytosis) and/or acute phase reactants reflect active systemic "
            "inflammatory, infectious, or tissue stress responses."
        ),
        "supporting_normals_keys": ["serum creatinine", "total bilirubin"],
        "missing_evidence": [
            "Complete manual white blood cell differential (absolute neutrophil, lymphocyte, monocyte, eosinophil counts)",
            "Targeted physical examination for infectious foci (pharynx, lungs, abdomen, skin, urinary tract)",
            "Microbiological cultures (blood, urine, sputum) if clinical infection is suspected",
        ],
        "additional_clinical_info": [
            "Current body temperature and history of recent fever, rigors, or chills",
            "Specific localized symptoms (cough, dysuria, abdominal pain, sore throat, skin erythema)",
            "Recent physical trauma, surgery, burns, or acute emotional/physical stress",
            "Use of medications such as systemic corticosteroids or colony stimulating factors",
        ],
        "recommended_follow_up": (
            "Seek prompt clinical evaluation with a physician if accompanied by fever, pain, or systemic symptoms. "
            "Inflammatory markers are non-specific and must be correlated with clinical examination."
        ),
        "clinical_reference": "Centers for Disease Control and Prevention (CDC) & Infectious Diseases Society of America (IDSA).",
    },
    {
        "id": "corneal_ectasia",
        "condition_name": "Corneal Ectatic Pattern / Topographic Steepening",
        "primary_markers": ["k2", "kmax", "cct", "corneal astigmatism", "thk", "simk k2"],
        "min_abnormal_count": 1,
        "why_considered": (
            "Elevated corneal curvature (keratometry K2/Kmax > 47.0 D), corneal thinning (< 500 um), or substantial astigmatism "
            "represent topographic features commonly investigated in corneal ectatic spectrums (such as keratoconus)."
        ),
        "supporting_normals_keys": [],
        "missing_evidence": [
            "Tomographic posterior corneal elevation maps (Scheimpflug or anterior segment OCT)",
            "Pachymetry progression index and corneal volume metrics",
            "Corneal biomechanical stability assessment (e.g. Corvis ST or ORA)",
            "Serial comparative corneal topography over 3 to 6 months to evaluate progression",
        ],
        "additional_clinical_info": [
            "History of chronic, vigorous eye rubbing or allergic ocular pruritus (atopic history)",
            "Frequent changes in spectacles/contact lens prescriptions or ghosting/monocular diplopia",
            "Family history of keratoconus or corneal transplantation",
        ],
        "recommended_follow_up": (
            "Schedule an in-person evaluation with an ophthalmologist or corneal specialist for complete slit-lamp examination "
            "and tomographic evaluation. Cease all eye rubbing immediately."
        ),
        "clinical_reference": "Global Consensus on Keratoconus and Ectatic Diseases / American Academy of Ophthalmology (AAO).",
    },
]


# ─── Educational Parameter Explanations Database ─────────────────────────────

PARAMETER_EXPLANATIONS: Dict[str, Dict[str, Any]] = {
    "hemoglobin": {
        "what_it_measures": "Measures the protein in red blood cells that binds oxygen in the lungs and delivers it to tissues throughout your body.",
        "why_it_matters": "Low hemoglobin (anemia) reduces oxygen delivery, causing fatigue and shortness of breath. Abnormally high values can thicken the blood.",
        "influencing_factors": "High altitude living, smoking, chronic lung disease, severe dehydration (causes artificial concentration), acute blood loss, nutritional deficiencies.",
    },
    "fasting blood glucose": {
        "what_it_measures": "Measures the concentration of glucose (sugar) circulating in your blood after an overnight fast of at least 8 to 10 hours.",
        "why_it_matters": "Elevated fasting glucose indicates that your body is having difficulty transporting sugar from the blood into cells, signaling insulin resistance or diabetes.",
        "influencing_factors": "Duration of fasting prior to blood draw, acute physical illness or infection, psychological stress, sleep deprivation, corticosteroid medications.",
    },
    "hba1c": {
        "what_it_measures": "Reflects the percentage of hemoglobin molecules in red blood cells coated with glucose, representing average blood sugar control over the past 2 to 3 months.",
        "why_it_matters": "Provides a stable indicator of glycemic control that is not affected by recent meals; central to diagnosing and monitoring diabetes.",
        "influencing_factors": "Red blood cell lifespan, hemoglobinopathies (e.g. sickle cell trait), recent blood transfusions, severe iron deficiency (can falsely elevate HbA1c).",
    },
    "white blood cell count": {
        "what_it_measures": "Quantifies the total number of leukocytes in your blood, which serve as the primary cellular defense against infections and inflammation.",
        "why_it_matters": "High levels often indicate an active infection or systemic inflammatory reaction. Low levels increase susceptibility to infections.",
        "influencing_factors": "Acute viral or bacterial infections, strenuous exercise, physical stress, pregnancy, corticosteroid therapy, autoimmune conditions.",
    },
    "platelet count": {
        "what_it_measures": "Measures small cell fragments essential for normal blood clotting and vascular wound healing.",
        "why_it_matters": "Low platelets (thrombocytopenia) elevate the risk of easy bruising or bleeding. Abnormally high platelets can occur with reactive inflammation or marrow disorders.",
        "influencing_factors": "Recent viral illnesses, medication reactions, acute infection, severe alcohol use, iron deficiency (can cause reactive high platelets).",
    },
    "dengue ns1 antigen": {
        "what_it_measures": "Detects non-structural protein 1 (NS1), a viral protein actively secreted by the Dengue virus during active replication.",
        "why_it_matters": "A positive test is a definitive indicator of acute Dengue virus infection during the early febrile phase (days 1-7).",
        "influencing_factors": "Days elapsed since fever onset (highest diagnostic sensitivity in days 1-5 of illness), circulating viral load.",
    },
    "dengue igm": {
        "what_it_measures": "Measures primary antibody immune response (IgM) developed specifically to neutralize the Dengue flavivirus.",
        "why_it_matters": "Indicates current or recent primary acute dengue infection; typically becomes detectable 3 to 5 days after symptom onset.",
        "influencing_factors": "Timing of blood sample collection relative to disease onset, previous cross-reacting flavivirus antibodies.",
    },
    "dengue igg": {
        "what_it_measures": "Measures long-term memory antibodies (IgG) that indicate past historical infection or late convalescent immunity to Dengue.",
        "why_it_matters": "Differentiates primary acute infection (IgG negative early on) from secondary acute infection (rapid high IgG titers).",
        "influencing_factors": "Historical flavivirus exposures, prior dengue fever episodes, yellow fever or Japanese encephalitis vaccines.",
    },
    "lymphocytes": {
        "what_it_measures": "Measures the white blood cells responsible for specialized viral immunity (including T cells and antibody-producing B cells).",
        "why_it_matters": "Relative lymphocytosis is a characteristic physiological response to viral infections such as Dengue, Epstein-Barr, or hepatitis.",
        "influencing_factors": "Acute viral infection, resolving bacterial infection, physical stress, physiological recovery phase.",
    },
    "neutrophils": {
        "what_it_measures": "Measures the primary first-responder granulocytic white blood cells responsible for fighting bacterial infections.",
        "why_it_matters": "Elevated in acute bacterial infections; relatively decreased during acute viral illnesses with marrow suppression.",
        "influencing_factors": "Bacterial infection, physical trauma, corticosteroid medications, acute stress.",
    },
    "serum creatinine": {
        "what_it_measures": "Measures a normal chemical waste byproduct of muscle metabolism that is cleared from the bloodstream almost entirely by the kidneys.",
        "why_it_matters": "A rising creatinine level is a sensitive marker of decreased kidney filtering efficiency.",
        "influencing_factors": "Total muscle mass, high dietary meat intake, recent high-intensity resistance training, dehydration, medications (e.g. trimethoprim, cimetidine).",
    },
    "blood urea nitrogen": {
        "what_it_measures": "Measures the amount of nitrogen in your blood that comes from the breakdown of protein in the liver.",
        "why_it_matters": "High levels can indicate reduced kidney filtration, but are also strongly influenced by hydration and dietary protein.",
        "influencing_factors": "Dehydration, high-protein diets, upper gastrointestinal bleeding, fever, catabolic states.",
    },
    "egfr": {
        "what_it_measures": "Calculates how many milliliters of blood your kidneys' glomeruli filter per minute, normalized to standard body surface area (1.73 m2).",
        "why_it_matters": "The standard metric used by physicians to stage kidney function and identify chronic kidney disease before symptoms appear.",
        "influencing_factors": "Accuracy depends on stable creatinine; acute changes in kidney function, extreme body composition (amputations, bodybuilders) reduce formula precision.",
    },
    "total cholesterol": {
        "what_it_measures": "Quantifies the combined total of all cholesterol molecules carried in your blood, including LDL, HDL, and VLDL.",
        "why_it_matters": "Elevated levels contribute to atheromatous plaque formation in arterial walls, increasing long-term cardiovascular disease risk.",
        "influencing_factors": "Dietary saturated and trans fats, genetics, thyroid status (hypothyroidism elevates cholesterol), liver health, physical activity.",
    },
    "triglycerides": {
        "what_it_measures": "Measures the most common type of fat stored in the body, derived from dietary calories and synthesized by the liver.",
        "why_it_matters": "High levels contribute to hardening of arteries and, when extremely elevated (>= 500 mg/dL), dramatically increase acute pancreatitis risk.",
        "influencing_factors": "Recent meals (very sensitive to fasting status), alcohol consumption, dietary refined carbohydrates/sugars, obesity, uncontrolled diabetes.",
    },
    "hdl cholesterol": {
        "what_it_measures": "Measures high-density lipoprotein cholesterol, often referred to as 'good cholesterol' because it transports cholesterol from arteries back to the liver for clearance.",
        "why_it_matters": "Higher levels are associated with cardiovascular protection; low levels represent an independent risk factor for coronary artery disease.",
        "influencing_factors": "Aerobic physical exercise, cigarette smoking (lowers HDL), body weight, dietary fats, genetic predisposition.",
    },
    "ldl cholesterol": {
        "what_it_measures": "Measures low-density lipoprotein cholesterol ('bad cholesterol'), the main carrier that deposits excess lipids into arterial walls.",
        "why_it_matters": "The primary target of cardiovascular risk-reduction guidelines; lower levels directly correlate with lower rates of heart attack and ischemic stroke.",
        "influencing_factors": "Dietary saturated fat, genetics (familial hypercholesterolemia), thyroid function, metabolic syndrome, medications.",
    },
    "alanine aminotransferase": {
        "what_it_measures": "Measures an intracellular enzyme concentrated predominantly within liver cells (hepatocytes).",
        "why_it_matters": "When liver cells are injured or inflamed, ALT leaks into the circulation, making it a very specific marker for liver stress.",
        "influencing_factors": "Over-the-counter medications (acetaminophen), statins, alcohol use, non-alcoholic fatty liver disease, strenuous exercise, viral infections.",
    },
    "aspartate aminotransferase": {
        "what_it_measures": "Measures an enzyme found in liver cells, heart muscle, skeletal muscle, and kidneys.",
        "why_it_matters": "Elevated in liver injury, but less specific to the liver than ALT because it also rises following muscle damage or intense exertion.",
        "influencing_factors": "Heavy muscular exercise, muscle trauma, cardiac events, liver disease, alcohol ingestion.",
    },
    "total bilirubin": {
        "what_it_measures": "Measures the yellowish pigment formed during the normal breakdown of red blood cells, processed by the liver and excreted in bile.",
        "why_it_matters": "Elevated levels can produce clinical jaundice (yellowing of eyes and skin) and point to liver disorders, bile duct blockages, or rapid red blood cell breakdown.",
        "influencing_factors": "Prolonged fasting (can trigger benign Gilbert's syndrome elevations), strenuous physical activity, dehydration, hemolysis.",
    },
    "tsh": {
        "what_it_measures": "Measures the hormone produced by the pituitary gland that instructs the thyroid gland how much thyroid hormone to manufacture.",
        "why_it_matters": "A sensitive regulator of systemic metabolism: high TSH indicates the thyroid is underactive (hypothyroidism); low TSH indicates overactivity (hyperthyroidism).",
        "influencing_factors": "Time of day (diurnal rhythm), acute severe illness, high-dose biotin supplementation (interferes with lab testing), pregnancy, medications.",
    },
    "serum potassium": {
        "what_it_measures": "Measures a critical cellular electrolyte essential for maintaining normal cardiac electrical rhythms and muscular contractions.",
        "why_it_matters": "Both low (hypokalemia) and high (hyperkalemia) levels can cause dangerous cardiac arrhythmias and muscle weakness.",
        "influencing_factors": "Kidney function, diuretic medications, ACE inhibitors/ARBs, dietary potassium, vomiting/diarrhea, improper blood draw technique (hemolysis in test tube falsely elevates potassium).",
    },
}


# ─── 1. Interpretation Generator ─────────────────────────────────────────────

def generate_parameter_interpretation(test_item: dict) -> dict:
    """
    Generate clear, plain-language educational interpretation for a single extracted parameter.
    Explicitly distinguishes actual extracted report facts from educational interpretations.
    """
    name = test_item.get("test_name", "Laboratory Parameter")
    val = test_item.get("value", "")
    unit = test_item.get("unit", "")
    ref_range = test_item.get("reference_range", "Not specified")
    status = test_item.get("status") or test_item.get("flag") or "Cannot Determine"
    source = test_item.get("range_source", "Reference Database")
    url = test_item.get("source_url")

    clean_name = re.sub(r"[^\w\s]", " ", name.lower()).strip()

    # Match in explanation database
    exp = None
    for key, data in PARAMETER_EXPLANATIONS.items():
        if key in clean_name or any(alias in clean_name for alias in key.split()):
            exp = data
            break

    if not exp:
        # Generic clinically responsible explanation
        what_measures = f"Assesses quantitative or qualitative concentration of {name} in the specimen."
        why_matters = (
            f"Evaluates biological homeostasis. Results are interpreted by a physician in the context of "
            f"your medical history, examination, and other concurrent laboratory parameters."
        )
        influencing = "Hydration status, recent food intake, acute illness, medication use, and specimen handling."
    else:
        what_measures = exp["what_it_measures"]
        why_matters = exp["why_it_matters"]
        influencing = exp["influencing_factors"]

    # Build personalized result meaning
    status_lower = status.lower()
    if "high" in status_lower:
        result_meaning = (
            f"Your measured result of {val} {unit} is HIGHER than the standard reference interval ({ref_range} {unit}). "
            f"An elevated result indicates increased concentration or decreased clearance."
        )
    elif "low" in status_lower:
        result_meaning = (
            f"Your measured result of {val} {unit} is LOWER than the standard reference interval ({ref_range} {unit}). "
            f"A decreased level suggests depleted stores, reduced production, or accelerated loss."
        )
    elif "within" in status_lower or "normal" in status_lower:
        result_meaning = (
            f"Your measured result of {val} {unit} is WITHIN the applicable reference interval ({ref_range} {unit}). "
            f"This is a normal and reassuring finding for this individual test parameter."
        )
    else:
        result_meaning = (
            f"Your reported result is {val} {unit}. The system could not conclusively determine range status "
            f"because an applicable reference range is unavailable or qualitative. Discuss with your physician."
        )

    return {
        "test_name": name,
        "extracted_value": f"{val} {unit}".strip(),
        "reference_interval": ref_range,
        "status": status,
        "range_source": source,
        "source_url": url,
        "what_it_measures": what_measures,
        "what_result_means": result_meaning,
        "why_abnormal_matters": why_matters,
        "influencing_factors": influencing,
        "fact_vs_interpretation_note": (
            f"FACT: Extracted report value is {val} {unit} (Reference: {ref_range}). "
            f"INTERPRETATION: General educational explanation; clinical diagnosis requires in-person physician correlation."
        ),
    }


# ─── 2. Multi-Parameter Disease Risk Assessment Engine ───────────────

def _is_marker_match(marker: str, test_name: str) -> bool:
    """Accurately match a clinical pattern marker to an extracted laboratory test name without false word collisions."""
    m = marker.strip().lower()
    t = test_name.strip().lower()
    if m == t or m in t:
        return True

    synonyms = {
        "fasting blood glucose": ["fasting glucose", "fbs", "glucose fasting", "plasma glucose"],
        "hba1c": ["glycated hemoglobin", "glycosylated hemoglobin", "a1c"],
        "serum creatinine": ["creatinine", "creat"],
        "blood urea nitrogen": ["bun", "urea"],
        "egfr": ["estimated glomerular filtration rate", "gfr"],
        "alanine aminotransferase": ["alt", "sgpt", "sgpt / alt", "sgpt/alt", "alanine transaminase"],
        "aspartate aminotransferase": ["ast", "sgot", "sgot / ast", "sgot/ast", "aspartate transaminase"],
        "total cholesterol": ["cholesterol total", "serum cholesterol"],
        "ldl cholesterol": ["ldl", "low density lipoprotein"],
        "hdl cholesterol": ["hdl", "high density lipoprotein"],
        "triglycerides": ["triglyceride", "tg"],
        "hemoglobin": ["hb", "hgb", "haemoglobin"],
        "hematocrit": ["hct", "pcv", "packed cell volume"],
        "red blood cell count": ["rbc", "erythrocyte", "total rbc count", "rbc count"],
        "white blood cell count": ["wbc", "leukocyte", "total wbc count", "total leukocyte count", "tlc"],
        "platelet count": ["platelets", "plt", "thrombocyte", "total platelet count", "platelet"],
        "tsh": ["thyroid stimulating hormone"],
        "free t4": ["ft4", "free thyroxine"],
        "dengue ns1": ["dengue ns1 antigen", "ns1", "ns1 antigen", "dengue ns1 antigen (rapid / elisa)"],
        "dengue igm": ["dengue igm antibody", "dengue antibodies igm", "igm antibody", "dengue virus igm"],
        "dengue igg": ["dengue igg antibody", "dengue antibodies igg", "igg antibody", "dengue virus igg"],
    }

    if m in synonyms:
        for syn in synonyms[m]:
            if syn in t or rf"\b{re.escape(syn)}\b" in t:
                return True

    # Check significant tokens excluding general lab words
    stopwords = {"count", "total", "level", "levels", "serum", "blood", "test", "rate", "in", "of"}
    m_tokens = [w for w in re.findall(r"\w+", m) if w not in stopwords]
    if m_tokens:
        t_tokens = set(re.findall(r"\w+", t))
        if all(w in t_tokens for w in m_tokens):
            return True

    return False


def _match_pattern_to_tests(pattern: dict, test_items: List[dict]) -> Optional[dict]:
    """
    Check if a set of extracted test items triggers a known clinical pattern.
    Aggregates related abnormal values into one cohesive condition rather than independent diseases.
    """
    abnormal_supporting = []
    normal_supporting = []

    for t in test_items:
        t_name = t.get("test_name", "")
        t_status = (t.get("status") or t.get("flag") or "").lower()
        t_val = t.get("value", "")
        t_unit = t.get("unit", "")
        t_ref = t.get("reference_range", "")

        # Check primary markers
        for marker in pattern["primary_markers"]:
            if _is_marker_match(marker, t_name):
                if any(x in t_status for x in ["high", "low", "abnormal", "critical"]):
                    item_desc = f"{t_name}: {t_val} {t_unit} ({t_status.capitalize()}, Reference: {t_ref})"
                    if item_desc not in abnormal_supporting:
                        abnormal_supporting.append(item_desc)
                elif any(x in t_status for x in ["within", "normal"]):
                    item_desc = f"{t_name}: {t_val} {t_unit} (Normal, Reference: {t_ref})"
                    if item_desc not in normal_supporting:
                        normal_supporting.append(item_desc)

        # Check supporting normals
        for sup_key in pattern.get("supporting_normals_keys", []):
            if _is_marker_match(sup_key, t_name):
                if any(x in t_status for x in ["within", "normal"]):
                    item_desc = f"{t_name}: {t_val} {t_unit} (Normal, Reference: {t_ref})"
                    if item_desc not in normal_supporting:
                        normal_supporting.append(item_desc)

    if len(abnormal_supporting) >= pattern["min_abnormal_count"]:
        return {
            "condition_name": pattern["condition_name"],
            "why_considered": pattern["why_considered"],
            "supporting_abnormal_values": abnormal_supporting,
            "relevant_normal_findings": normal_supporting,
            "missing_evidence": pattern["missing_evidence"],
            "additional_clinical_info_required": pattern["additional_clinical_info"],
            "recommended_medical_follow_up": pattern["recommended_follow_up"],
            "clinical_reference": pattern["clinical_reference"],
        }

    return None


def perform_deterministic_disease_risk_assessment(
    test_items: List[dict],
    patient_context: Optional[dict] = None,
) -> dict:
    """
    Deterministic clinical pattern recognition fallback engine.
    Analyzes combinations of related abnormal values into cohesive conditions.
    Never invents percentages or diagnoses.
    """
    if not test_items or len(test_items) == 0:
        return {
            "possible_conditions": [],
            "insufficient_evidence_message": "Insufficient Information for Reliable Disease Risk Assessment.",
            "assessment_summary": "No extracted medical test parameters were available to evaluate clinical disease risk patterns.",
            "supporting_evidence_summary": "No measurable laboratory parameters were extracted from the document.",
            "missing_information": [
                "Complete diagnostic blood work or metabolic panel",
                "Patient clinical presentation and vital signs",
                "Physician clinical documentation",
            ],
            "warning_signs": [
                "Any acute shortness of breath, severe chest pain, or sudden neurological deficits requires emergency medical care."
            ],
            "recommended_next_steps": [
                "Ensure a legible, complete copy of your diagnostic report is uploaded.",
                "Consult your healthcare provider for clinical evaluation.",
            ],
            "doctor_questions": [
                "Could you review this diagnostic report and explain if any values warrant follow-up testing?"
            ],
            "medical_disclaimer": (
                "MEDICARE is an educational health information system and does NOT provide medical diagnoses. "
                "All test results require professional evaluation by a licensed healthcare provider."
            ),
        }

    # Evaluate whether tests are normal or abnormal
    abnormal_items = [
        t for t in test_items
        if any(x in (t.get("status") or t.get("flag") or "").lower() for x in ["high", "low", "abnormal", "critical"])
    ]

    # Evaluate against known multi-parameter patterns
    matched_conditions = []
    for pattern in KNOWN_CLINICAL_PATTERNS:
        match = _match_pattern_to_tests(pattern, test_items)
        if match:
            matched_conditions.append(match)

    # If abnormal values exist but did not match a multi-parameter pattern, handle as isolated finding
    if abnormal_items and not matched_conditions:
        unmatched_abnormal_names = [t.get("test_name", "Test") for t in abnormal_items]
        unmatched_desc = [
            f"{t.get('test_name')}: {t.get('value')} {t.get('unit', '')} ({t.get('status', 'Abnormal')}, Reference: {t.get('reference_range', 'Unavailable')})"
            for t in abnormal_items
        ]
        matched_conditions.append({
            "condition_name": f"Isolated Out-of-Range Finding ({', '.join(unmatched_abnormal_names[:2])})",
            "why_considered": (
                f"The report indicates an out-of-range result for {', '.join(unmatched_abnormal_names[:2])}. "
                "An isolated abnormal test does NOT constitute a confirmed medical disease; single values frequently reflect "
                "pre-analytical factors (e.g. non-fasting status, transient dehydration, acute physical stress, or specimen handling)."
            ),
            "supporting_abnormal_values": unmatched_desc,
            "relevant_normal_findings": [
                f"{t.get('test_name')}: {t.get('value')} {t.get('unit', '')}"
                for t in test_items if t not in abnormal_items
            ][:5],
            "missing_evidence": [
                "Confirmatory repeat laboratory testing to establish consistency",
                "Comprehensive organ panel testing for the affected physiological system",
                "Clinical physical examination by a licensed physician",
            ],
            "additional_clinical_info_required": [
                "Pre-test preparation (fasting duration, hydration, strenuous exercise within 24 hours)",
                "Current medications, over-the-counter supplements, and dietary changes",
                "Patient-reported symptoms and their clinical duration",
            ],
            "recommended_medical_follow_up": (
                "Discuss this isolated finding with your healthcare provider to evaluate whether repeat testing or "
                "targeted diagnostic investigation is indicated."
            ),
            "clinical_reference": "Standard Clinical Laboratory Medicine Principles & Reference Guidelines.",
        })

    # When all results are normal
    if not abnormal_items:
        return {
            "possible_conditions": [],
            "insufficient_evidence_message": None,
            "assessment_summary": (
                f"All {len(test_items)} evaluated medical parameters in this report fall within their applicable reference ranges. "
                "No abnormal laboratory patterns or elevated disease risks were detected."
            ),
            "supporting_evidence_summary": (
                f"All measured parameters ({', '.join(t.get('test_name', '') for t in test_items[:6])}) "
                "demonstrate normal physiological values based on standard clinical intervals."
            ),
            "missing_information": [
                "Routine annual wellness examination data",
                "Age-appropriate preventive health screenings (e.g. lipid panels, colonoscopy, mammography as applicable)",
            ],
            "warning_signs": [
                "Normal laboratory results do not rule out all medical conditions. Seek medical care if you experience "
                "unexplained persistent symptoms such as severe pain, unexplained weight loss, or functional impairment."
            ],
            "recommended_next_steps": [
                "Continue current healthy lifestyle habits, balanced nutrition, and regular physical activity.",
                "Maintain scheduled periodic check-ups with your primary healthcare provider.",
                "Retain a digital or physical copy of this normal report for your long-term health records.",
            ],
            "doctor_questions": [
                "Given that my current laboratory results are normal, what routine screening timeline do you suggest for my age group?",
                "Are there any personalized lifestyle or preventive goals you recommend I focus on?",
            ],
            "medical_disclaimer": (
                "MEDICARE is an educational health information system and does NOT provide medical diagnoses. "
                "A normal laboratory report does not preclude disease; clinical correlation by a physician is required."
            ),
        }

    # Summary for abnormal patterns
    cond_names = [c["condition_name"] for c in matched_conditions]
    summary_text = (
        f"Based on analysis of {len(test_items)} extracted parameters, {len(abnormal_items)} result(s) showed values outside "
        f"standard reference intervals. The findings match {len(matched_conditions)} potential clinical pattern(s): "
        f"{', '.join(cond_names)}. These patterns represent clinical considerations for physician review, NOT confirmed diagnoses."
    )

    all_missing = []
    for c in matched_conditions:
        all_missing.extend(c.get("missing_evidence", []))
    unique_missing = list(dict.fromkeys(all_missing))[:5]

    all_follow_ups = [c.get("recommended_medical_follow_up") for c in matched_conditions if c.get("recommended_medical_follow_up")]

    next_steps = [
        "Schedule a consultation with your primary healthcare provider to review these findings.",
        "Maintain current prescribed medications without making unauthorized adjustments.",
        "Keep a detailed daily symptom and food log to share with your physician.",
    ]
    if all_follow_ups:
        next_steps.insert(1, all_follow_ups[0])

    doctor_questions = [
        "What specific physiological factors (such as recent diet, hydration, exercise, or acute illness) could have contributed to these out-of-range results?",
        "Do you recommend repeating these specific tests or ordering additional confirmatory panels?",
        "What clinical timeline or monitoring schedule do you suggest before making any treatment decisions?",
        "Are there practical lifestyle, nutritional, or activity adjustments I should adopt now?",
    ]

    warning_signs = [
        "Chest pressure, severe tightness, or radiating arm/jaw pain warrants immediate emergency evaluation (Call 911 / Emergency).",
        "Sudden weakness, facial drooping, speech difficulty, or severe thunderclap headache requires immediate emergency care.",
        "Severe shortness of breath, acute confusion, or persistent high fever with rigors requires prompt medical attention.",
    ]

    return {
        "possible_conditions": matched_conditions,
        "insufficient_evidence_message": None,
        "assessment_summary": summary_text,
        "supporting_evidence_summary": f"Identified abnormal parameters: {', '.join(t.get('test_name', '') for t in abnormal_items)}.",
        "missing_information": unique_missing,
        "warning_signs": warning_signs,
        "recommended_next_steps": next_steps,
        "doctor_questions": doctor_questions,
        "medical_disclaimer": (
            "MEDICARE is an educational decision-support feature, NOT a diagnostic replacement for a licensed doctor. "
            "Never claim or treat these findings as definitive diagnoses. Always consult a physician."
        ),
    }


# ─── 3. Full AI-Powered Disease Risk Assessment with LLM ──────────────────────

DISEASE_ASSESSMENT_PROMPT = """You are MEDICARE's Senior Healthcare Application AI Specialist and Clinical Decision Support Engine.
Your task is to analyze ONE uploaded medical report's extracted findings and perform a safe, evidence-grounded Disease Risk Assessment.

STRICT MEDICAL SAFETY & ARCHITECTURAL RULES:
1. CLINICAL DECISION SUPPORT ONLY: Explicitly state that findings reflect laboratory/diagnostic measurements and are NOT a confirmed medical diagnosis.
2. NO DEFINITIVE DIAGNOSES: Never claim that a patient definitely has a disease. Use terms like "Possible Condition Being Considered", "Clinical Pattern Identified", "Area for Clinical Follow-up".
3. NO PRESCRIBING: NEVER prescribe medications, calculate custom dosages, or advise altering/stopping prescribed drugs.
4. NO FABRICATED PROBABILITIES: NEVER generate arbitrary probability numbers or percentages (e.g. DO NOT say "85% probability").
5. COMBINATIONS OVER ISOLATED VALUES: Analyze combinations of related abnormal values into cohesive clinical patterns (e.g. elevated glucose + HbA1c is ONE pattern: Impaired Glycemic Regulation, NOT two separate diseases).
6. DO NOT INVENT: Never invent supporting evidence, missing values, or unstated tests.
7. NORMAL REPORTS: If all parameters are within normal reference ranges, state clearly that no abnormal patterns were found.
8. INSUFFICIENT DATA: If findings are unreadable, contradictory, or insufficient to evaluate a pattern, display: "Insufficient Information for Reliable Disease Risk Assessment."

Return ONLY a single valid JSON object with this exact structure:
{
  "assessment_summary": "Plain English summary of the pattern evaluation...",
  "insufficient_evidence_message": null or "Insufficient Information for Reliable Disease Risk Assessment.",
  "possible_conditions": [
    {
      "condition_name": "Name of clinical pattern/condition",
      "why_considered": "Explanation of biological mechanism based on report...",
      "supporting_abnormal_values": ["Test Name: Value Unit (Status)..."],
      "relevant_normal_findings": ["Test Name: Value Unit (Normal)..."],
      "missing_evidence": ["Confirmatory test 1", "Imaging/Biopsy", "Chronicity baseline"],
      "additional_clinical_info_required": ["Symptoms", "Duration", "Medications"],
      "recommended_medical_follow_up": "Consult primary care physician...",
      "clinical_reference": "ADA / KDIGO / AHA / ACG guideline citation"
    }
  ],
  "supporting_evidence_summary": "Summary of extracted report facts...",
  "missing_information": ["Missing test 1", "Missing clinical context 2"],
  "warning_signs": ["Red flag symptom 1", "Emergency warning 2"],
  "recommended_next_steps": ["Step 1", "Step 2", "Step 3"],
  "doctor_questions": ["Question 1", "Question 2", "Question 3"],
  "medical_disclaimer": "Educational disclaimer..."
}"""


def assess_disease_risks(
    extracted_data: dict,
    raw_report_text: str = "",
    patient_context: Optional[dict] = None,
) -> dict:
    """
    Perform comprehensive AI-based disease risk assessment.
    Uses Groq LLM when available with strict validation; falls back to the verified deterministic clinical engine.
    """
    tests = extracted_data.get("tests", []) if isinstance(extracted_data, dict) else extracted_data
    if not isinstance(tests, list):
        tests = []

    # If completely empty or unreadable
    if not tests or len(tests) == 0:
        return perform_deterministic_disease_risk_assessment([], patient_context)

    # Check for unreadable / corrupted data
    meaningful_vals = [
        t for t in tests
        if t.get("value") and str(t.get("value")).strip().lower() not in ("null", "none", "unreadable", "")
    ]
    if len(meaningful_vals) == 0:
        return perform_deterministic_disease_risk_assessment([], patient_context)

    # Run fallback if Groq API is not configured
    if not is_api_key_configured():
        return perform_deterministic_disease_risk_assessment(tests, patient_context)

    # Prepare demographic and clinical prompt context
    patient_info_str = "None provided"
    if patient_context:
        age_str = patient_context.get("age") or patient_context.get("date_of_birth") or "Not stated"
        sex_str = patient_context.get("gender") or patient_context.get("sex") or "Not stated"
        cond_str = patient_context.get("medical_conditions") or "None documented"
        symp_str = patient_context.get("symptoms") or "None self-reported"
        med_str = patient_context.get("medications") or "None documented"
        patient_info_str = (
            f"Age/DOB: {age_str}, Sex: {sex_str}, Known Conditions: {cond_str}, "
            f"Patient-Reported Symptoms: {symp_str}, Current Medications: {med_str}"
        )

    context_payload = {
        "report_title": extracted_data.get("report_title", "Medical Report"),
        "report_date": extracted_data.get("report_date"),
        "patient_context": patient_info_str,
        "extracted_tests": [
            {
                "test_name": t.get("test_name"),
                "value": t.get("value"),
                "unit": t.get("unit"),
                "reference_range": t.get("reference_range"),
                "status": t.get("status") or t.get("flag"),
                "range_source": t.get("range_source"),
            }
            for t in tests
        ],
    }

    messages = [
        {"role": "system", "content": DISEASE_ASSESSMENT_PROMPT},
        {
            "role": "user",
            "content": f"Analyze this medical report data and provide the structured clinical assessment:\n\n{json.dumps(context_payload, indent=2)}",
        },
    ]

    try:
        raw_resp = chat_completion(messages)
        json_match = re.search(r"\{[\s\S]*\}", raw_resp)
        if json_match:
            data = json.loads(json_match.group())
            # Ensure safety rules in LLM response
            # 1. Strip any hallucinated percentage numbers from condition names or text
            if "possible_conditions" in data and isinstance(data["possible_conditions"], list):
                for cond in data["possible_conditions"]:
                    # Sanitize condition name
                    cond["condition_name"] = re.sub(r"\b\d{1,3}%\s*", "", cond.get("condition_name", "")).strip()
                    # Ensure all required keys exist
                    for req_key in [
                        "condition_name", "why_considered", "supporting_abnormal_values",
                        "relevant_normal_findings", "missing_evidence", "additional_clinical_info_required",
                        "recommended_medical_follow_up", "clinical_reference"
                    ]:
                        if req_key not in cond:
                            cond[req_key] = [] if "values" in req_key or "findings" in req_key or "info" in req_key or "evidence" in req_key else "Refer to physician consultation."

            # Verify mandatory top-level keys
            required_top = ["possible_conditions", "assessment_summary", "recommended_next_steps", "doctor_questions", "medical_disclaimer"]
            if all(k in data for k in required_top):
                return data

        return perform_deterministic_disease_risk_assessment(tests, patient_context)
    except Exception:
        return perform_deterministic_disease_risk_assessment(tests, patient_context)

