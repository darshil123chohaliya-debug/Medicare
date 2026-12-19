"""
MEDICARE — PDF RAG Service (Phase 2 stub)
Ingests PDF medical documents into ChromaDB and enables Q&A via LangChain RAG.
"""

import os
from pathlib import Path

PDF_UPLOAD_DIR  = os.getenv("PDF_UPLOAD_DIR",  "data/uploaded_pdfs")
CHROMA_DB_PATH  = os.getenv("CHROMA_DB_PATH",  "data/chroma_db")
COLLECTION_NAME = "medical_documents"


def _get_chroma_client():
    """Return a persistent ChromaDB client."""
    import chromadb
    Path(CHROMA_DB_PATH).mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=CHROMA_DB_PATH)


def ingest_pdf(pdf_path: str, user_id: int) -> dict:
    """
    Parse a PDF, chunk the text, embed it, and store in ChromaDB.

    Parameters
    ----------
    pdf_path : str — Absolute path to the PDF file.
    user_id  : int — Owner of the document.

    Returns
    -------
    dict with keys: success (bool), chunks_ingested (int), error (str|None)
    """
    try:
        from pypdf import PdfReader
        from langchain_text_splitters import RecursiveCharacterTextSplitter

        reader = PdfReader(pdf_path)
        full_text = "\n".join(
            page.extract_text() or "" for page in reader.pages
        )
        if not full_text.strip():
            return {"success": False, "chunks_ingested": 0, "error": "PDF appears to be empty or image-only."}

        splitter = RecursiveCharacterTextSplitter(chunk_size=800, chunk_overlap=100)
        chunks   = splitter.split_text(full_text)

        client     = _get_chroma_client()
        collection = client.get_or_create_collection(COLLECTION_NAME)
        doc_name   = Path(pdf_path).stem

        ids       = [f"u{user_id}_{doc_name}_{i}" for i in range(len(chunks))]
        metadatas = [{"user_id": user_id, "source": doc_name, "chunk": i} for i in range(len(chunks))]

        collection.add(documents=chunks, metadatas=metadatas, ids=ids)
        return {"success": True, "chunks_ingested": len(chunks), "error": None}

    except Exception as exc:
        return {"success": False, "chunks_ingested": 0, "error": str(exc)}


def query_documents(question: str, user_id: int, n_results: int = 5) -> str:
    """
    Retrieve relevant document chunks and generate an LLM answer.

    Parameters
    ----------
    question  : str — The user's question.
    user_id   : int — Only retrieve this user's documents.
    n_results : int — Number of top chunks to retrieve.

    Returns
    -------
    str — LLM answer grounded in the retrieved context.
    """
    try:
        from services.groq_service import chat_completion

        client     = _get_chroma_client()
        collection = client.get_or_create_collection(COLLECTION_NAME)

        results = collection.query(
            query_texts=[question],
            n_results=n_results,
            where={"user_id": user_id},
        )
        docs = results.get("documents", [[]])[0]
        if not docs:
            return "I couldn't find any relevant content in your uploaded documents. Please upload a PDF first."

        context = "\n\n---\n\n".join(docs)
        messages = [
            {
                "role": "system",
                "content": (
                    "You are MEDICARE's medical document assistant. "
                    "Answer the user's question based ONLY on the provided document context. "
                    "If the answer is not in the context, say so clearly."
                ),
            },
            {
                "role": "user",
                "content": f"Document context:\n{context}\n\nQuestion: {question}",
            },
        ]
        return chat_completion(messages)

    except Exception as exc:
        return f"Error querying documents: {exc}"


# ════════════════════════════════════════════════════════════════════════════════
# MEDICARE Phase 6 — Curated Healthcare Knowledge Base & RAG Integration
# ════════════════════════════════════════════════════════════════════════════════

HEALTHCARE_KB_COLLECTION = "healthcare_knowledge"

HEALTHCARE_KNOWLEDGE_DOCS = [
    # ── 1. General Health Information: Common Diseases ──────────────────────────
    {
        "id": "kb_dis_hypertension",
        "topic": "Hypertension (High Blood Pressure)",
        "category": "disease",
        "language": "en",
        "content": (
            "Hypertension (High Blood Pressure): Diagnosed when blood pressure consistently measures 130/80 mmHg or higher. "
            "Stage 1 is 130-139/80-89 mmHg; Stage 2 is >= 140/90 mmHg. Often called a 'silent killer' because it usually presents without noticeable symptoms until complications develop. "
            "Major risk factors include high dietary sodium (>2,000 mg/day), obesity, physical inactivity, chronic stress, tobacco use, and family history. "
            "Long-term risks of uncontrolled hypertension include coronary artery disease, heart failure, ischemic stroke, and chronic kidney disease. "
            "Management emphasizes lifestyle modifications (the DASH diet rich in vegetables, fruits, and low-fat dairy with reduced sodium, regular aerobic exercise 150 min/week, weight reduction) "
            "and evidence-based antihypertensive medications prescribed and monitored by a licensed physician."
        ),
    },
    {
        "id": "kb_dis_diabetes_t2",
        "topic": "Type 2 Diabetes Mellitus",
        "category": "disease",
        "language": "en",
        "content": (
            "Type 2 Diabetes Mellitus: A chronic metabolic disorder characterized by insulin resistance and relative insulin deficiency resulting in hyperglycemia. "
            "Common symptoms include increased thirst (polydipsia), frequent urination (polyuria, especially at night), unintended weight loss, chronic fatigue, blurred vision, and slow-healing sores or cuts. "
            "Diagnostic criteria: Fasting blood glucose >= 126 mg/dL, Glycated Hemoglobin (HbA1c) >= 6.5%, or random plasma glucose >= 200 mg/dL with classic symptoms. "
            "Management involves lifestyle adjustments (carbohydrate quality control, dietary fiber >= 30g/day, consistent physical exercise), regular blood glucose self-monitoring, "
            "and physician-prescribed oral agents (e.g. metformin) or insulin therapy. Regular screening for diabetic retinopathy, nephropathy, and neuropathy is critical."
        ),
    },
    {
        "id": "kb_dis_asthma",
        "topic": "Asthma & Bronchial Hyperreactivity",
        "category": "disease",
        "language": "en",
        "content": (
            "Asthma: A chronic inflammatory disease of the airways that causes bronchial hyperresponsiveness, mucosal edema, and mucus hypersecretion. "
            "Key symptoms include recurrent episodes of wheezing, shortness of breath, chest tightness, and coughing, particularly at night or in early morning. "
            "Common triggers include viral respiratory infections, allergens (dust mites, pollen, pet dander), tobacco smoke, cold dry air, chemical fumes, and exercise. "
            "Diagnosis is confirmed with spirometry demonstrating reversible airflow obstruction. "
            "Management relies on trigger avoidance, fast-acting rescue bronchodilators (e.g., albuterol/salbutamol) for acute symptoms, and daily inhaled corticosteroids for maintenance."
        ),
    },
    {
        "id": "kb_dis_gerd",
        "topic": "Gastroesophageal Reflux Disease (GERD)",
        "category": "disease",
        "language": "en",
        "content": (
            "Gastroesophageal Reflux Disease (GERD): Occurs when stomach acid repeatedly flows back into the esophagus due to transient relaxations or weakness of the lower esophageal sphincter (LES). "
            "Primary symptoms are heartburn (a burning retrosternal sensation usually after eating) and acid regurgitation. Atypical symptoms include chronic dry cough, hoarseness, globus sensation, and disrupted sleep. "
            "Dietary triggers include fatty/fried foods, caffeine, chocolate, citrus fruits, tomatoes, alcohol, and spicy items. "
            "Key lifestyle interventions: eating smaller meals, avoiding lying down within 2 to 3 hours after eating, elevating the head of the bed by 6 inches, and maintaining a healthy body weight. "
            "Medical therapies under doctor supervision include antacids, H2 receptor blockers, and proton pump inhibitors (PPIs)."
        ),
    },
    {
        "id": "kb_dis_cold_vs_flu",
        "topic": "Common Cold vs. Influenza (Flu)",
        "category": "disease",
        "language": "en",
        "content": (
            "Common Cold vs. Influenza Comparison: Both are viral respiratory infections, but influenza is typically more abrupt, severe, and prone to complications. "
            "Common Cold: Usually caused by rhinoviruses; onset is gradual over 1-2 days; symptoms center on sore throat, runny/stuffy nose, sneezing, and mild cough; fever is rare in adults. "
            "Influenza (Flu): Caused by influenza A or B viruses; onset is sudden and rapid; presents with high fever (100°F-102°F or higher), prominent muscle and body aches (myalgia), extreme fatigue, dry cough, and chills. "
            "Management: Antibiotics are COMPLETELY INEFFECTIVE against both because they are viral. Treatment is supportive: abundant fluid hydration, adequate rest, and over-the-counter pain/fever relievers if approved by a clinician. "
            "Flu complications can include secondary bacterial pneumonia, particularly in elderly individuals or those with underlying lung disease."
        ),
    },
    {
        "id": "kb_dis_migraine_headache",
        "topic": "Headaches & Migraine Classification",
        "category": "disease",
        "language": "en",
        "content": (
            "Headache Overview: Tension headaches are the most frequent primary headache type, characterized by dull, band-like bilateral pressure around the forehead and temples without nausea. "
            "Migraine headaches are moderate-to-severe throbbing or pulsating headaches, typically unilateral, worsened by physical activity, and accompanied by nausea, vomiting, photophobia (light sensitivity), or phonophobia (sound sensitivity). "
            "Some migraines are preceded by a visual aura (flashing lights, zigzag lines, blind spots). "
            "RED FLAG WARNING: Any sudden, excruciating 'thunderclap' headache (worst headache of life reaching peak in seconds), headache accompanied by stiff neck, fever, confusion, seizure, or focal neurological deficits requires immediate emergency evaluation."
        ),
    },
    {
        "id": "kb_dis_osteoarthritis",
        "topic": "Osteoarthritis & Joint Health",
        "category": "disease",
        "language": "en",
        "content": (
            "Osteoarthritis: A progressive joint disorder characterized by the breakdown of articular cartilage and underlying bone, most frequently affecting knees, hips, hands, and the spine. "
            "Hallmark symptoms are joint pain during or after movement, morning stiffness lasting under 30 minutes, tenderness, reduced flexibility, and crepitus (grating sensation). "
            "Risk factors include age, previous joint injury, obesity (which adds mechanical stress to weight-bearing joints), and repetitive occupational stress. "
            "Conservative management focuses on low-impact aerobic exercise (swimming, cycling, walking), quadriceps strengthening, weight management, supportive footwear, and heat/cold therapy."
        ),
    },

    # ── 2. Medical Terminology ──────────────────────────────────────────────────
    {
        "id": "kb_term_medical_basics",
        "topic": "Basic Medical Terminology Explained",
        "category": "terminology",
        "language": "en",
        "content": (
            "Essential Medical Terminology for Patients: "
            "• Systolic vs. Diastolic Blood Pressure: Systolic (the upper number) measures the pressure in arteries when the heart contracts. Diastolic (the lower number) measures arterial pressure when the heart rests between beats. "
            "• Hyperglycemia vs. Hypoglycemia: Hyperglycemia means abnormally elevated blood glucose; Hypoglycemia means dangerously low blood glucose (<70 mg/dL), presenting with shakiness, sweating, palpitations, and confusion. "
            "• Acute vs. Chronic: An acute condition has a rapid onset and relatively short duration (e.g., acute bronchitis); a chronic condition persists for 3 months or longer (e.g., hypertension, diabetes). "
            "• Benign vs. Malignant: Benign refers to non-cancerous growth that does not invade surrounding tissue; malignant describes cancerous cells capable of invasive growth and metastasis. "
            "• Bacteria vs. Viruses: Bacteria are single-celled organisms that can be treated with specific antibiotics; viruses are microscopic genetic packets that require host cells to replicate and cannot be killed by antibiotics. "
            "• Prophylaxis: Preventive treatment or action taken to avert disease rather than treating after onset."
        ),
    },

    # ── 3. Medication Information & Safety ──────────────────────────────────────
    {
        "id": "kb_med_paracetamol",
        "topic": "Paracetamol (Acetaminophen) Information & Precautions",
        "category": "medication",
        "language": "en",
        "content": (
            "Paracetamol (Acetaminophen) Educational Profile: "
            "• Common Uses: Used for the temporary relief of mild-to-moderate pain (headaches, muscular aches, toothaches) and to reduce fever. Does NOT possess significant anti-inflammatory activity. "
            "• Daily Limits & Toxicity Caution: The maximum recommended daily dosage for healthy adults is 4,000 mg (4 grams) in 24 hours across ALL medication sources combined. In patients with liver conditions, lower limits apply. "
            "• Liver Safety: Exceeding recommended doses can cause severe, irreversible liver injury (hepatotoxicity) or acute liver failure. Avoid combining with alcohol. Check combination cough/cold medications to prevent unintentional double-dosing. "
            "• Strict Safety Rule: MEDICARE is an educational AI assistant and NEVER prescribes medicines, computes custom doses, or advises changing doses. Always consult a qualified physician or pharmacist for medication guidance."
        ),
    },
    {
        "id": "kb_med_ibuprofen_nsaids",
        "topic": "Ibuprofen and NSAIDs Safety & Precautions",
        "category": "medication",
        "language": "en",
        "content": (
            "Ibuprofen and Non-Steroidal Anti-Inflammatory Drugs (NSAIDs) Profile: "
            "• Indications: Used for reducing pain, inflammation, swelling, and fever in conditions such as arthritis, dental pain, and sprains. "
            "• Gastrointestinal Precautions: NSAIDs inhibit protective prostaglandins in the gastric lining. They should always be taken with food, milk, or a full glass of water. Long-term or high-dose use increases the risk of gastric ulcers and GI bleeding. "
            "• Contraindications: Avoid or use with extreme caution in patients with active peptic ulcers, chronic kidney disease, uncontrolled hypertension, heart failure, and during the third trimester of pregnancy. "
            "• Important: Do not combine multiple NSAIDs (such as ibuprofen with naproxen or high-dose aspirin) without explicit doctor instructions. Always consult a healthcare professional."
        ),
    },
    {
        "id": "kb_med_metformin",
        "topic": "Metformin Profile & Patient Guidance",
        "category": "medication",
        "language": "en",
        "content": (
            "Metformin Educational Profile: "
            "• Class & Action: An oral biguanide widely prescribed as a first-line medication for type 2 diabetes. Works primarily by reducing hepatic glucose production and improving peripheral insulin sensitivity without causing weight gain or hypoglycemia on its own. "
            "• Common Side Effects: Mild gastrointestinal disturbances including nausea, diarrhea, abdominal discomfort, and metallic taste. These side effects are minimized by taking metformin with or immediately after meals and by gradual dose titration under medical guidance. "
            "• Precautions: Requires regular monitoring of renal function (eGFR). Must be temporarily paused before certain iodinated radiographic contrast procedures. Long-term use may reduce Vitamin B12 absorption. "
            "• Prescription Policy: Only a qualified physician can prescribe metformin or adjust dosages. Never stop or modify your prescription without consulting your doctor."
        ),
    },
    {
        "id": "kb_med_antibiotics_stewardship",
        "topic": "Antibiotics (Amoxicillin) & Responsible Use",
        "category": "medication",
        "language": "en",
        "content": (
            "Antibiotic Guidance & Stewardship (e.g. Amoxicillin, Azithromycin): "
            "• Mechanism & Spectrum: Antibiotics kill or inhibit the growth of susceptible bacterial pathogens. They have ZERO efficacy against viral infections including common colds, influenza, COVID-19, and most sore throats. "
            "• Complete Prescribed Courses: When an antibiotic is legitimately prescribed by a physician, the entire prescribed course must be finished even if symptoms improve early, to prevent the survival of resistant bacterial strains. "
            "• Risks: Self-medication or inappropriate antibiotic use causes antimicrobial resistance (superbugs), allergic reactions, diarrhea, and disruptions of the gut microbiome. Never take leftover antibiotics or use someone else's prescription. Always consult a physician."
        ),
    },
    {
        "id": "kb_med_omeprazole_ppi",
        "topic": "Omeprazole & Proton Pump Inhibitors (PPIs)",
        "category": "medication",
        "language": "en",
        "content": (
            "Omeprazole and Proton Pump Inhibitors (PPIs): "
            "• Indications: Suppress gastric acid secretion by irreversibly inhibiting the H+/K+ ATPase pump in gastric parietal cells. Prescribed for GERD, erosive esophagitis, and peptic ulcer disease. "
            "• Administration: Most effective when taken 30 to 60 minutes before the first meal of the day (usually breakfast). "
            "• Precautions & Long-Term Considerations: Prolonged, unmonitored use has been associated with decreased absorption of vitamin B12, magnesium, and calcium, and increased risk of Clostridium difficile infection. "
            "• Prescription Guidance: Long-term therapy requires periodic review by a healthcare provider. Do not alter doses independently."
        ),
    },
    {
        "id": "kb_med_cetirizine",
        "topic": "Cetirizine & Antihistamines",
        "category": "medication",
        "language": "en",
        "content": (
            "Cetirizine (Second-Generation Antihistamine): "
            "• Action & Uses: Selectively blocks peripheral H1 histamine receptors. Used to alleviate symptoms of allergic rhinitis (sneezing, runny nose, itchy watery eyes) and chronic urticaria (hives). "
            "• Side Effects: Significantly less sedating than first-generation antihistamines (like diphenhydramine), but mild drowsiness or fatigue can still occur in some individuals. "
            "• Precautions: Exercise caution when operating machinery or driving when first taking it. Avoid concurrent excessive alcohol consumption. Dosage adjustments may be needed in kidney impairment. Always consult a healthcare provider."
        ),
    },
    {
        "id": "kb_med_atorvastatin",
        "topic": "Atorvastatin & Statin Medications",
        "category": "medication",
        "language": "en",
        "content": (
            "Atorvastatin (HMG-CoA Reductase Inhibitor / Statin): "
            "• Indications: Prescribed to lower low-density lipoprotein cholesterol (LDL-C) and triglycerides while raising HDL-C, significantly lowering cardiovascular event risk. "
            "• Common Side Effects & Warnings: Mild digestive complaints or headaches. Patients should report any unexplained muscle ache, tenderness, or weakness (myopathy/rhabdomyolysis) promptly to their doctor. "
            "• Monitoring: Periodic liver function and lipid panel testing are routinely ordered by doctors. Avoid excessive consumption of grapefruit or grapefruit juice, which can increase drug levels. Consult your cardiologist or physician."
        ),
    },

    # ── 4. Healthy Lifestyle Guidance ───────────────────────────────────────────
    {
        "id": "kb_life_nutrition",
        "topic": "Healthy Nutrition & Dietary Habits",
        "category": "lifestyle",
        "language": "en",
        "content": (
            "Evidence-Based Healthy Nutrition Guidelines: "
            "• Balanced Plate Model: Aim to fill half your plate with colorful vegetables and whole fruits, one quarter with whole intact grains (brown rice, oats, whole wheat, quinoa), and one quarter with lean protein sources (legumes, lentils, fish, poultry, tofu). "
            "• Dietary Fiber: Target 25 to 35 grams of dietary fiber per day to support gut health, lower LDL cholesterol, and stabilize post-prandial blood sugar. "
            "• Limits to Observe: Keep added sugars below 10% of total daily calories, reduce saturated fats (favoring monounsaturated and polyunsaturated fats like olive oil and nuts), and keep sodium intake under 2,000 mg (about one teaspoon of salt) per day. "
            "• Ultra-Processed Foods: Minimize intake of heavily processed packaged snacks, sweetened sodas, and processed meats."
        ),
    },
    {
        "id": "kb_life_hydration",
        "topic": "Hydration Guidelines & Fluid Balance",
        "category": "lifestyle",
        "language": "en",
        "content": (
            "Optimal Hydration and Fluid Balance: "
            "• Daily Intake Recommendation: For most healthy adults, a baseline fluid intake of 2.0 to 3.0 liters (approximately 8 to 12 glasses) of water daily is recommended. Requirements increase during hot weather, dry climates, vigorous physical activity, and febrile illness. "
            "• Signs of Dehydration: Persistent thirst, dark amber or cloudy urine, dry mucous membranes, fatigue, lightheadedness, and reduced urine output. "
            "• Best Fluid Choices: Plain water, unsweetened herbal infusions, and water-rich fresh vegetables and fruits (cucumbers, melons, oranges). Limit sugary beverages and excessive caffeine. "
            "• Clinical Note: Individuals with congestive heart failure, end-stage renal disease, or cirrhosis may require fluid restrictions under nephrology or cardiology supervision."
        ),
    },
    {
        "id": "kb_life_sleep_hygiene",
        "topic": "Sleep Hygiene & Restorative Rest",
        "category": "lifestyle",
        "language": "en",
        "content": (
            "Sleep Hygiene and Circadian Health: "
            "• Duration: Adults require 7 to 9 hours of restorative sleep per 24-hour cycle for optimal immune defense, cognitive processing, metabolic regulation, and cardiovascular recovery. "
            "• Sleep Consistency: Go to bed and wake up at the same time every day, including weekends, to synchronize your body's circadian rhythm. "
            "• Sleep Environment: Maintain a cool, quiet, and pitch-dark bedroom. Use blackout curtains or an eye mask if needed. "
            "• Evening Habits: Avoid blue light-emitting screens (smartphones, tablets, laptops) for at least 60 minutes before bedtime. Avoid caffeinated beverages 6 hours before sleep, avoid heavy or spicy meals late at night, and limit alcohol, which disrupts REM sleep architecture."
        ),
    },
    {
        "id": "kb_life_physical_activity",
        "topic": "Physical Activity & Fitness Guidelines",
        "category": "lifestyle",
        "language": "en",
        "content": (
            "WHO Physical Activity Recommendations for Adults (Ages 18-64): "
            "• Aerobic Exercise: At least 150 to 300 minutes of moderate-intensity aerobic physical activity (such as brisk walking, cycling, swimming, gardening) OR at least 75 to 150 minutes of vigorous-intensity aerobic activity (jogging, aerobics, fast cycling) throughout the week. "
            "• Muscle-Strengthening: Perform resistance exercises involving all major muscle groups (legs, hips, back, abdomen, chest, shoulders, arms) on 2 or more days per week. "
            "• Sedentary Behavior: Break up prolonged sitting every 30 to 60 minutes with brief standing, stretching, or light walking. "
            "• Benefits: Regular exercise significantly reduces the risk of all-cause mortality, cardiovascular disease, hypertension, type 2 diabetes, depression, and age-related cognitive decline."
        ),
    },
    {
        "id": "kb_life_preventive_screenings",
        "topic": "Routine Preventive Health Screenings",
        "category": "prevention",
        "language": "en",
        "content": (
            "Routine Preventive Health Screenings & Early Detection: "
            "• Blood Pressure Screening: Annual checks for adults with normal BP (<120/80 mmHg); more frequent if elevated or associated with risk factors. "
            "• Lipid Panel & Cardiovascular Assessment: Fasting lipid panel every 4 to 6 years in healthy adults, or annually if at elevated risk, measuring total cholesterol, LDL, HDL, and triglycerides. "
            "• Blood Glucose / HbA1c: Recommended every 3 years starting at age 35 for asymptomatic individuals, or sooner in those with overweight/obesity or risk factors. "
            "• Age-Appropriate Cancer Screenings: Cervical cancer screening (Pap smear/HPV test), mammography for breast cancer, and colorectal cancer screening starting at age 45. "
            "• Immunizations: Annual influenza vaccine, updated COVID-19 boosters, tetanus-diphtheria toxoid boosters every 10 years, and shingles/pneumococcal vaccines for older adults."
        ),
    },

    # ── 5. Emergency Red Flags & Urgent Symptoms ────────────────────────────────
    {
        "id": "kb_emergency_red_flags",
        "topic": "Emergency Warning Signs & Immediate Actions",
        "category": "emergency",
        "language": "en",
        "content": (
            "CRITICAL EMERGENCY WARNING SIGNS — IMMEDIATE ACTION REQUIRED: "
            "• Cardiac: Crushing, squeezing, or heavy chest pain; pain radiating to the left arm, neck, jaw, back, or stomach; chest discomfort paired with cold sweat, dizziness, or shortness of breath. "
            "• Respiratory: Severe shortness of breath, gasping for air, inability to speak in full sentences, cyanosis (blue lips or nail beds), acute choking. "
            "• Stroke (FAST Criteria): Facial drooping on one side, Arm weakness or numbness on one side, Slurred speech or inability to talk, Time to call emergency services immediately. "
            "• Neurological: Sudden loss of consciousness, fainting without prompt recovery, active seizures, acute confusion or delirium. "
            "• Severe Bleeding & Trauma: Vomiting blood, coughing up blood, uncontrolled bleeding, severe head injury. "
            "ACTION PROTOCOL: In India, dial 112 (National Emergency Helpline) or call local ambulance services immediately. In the US, dial 911. Do not drive yourself to the hospital; await paramedic transport."
        ),
    },

    # ── 6. Gujarati Healthcare Knowledge Base (ગુજરાતી આરોગ્ય સંદર્ભ) ───────────────
    {
        "id": "kb_guj_diabetes",
        "topic": "ડાયાબિટીસ (મધુપ્રમેહ) ના લક્ષણો અને જીવનશૈલી વ્યવસ્થાપન",
        "category": "disease",
        "language": "gu",
        "content": (
            "ડાયાબિટીસ (મધુપ્રમેહ) વિગતવાર માર્ગદર્શન: "
            "ડાયાબિટીસ એ એક ક્રોનિક સ્થિતિ છે જેમાં શરીરમાં ઇન્સ્યુલિનનો પૂરતો ઉપયોગ ન થવાથી અથવા ઉત્પન્ન ન થવાથી રક્તમાં ગ્લુકોઝ (સુગર) નું પ્રમાણ વધી જાય છે. "
            "મુખ્ય લક્ષણો: ૧. વારંવાર પેશાબ થવો (ખાસ કરીને રાત્રે). ૨. અસામાન્ય તરસ લાગવી અને મોં સૂકાવું. ૩. ભૂખ લાગવા છતાં વજનમાં અચાનક ઘટાડો થવો. ૪. સતત થાક અને નબળાઈ લાગવી. ૫. આંખોમાં ઝાંખપ આવવી. ૬. વાગેલા ઘા કે ઈજા ધીમે ધીમે રૂઝાવવી. "
            "જીવનશૈલી અને આહાર નિયમો: મીઠાઈ, ખાંડ અને રિફાઈન્ડ મેંદો સદંતર બંધ કરવા અથવા અત્યંત મર્યાદિત કરવા. આહારમાં લીલા શાકભાજી, કઠોળ, ઓટ્સ અને ફાઈબર યુક્ત ખોરાક વધારવો. રોજેરોજ ઓછામાં ઓછી ૩૦ મિનિટ ઝડપી ચાલવું કે કસરત કરવી. "
            "મહત્વની ચેતવણી: આ માહિતી માત્ર શૈક્ષણિક હેતુ માટે છે. બ્લડ સુગર નિયંત્રણ માટે હંમેશા ડૉક્ટરની સલાહ મુજબ દવાઓ અને ટેસ્ટ કરાવો."
        ),
    },
    {
        "id": "kb_guj_hypertension",
        "topic": "હાઈ બ્લડ પ્રેશર (ઉચ્ચ રક્તચાપ) ના કારણો અને બચાવ",
        "category": "disease",
        "language": "gu",
        "content": (
            "હાઈ બ્લડ પ્રેશર (હાયપરટેન્શન / ઉચ્ચ રક્તચાપ) ની માહિતી: "
            "જ્યારે ધમનીઓમાં લોહીનું દબાણ ૧૩૦/૮૦ mmHg કે તેથી વધુ રહે, ત્યારે તેને હાઈ બ્લડ પ્રેશર કહેવાય છે. સામાન્ય રીતે ഇതിના કોઈ સ્પષ્ટ બાહ્ય લક્ષણો હોતા નથી, તેથી તેને 'સાયલન્ટ કિલર' પણ કહેવામાં આવે છે. "
            "મુખ્ય કારણો: વધારે પડતું મીઠું (નમક) ખાવું, બેઠાડુ જીવન, સ્થૂળતા (વજન વધવું), વધુ પડતો માનસિક તણાવ, ધૂમ્રપાન અને વારસાગત કારણો. "
            "નિયંત્રણના ઉપાયો: રોજના ખોરાકમાં મીઠું ઘટાડીને એક ચમચી (૫ ગ્રામ) થી ઓછું કરવું. તળેલું અને જંક ફૂડ ટાળવું. દરરોજ કસરત અને પ્રાણાયામ કરવા. બ્લડ પ્રેશર નિયમિત માપવું. "
            "દવાની સલાહ: ડૉક્ટરે સૂચવેલી બીપીની દવા નિયમિત લેવી, જાતે દવા બંધ કે ઓછી ન કરવી."
        ),
    },
    {
        "id": "kb_guj_medications",
        "topic": "દવાઓની સામાન્ય માહિતી અને સાવચેતી (પેરાસીટામોલ અને એન્ટિબાયોટિક્સ)",
        "category": "medication",
        "language": "gu",
        "content": (
            "દવાઓ અંગે સામાન્ય માહિતી અને સલામતી નિયમો: "
            "• પેરાસીટામોલ (Paracetamol): સામાન્ય તાવ અને શારીરિક દુખાવા માટે વપરાય છે. પુખ્ત વયના લોકો માટે ૨૪ કલાકમાં ૪,૦૦૦ મિલીગ્રામ (૪ ગ્રામ) થી વધુ પેરાસીટામોલ લેવી લીવર (યકૃત) માટે ખૂબ જોખમી સાબિત થઈ શકે છે. દારૂ સાથે ક્યારેય ન લેવી. "
            "• એન્ટિબાયોટિક્સ (Antibiotics): માત્ર બેક્ટેરિયાના ચેપ માટે જ કામ કરે છે. સામાન્ય શરદી, ફ્લૂ કે વાયરલ તાવમાં એન્ટિબાયોટિક્સ બિલકુલ કામ કરતી નથી. ડૉક્ટર દ્વારા લખાયેલો પૂરો કોર્સ પૂરો કરવો જરૂરી છે જેથી દવા સામે બેક્ટેરિયા પ્રતિરોધક ન બને. "
            "• અત્યંત મહત્વપૂર્ણ તબીબી નિયમ: MEDICARE એ આર્ટિફિશિયલ ઇન્ટેલિજન્સ આસિસ્ટન્ટ છે અને ક્યારેય કોઈ દવા પ્રિસ્ક્રાઇબ કરતું નથી કે દવાનો ડોઝ બદલવાની સલાહ આપતું નથી. દવા લેતા પહેલાં હંમેશા લાયસન્સ ધરાવતા ડૉક્ટર કે ફાર્માસિસ્ટની સલાહ લો."
        ),
    },
    {
        "id": "kb_guj_lifestyle",
        "topic": "સ્વસ્થ જીવનશૈલી, આહાર, ઊંઘ અને કસરત માર્ગદર્શન",
        "category": "lifestyle",
        "language": "gu",
        "content": (
            "સ્વસ્થ જીવનશૈલી માટે દૈનિક આદતો: "
            "• સંતુલિત આહાર: અડધી થાળી સલાડ અને તાજા શાકભાજી, પા ભાગમાં દાળ/કઠોળ અને પા ભાગમાં રોટલી/અનાજ રાખો. પુષ્કળ પાણી પીવો. "
            "• પાણીનું પ્રમાણ: તંદુરસ્ત વ્યક્તિએ દિવસમાં ૨ થી ૩ લીટર (૮-૧૦ ગ્લાસ) સ્વચ્છ પાણી પીવું જોઈએ. "
            "• ઊંઘ અને આરામ: શરીર અને મગજના સ્વાસ્થ્ય માટે રાત્રે ૭ થી ૮ કલાકની શાંત ઊંઘ જરૂરી છે. સૂવાના એક કલાક પહેલાં મોબાઈલ કે ટીવીની સ્ક્રીન બંધ કરવી. "
            "• શારીરિક પ્રવૃત્તિ: અઠવાડિયામાં ઓછામાં ઓછી ૧૫૦ મિનિટ મધ્યમ ગતિની કસરત (જેમ કે ઝડપી ચાલવું, સાયકલિંગ કે યોગ) કરવાથી હૃદય અને ફેફસાં મજબૂત રહે છે. "
            "• તણાવ મુક્તિ: ઊંડા શ્વાસ લેવા, ધ્યાન (મેડિટેશન) અને પૂરતો આરામ માનસિક સ્વાસ્થ્ય સુધારે છે."
        ),
    },
    {
        "id": "kb_guj_emergency",
        "topic": "ઇમરજન્સી લક્ષણો અને તાત્કાલિક સહાય (૧૧૨ હેલ્પલાઇન)",
        "category": "emergency",
        "language": "gu",
        "content": (
            "કટોકટી અને ઇમરજન્સી ચેતવણી લક્ષણો — તાત્કાલિક પગલાં: "
            "જો તમને અથવા તમારી આસપાસ કોઈને નીચે મુજબના લક્ષણો દેખાય: "
            "૧. છાતીમાં અસહ્ય દુખાવો કે દબાણ, જે ડાબા હાથ, ગરદન કે જડબા તરફ ફેલાય. "
            "૨. શ્વાસ લેવામાં અતિશય મુશ્કેલી થવી કે દમ ઘૂંટાવવો. "
            "૩. અચાનક મોઢું વાંકું થવું, એક બાજુ હાથ-પગમાં લકવો કે નબળાઈ આવવી, બોલવામાં જીભ લથડવી. "
            "૪. અચાનક બેભાન થઈ જવું કે આંચકી આવવી. "
            "૫. ઉલટીમાં લોહી પડવું કે અતિશય રક્તસ્ત્રાવ થવો. "
            "તાત્કાલિક પગલું: સમય બગાડ્યા વગર ભારતમાં ૧૧૨ (રાષ્ટ્રીય ઇમરજન્સી નંબર) પર કૉલ કરો અથવા દર્દીને તાત્કાલિક નજીકની હોસ્પિટલના ઇમરજન્સી વિભાગમાં લઈ જાઓ. જાતે વાહન ન ચલાવો."
        ),
    },
]


def init_healthcare_knowledge_base() -> int:
    """
    Ensure the curated healthcare knowledge base is populated in ChromaDB.
    Runs once and persists. Returns total documents in collection.
    """
    try:
        client = _get_chroma_client()
        collection = client.get_or_create_collection(HEALTHCARE_KB_COLLECTION)
        existing_count = collection.count()
        if existing_count >= len(HEALTHCARE_KNOWLEDGE_DOCS):
            return existing_count

        ids = [doc["id"] for doc in HEALTHCARE_KNOWLEDGE_DOCS]
        documents = [doc["content"] for doc in HEALTHCARE_KNOWLEDGE_DOCS]
        metadatas = [
            {
                "topic": doc["topic"],
                "category": doc["category"],
                "language": doc["language"],
                "source": "medicare_clinical_knowledge_base",
            }
            for doc in HEALTHCARE_KNOWLEDGE_DOCS
        ]

        collection.upsert(ids=ids, documents=documents, metadatas=metadatas)
        return collection.count()
    except Exception as exc:
        # Non-fatal — log or silently return 0 so app continues working
        return 0


def retrieve_healthcare_knowledge(
    query: str,
    n_results: int = 4,
    user_id: int | None = None,
) -> list[dict]:
    """
    Retrieve relevant healthcare knowledge snippets using ChromaDB vector search.
    Gracefully handles errors and returns list of snippet dictionaries.
    """
    if not query or not query.strip():
        return []

    results_list: list[dict] = []
    try:
        init_healthcare_knowledge_base()
        client = _get_chroma_client()
        col = client.get_or_create_collection(HEALTHCARE_KB_COLLECTION)

        if col.count() > 0:
            query_res = col.query(query_texts=[query.strip()], n_results=min(n_results, col.count()))
            docs = query_res.get("documents", [[]])[0]
            metas = query_res.get("metadatas", [[]])[0]
            distances = query_res.get("distances", [[]])[0] if "distances" in query_res else []

            for i, doc_text in enumerate(docs):
                meta = metas[i] if i < len(metas) else {}
                dist = distances[i] if i < len(distances) else None
                results_list.append(
                    {
                        "content": doc_text,
                        "topic": meta.get("topic", "General Healthcare"),
                        "category": meta.get("category", "clinical"),
                        "language": meta.get("language", "en"),
                        "source": meta.get("source", "Knowledge Base"),
                        "distance": dist,
                    }
                )

        # Also search user-uploaded medical documents if available
        if user_id:
            try:
                user_col = client.get_or_create_collection(COLLECTION_NAME)
                if user_col.count() > 0:
                    user_res = user_col.query(
                        query_texts=[query.strip()],
                        n_results=2,
                        where={"user_id": user_id},
                    )
                    u_docs = user_res.get("documents", [[]])[0]
                    u_metas = user_res.get("metadatas", [[]])[0]
                    for j, u_text in enumerate(u_docs):
                        u_meta = u_metas[j] if j < len(u_metas) else {}
                        results_list.append(
                            {
                                "content": u_text,
                                "topic": f"Uploaded Document: {u_meta.get('source', 'PDF')}",
                                "category": "user_document",
                                "language": "en",
                                "source": f"User File ({u_meta.get('source', 'PDF')})",
                                "distance": None,
                            }
                        )
            except Exception:
                pass

        return results_list
    except Exception as exc:
        return []


def format_rag_context(retrieved_chunks: list[dict]) -> str:
    """Format retrieved knowledge chunks into structured prompt context."""
    if not retrieved_chunks:
        return "No specific reference documents found in the clinical knowledge base."

    context_lines = []
    for idx, chunk in enumerate(retrieved_chunks, 1):
        topic = chunk.get("topic", "Reference Topic")
        source = chunk.get("source", "MEDICARE Knowledge Base")
        content = chunk.get("content", "").strip()
        context_lines.append(f"[{idx}] Topic: {topic} (Source: {source})\n{content}")

    return "\n\n---\n\n".join(context_lines)
