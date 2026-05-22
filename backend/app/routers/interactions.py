import uuid
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, or_
from typing import Optional, List
from datetime import datetime
from app.database import get_db
from app.models import DrugInteraction, AuditLog, User
from app.schemas import InteractionCheck, InteractionOut
from app.auth import get_current_user
from app.services import ai_service

router = APIRouter(prefix="/api/v1/interactions", tags=["interactions"])

SAMPLE_INTERACTIONS = [
    # ── CONTRAINDICATED ──────────────────────────────────────────────────────
    {
        "drug_a_cui": "6809", "drug_b_cui": "89925",
        "drug_a_name": "Metformin", "drug_b_name": "Iodinated Contrast Media",
        "severity": "contraindicated",
        "mechanism_text": "Iodinated contrast media can cause acute kidney injury, reducing renal clearance of metformin. Accumulation of metformin may lead to life-threatening lactic acidosis, particularly in patients with pre-existing renal impairment.",
        "cyp450_pathway": None, "evidence_level": "High (Level 1)", "source": "FDA",
    },
    {
        "drug_a_cui": "72625", "drug_b_cui": "596",
        "drug_a_name": "MAOIs (Phenelzine)", "drug_b_name": "SSRIs (Fluoxetine)",
        "severity": "contraindicated",
        "mechanism_text": "Combined MAOI + SSRI use causes catastrophic serotonin syndrome through dual serotonergic pathway activation. MAOIs block serotonin degradation while SSRIs block reuptake, producing life-threatening hyperthermia, autonomic instability, and neuromuscular abnormalities.",
        "cyp450_pathway": None, "evidence_level": "High (Level 1)", "source": "FDA",
    },
    {
        "drug_a_cui": "5032", "drug_b_cui": "9054",
        "drug_a_name": "Sildenafil", "drug_b_name": "Nitrates (Nitroglycerin)",
        "severity": "contraindicated",
        "mechanism_text": "Both agents cause vasodilation via different mechanisms: nitrates generate nitric oxide while sildenafil inhibits PDE5. Combined use produces additive and synergistic hypotensive effects that can cause catastrophic cardiovascular collapse, particularly in patients with coronary artery disease.",
        "cyp450_pathway": "CYP3A4", "evidence_level": "High (Level 1)", "source": "FDA",
    },
    {
        "drug_a_cui": "8031", "drug_b_cui": "6756",
        "drug_a_name": "Allopurinol", "drug_b_name": "Azathioprine",
        "severity": "contraindicated",
        "mechanism_text": "Allopurinol inhibits xanthine oxidase, the enzyme responsible for metabolizing azathioprine's active metabolite 6-mercaptopurine. This causes 4-fold accumulation of cytotoxic metabolites, leading to severe, potentially fatal myelosuppression.",
        "cyp450_pathway": None, "evidence_level": "High (Level 1)", "source": "FDA",
    },
    {
        "drug_a_cui": "3498", "drug_b_cui": "7242",
        "drug_a_name": "Linezolid", "drug_b_name": "Serotonergic Agents (Tramadol)",
        "severity": "contraindicated",
        "mechanism_text": "Linezolid is a non-selective MAO inhibitor in addition to its antibiotic activity. Co-administration with serotonergic drugs causes serotonin syndrome through MAO inhibition combined with serotonin reuptake inhibition or agonism.",
        "cyp450_pathway": None, "evidence_level": "High (Level 1)", "source": "FDA",
    },
    {
        "drug_a_cui": "5699", "drug_b_cui": "3638",
        "drug_a_name": "Levodopa", "drug_b_name": "Non-selective MAOIs",
        "severity": "contraindicated",
        "mechanism_text": "MAO inhibition allows levodopa-derived dopamine and norepinephrine to accumulate, causing sudden, severe hypertensive crisis. The interaction can be fatal. A 14-day washout of MAOIs is required before initiating levodopa therapy.",
        "cyp450_pathway": None, "evidence_level": "High (Level 1)", "source": "FDA",
    },

    # ── MAJOR ────────────────────────────────────────────────────────────────
    {
        "drug_a_cui": "11289", "drug_b_cui": "1191",
        "drug_a_name": "Warfarin", "drug_b_name": "Aspirin",
        "severity": "major",
        "mechanism_text": "Additive anticoagulant effect. Aspirin inhibits platelet aggregation via COX-1 inhibition and can displace warfarin from plasma proteins, increasing free warfarin concentration. Combined effect significantly increases bleeding risk.",
        "cyp450_pathway": "CYP2C9", "evidence_level": "High (Level 1)", "source": "FDA",
    },
    {
        "drug_a_cui": "7821", "drug_b_cui": "5640",
        "drug_a_name": "Methotrexate", "drug_b_name": "Ibuprofen",
        "severity": "major",
        "mechanism_text": "NSAIDs reduce renal prostaglandin synthesis, decreasing renal blood flow and GFR. This impairs methotrexate renal elimination, increasing plasma concentrations to toxic levels causing bone marrow suppression, mucositis, and nephrotoxicity.",
        "cyp450_pathway": None, "evidence_level": "High (Level 1)", "source": "FDA",
    },
    {
        "drug_a_cui": "36567", "drug_b_cui": "703",
        "drug_a_name": "Simvastatin", "drug_b_name": "Amiodarone",
        "severity": "major",
        "mechanism_text": "Amiodarone inhibits CYP3A4 and CYP2C9 enzymes, significantly reducing simvastatin metabolism. Elevated simvastatin plasma levels increase the risk of myopathy and rhabdomyolysis. FDA limits simvastatin to 20mg/day when used with amiodarone.",
        "cyp450_pathway": "CYP3A4", "evidence_level": "High (Level 1)", "source": "FDA",
    },
    {
        "drug_a_cui": "4450", "drug_b_cui": "11289",
        "drug_a_name": "Fluconazole", "drug_b_name": "Warfarin",
        "severity": "major",
        "mechanism_text": "Fluconazole is a potent CYP2C9 inhibitor. As warfarin (particularly S-warfarin) is primarily metabolized by CYP2C9, fluconazole significantly impairs warfarin clearance. INR can increase 2-3 fold, dramatically increasing bleeding risk.",
        "cyp450_pathway": "CYP2C9", "evidence_level": "High (Level 1)", "source": "FDA",
    },
    {
        "drug_a_cui": "6142", "drug_b_cui": "5640",
        "drug_a_name": "Lithium", "drug_b_name": "Ibuprofen",
        "severity": "major",
        "mechanism_text": "NSAIDs inhibit prostaglandin-mediated renal blood flow regulation, reducing lithium renal clearance by 15-30%. This leads to elevated serum lithium concentrations, potentially causing lithium toxicity manifesting as tremor, ataxia, confusion, and cardiac arrhythmias.",
        "cyp450_pathway": None, "evidence_level": "High (Level 1)", "source": "FDA",
    },
    {
        "drug_a_cui": "72625", "drug_b_cui": "41493",
        "drug_a_name": "Sertraline", "drug_b_name": "Tramadol",
        "severity": "major",
        "mechanism_text": "Combined serotonin syndrome risk. Sertraline inhibits serotonin reuptake while tramadol also inhibits serotonin reuptake and is a weak 5-HT agonist. Concurrent use can precipitate serotonin syndrome: hyperthermia, agitation, muscle rigidity, tachycardia, and potentially fatal autonomic instability.",
        "cyp450_pathway": "CYP3A4", "evidence_level": "High (Level 1)", "source": "FDA",
    },
    {
        "drug_a_cui": "3488", "drug_b_cui": "703",
        "drug_a_name": "Digoxin", "drug_b_name": "Amiodarone",
        "severity": "major",
        "mechanism_text": "Amiodarone inhibits P-glycoprotein (P-gp) and reduces renal and non-renal elimination of digoxin by 50-70%. Digoxin levels double or triple within days of starting amiodarone, leading to digoxin toxicity: bradycardia, AV block, nausea, and potentially fatal arrhythmias. Digoxin dose should typically be halved.",
        "cyp450_pathway": None, "evidence_level": "High (Level 1)", "source": "FDA",
    },
    {
        "drug_a_cui": "2551", "drug_b_cui": "36567",
        "drug_a_name": "Clarithromycin", "drug_b_name": "Simvastatin",
        "severity": "major",
        "mechanism_text": "Clarithromycin is a potent CYP3A4 inhibitor. Simvastatin is a CYP3A4 substrate with high first-pass metabolism. Inhibition of CYP3A4 dramatically increases simvastatin bioavailability (up to 10-fold), raising risk of myopathy and potentially fatal rhabdomyolysis.",
        "cyp450_pathway": "CYP3A4", "evidence_level": "High (Level 1)", "source": "FDA",
    },
    {
        "drug_a_cui": "9384", "drug_b_cui": "11289",
        "drug_a_name": "Rifampin", "drug_b_name": "Warfarin",
        "severity": "major",
        "mechanism_text": "Rifampin is a potent inducer of CYP2C9, CYP3A4, and P-glycoprotein. It dramatically increases warfarin clearance, reducing anticoagulant effect by 60-80%. INR may drop to subtherapeutic levels within days, risking thromboembolic events. Warfarin dose may need to double or triple.",
        "cyp450_pathway": "CYP2C9", "evidence_level": "High (Level 1)", "source": "FDA",
    },
    {
        "drug_a_cui": "2551", "drug_b_cui": "4176",
        "drug_a_name": "Ciprofloxacin", "drug_b_name": "Theophylline",
        "severity": "major",
        "mechanism_text": "Ciprofloxacin is a potent CYP1A2 inhibitor. Theophylline is primarily metabolized by CYP1A2 with a narrow therapeutic index. Inhibition of CYP1A2 can increase theophylline plasma levels by 20-90%, causing toxicity: nausea, seizures, and potentially fatal cardiac arrhythmias.",
        "cyp450_pathway": "CYP1A2", "evidence_level": "High (Level 1)", "source": "FDA",
    },
    {
        "drug_a_cui": "7821", "drug_b_cui": "9291",
        "drug_a_name": "Methotrexate", "drug_b_name": "Trimethoprim",
        "severity": "major",
        "mechanism_text": "Trimethoprim inhibits dihydrofolate reductase (DHFR), the same enzyme that methotrexate targets. Combined use causes severe folate antagonism, dramatically increasing myelosuppressive and hepatotoxic effects. Risk of pancytopenia and severe bone marrow suppression.",
        "cyp450_pathway": None, "evidence_level": "High (Level 1)", "source": "FDA",
    },
    {
        "drug_a_cui": "3488", "drug_b_cui": "8536",
        "drug_a_name": "Digoxin", "drug_b_name": "Quinidine",
        "severity": "major",
        "mechanism_text": "Quinidine inhibits P-glycoprotein-mediated renal and intestinal secretion of digoxin, increasing digoxin levels by 50-100%. Additionally, quinidine reduces volume of distribution of digoxin. Risk of digoxin toxicity: AV block, ventricular arrhythmias, and GI effects.",
        "cyp450_pathway": "CYP3A4", "evidence_level": "High (Level 1)", "source": "FDA",
    },
    {
        "drug_a_cui": "1343", "drug_b_cui": "2400",
        "drug_a_name": "Beta-blockers (Metoprolol)", "drug_b_name": "Verapamil",
        "severity": "major",
        "mechanism_text": "Both agents depress AV node conduction and myocardial contractility via different mechanisms (beta-blockade vs. L-type calcium channel blockade). Combination produces additive negative chronotropic and dromotropic effects, leading to severe bradycardia, AV block, and cardiogenic shock.",
        "cyp450_pathway": "CYP2D6", "evidence_level": "High (Level 1)", "source": "FDA",
    },
    {
        "drug_a_cui": "596", "drug_b_cui": "2284",
        "drug_a_name": "Amoxicillin", "drug_b_name": "Methotrexate",
        "severity": "moderate",
        "mechanism_text": "Amoxicillin and other penicillins may reduce renal tubular secretion of methotrexate, increasing methotrexate exposure. This interaction can enhance methotrexate toxicity including myelosuppression and mucositis, particularly at higher methotrexate doses.",
        "cyp450_pathway": None, "evidence_level": "Moderate (Level 2)", "source": "FDA",
    },
    {
        "drug_a_cui": "4501", "drug_b_cui": "7389",
        "drug_a_name": "Furosemide", "drug_b_name": "Gentamicin",
        "severity": "major",
        "mechanism_text": "Both furosemide and aminoglycoside antibiotics are independently ototoxic. Co-administration produces synergistic cochlear and vestibular damage. Furosemide also reduces renal gentamicin clearance, elevating aminoglycoside plasma levels and further compounding nephrotoxicity and ototoxicity risk.",
        "cyp450_pathway": None, "evidence_level": "High (Level 1)", "source": "FDA",
    },
    {
        "drug_a_cui": "9532", "drug_b_cui": "7523",
        "drug_a_name": "Carbamazepine", "drug_b_name": "Oral Contraceptives",
        "severity": "major",
        "mechanism_text": "Carbamazepine is a potent inducer of CYP3A4 and CYP2C9, as well as UGT enzymes and P-gp. It significantly increases hepatic metabolism of ethinyl estradiol and progestins, reducing contraceptive plasma levels by up to 50%. This can lead to contraceptive failure and unintended pregnancy.",
        "cyp450_pathway": "CYP3A4", "evidence_level": "High (Level 1)", "source": "FDA",
    },
    {
        "drug_a_cui": "8021", "drug_b_cui": "4450",
        "drug_a_name": "Ketoconazole", "drug_b_name": "Midazolam",
        "severity": "major",
        "mechanism_text": "Ketoconazole is one of the most potent CYP3A4 inhibitors available. Midazolam is almost entirely eliminated via CYP3A4. Co-administration increases midazolam AUC by 15-fold, dramatically prolonging sedation and increasing risk of respiratory depression and fatal apnea.",
        "cyp450_pathway": "CYP3A4", "evidence_level": "High (Level 1)", "source": "FDA",
    },
    {
        "drug_a_cui": "6912", "drug_b_cui": "7356",
        "drug_a_name": "Cyclosporine", "drug_b_name": "Diltiazem",
        "severity": "major",
        "mechanism_text": "Diltiazem inhibits CYP3A4 and P-glycoprotein, both of which are major determinants of cyclosporine disposition. Plasma cyclosporine concentrations increase by 40-70%, raising risk of cyclosporine nephrotoxicity, hypertension, and neurotoxicity. Careful dose adjustment and TDM are essential.",
        "cyp450_pathway": "CYP3A4", "evidence_level": "High (Level 1)", "source": "FDA",
    },
    {
        "drug_a_cui": "2400", "drug_b_cui": "8163",
        "drug_a_name": "Phenytoin", "drug_b_name": "Valproate",
        "severity": "moderate",
        "mechanism_text": "Bidirectional interaction: Valproate displaces phenytoin from protein binding sites (increasing free phenytoin) while also inhibiting its metabolism, initially raising phenytoin levels. Phenytoin induces valproate metabolism (CYP2C9/CYP2C19), reducing valproate efficacy. Complex interaction requiring frequent monitoring.",
        "cyp450_pathway": "CYP2C9", "evidence_level": "High (Level 1)", "source": "FDA",
    },
    {
        "drug_a_cui": "1122", "drug_b_cui": "5640",
        "drug_a_name": "ACE Inhibitors (Enalapril)", "drug_b_name": "NSAIDs (Naproxen)",
        "severity": "moderate",
        "mechanism_text": "NSAIDs inhibit renal prostaglandin synthesis, counteracting ACE inhibitor-mediated vasodilation of the efferent arteriole. This reduces the antihypertensive efficacy of ACE inhibitors by 15-30% and can precipitate acute kidney injury, especially in patients with heart failure or dehydration.",
        "cyp450_pathway": None, "evidence_level": "Moderate (Level 2)", "source": "FDA",
    },
    {
        "drug_a_cui": "4501", "drug_b_cui": "8832",
        "drug_a_name": "ACE Inhibitors (Lisinopril)", "drug_b_name": "Potassium-Sparing Diuretics",
        "severity": "moderate",
        "mechanism_text": "ACE inhibitors reduce aldosterone production, decreasing renal potassium excretion. Potassium-sparing diuretics (spironolactone, amiloride) additionally block sodium-potassium exchange in the collecting duct. Combined use can cause clinically significant hyperkalemia, particularly in patients with diabetes or CKD.",
        "cyp450_pathway": None, "evidence_level": "Moderate (Level 2)", "source": "FDA",
    },
    {
        "drug_a_cui": "5503", "drug_b_cui": "7654",
        "drug_a_name": "Tacrolimus", "drug_b_name": "Azithromycin",
        "severity": "moderate",
        "mechanism_text": "Azithromycin inhibits intestinal CYP3A4 and P-glycoprotein, increasing tacrolimus bioavailability. Additionally, both agents independently prolong the QT interval. Combined use raises risk of tacrolimus nephrotoxicity and potentially life-threatening torsades de pointes arrhythmia.",
        "cyp450_pathway": "CYP3A4", "evidence_level": "Moderate (Level 2)", "source": "FDA",
    },
    {
        "drug_a_cui": "3210", "drug_b_cui": "5640",
        "drug_a_name": "Benzodiazepines (Diazepam)", "drug_b_name": "Alcohol (Ethanol)",
        "severity": "major",
        "mechanism_text": "Both agents potentiate GABA-A receptor activity via allosteric mechanisms and additively suppress CNS function. Combined use produces profound respiratory depression, loss of protective airway reflexes, and potentially fatal apnea. Risk is exponentially higher at elevated doses of either agent.",
        "cyp450_pathway": "CYP3A4", "evidence_level": "High (Level 1)", "source": "FDA",
    },
    {
        "drug_a_cui": "6985", "drug_b_cui": "3472",
        "drug_a_name": "Metronidazole", "drug_b_name": "Alcohol (Ethanol)",
        "severity": "major",
        "mechanism_text": "Metronidazole inhibits acetaldehyde dehydrogenase, the enzyme responsible for metabolizing acetaldehyde (the first metabolite of alcohol). Alcohol consumption during metronidazole therapy causes rapid acetaldehyde accumulation, producing a severe disulfiram-like reaction: flushing, tachycardia, severe nausea, vomiting, and hypotension.",
        "cyp450_pathway": None, "evidence_level": "High (Level 1)", "source": "FDA",
    },

    # ── MODERATE ─────────────────────────────────────────────────────────────
    {
        "drug_a_cui": "41493", "drug_b_cui": "7646",
        "drug_a_name": "Clopidogrel", "drug_b_name": "Omeprazole",
        "severity": "moderate",
        "mechanism_text": "Omeprazole inhibits CYP2C19, the primary enzyme responsible for converting clopidogrel from prodrug to its active thiol metabolite. This reduces clopidogrel's antiplatelet efficacy by up to 47%, potentially increasing cardiovascular event risk in high-risk patients.",
        "cyp450_pathway": "CYP2C19", "evidence_level": "Moderate (Level 2)", "source": "FDA",
    },
    {
        "drug_a_cui": "8021", "drug_b_cui": "5890",
        "drug_a_name": "Levothyroxine", "drug_b_name": "Calcium Carbonate",
        "severity": "moderate",
        "mechanism_text": "Calcium carbonate forms insoluble complexes with levothyroxine in the GI tract, reducing absorption by up to 40%. Hypothyroid patients may experience inadequate thyroid hormone replacement, worsening symptoms. Levothyroxine should be taken at least 4 hours apart from calcium supplements.",
        "cyp450_pathway": None, "evidence_level": "Moderate (Level 2)", "source": "FDA",
    },
    {
        "drug_a_cui": "9082", "drug_b_cui": "7234",
        "drug_a_name": "Fluoxetine", "drug_b_name": "Tamoxifen",
        "severity": "moderate",
        "mechanism_text": "Fluoxetine and paroxetine are potent CYP2D6 inhibitors. CYP2D6 converts tamoxifen to endoxifen, its most active metabolite. Inhibition of CYP2D6 reduces endoxifen plasma levels by up to 64%, significantly reducing tamoxifen's antiestrogenic efficacy in hormone receptor-positive breast cancer.",
        "cyp450_pathway": "CYP2D6", "evidence_level": "Moderate (Level 2)", "source": "FDA",
    },
    {
        "drug_a_cui": "5670", "drug_b_cui": "8912",
        "drug_a_name": "Statins (Atorvastatin)", "drug_b_name": "Gemfibrozil",
        "severity": "moderate",
        "mechanism_text": "Gemfibrozil inhibits OATP1B1 transporter and glucuronidation pathways that eliminate statins. This pharmacokinetic interaction raises statin plasma levels 2-7 fold depending on the statin, significantly increasing the risk of myopathy and potentially fatal rhabdomyolysis.",
        "cyp450_pathway": "CYP2C8", "evidence_level": "Moderate (Level 2)", "source": "FDA",
    },
    {
        "drug_a_cui": "8934", "drug_b_cui": "3210",
        "drug_a_name": "Opioids (Oxycodone)", "drug_b_name": "Gabapentin",
        "severity": "moderate",
        "mechanism_text": "Gabapentin and opioids act synergistically to suppress respiratory drive via different mechanisms: opioids activate mu-receptors in the brainstem while gabapentin modulates alpha-2-delta calcium channels. Co-prescription significantly increases risk of fatal respiratory depression, particularly in opioid-naive patients.",
        "cyp450_pathway": None, "evidence_level": "Moderate (Level 2)", "source": "FDA",
    },
]


# Per-interaction clinical data enriching the expanded panel (static knowledge base)
CLINICAL_DATA: dict[str, dict] = {
    "Warfarin": {
        "clinical_consequences": ["Major hemorrhage (GI, intracranial)", "Elevated INR", "Bruising and petechiae"],
        "monitoring": ["INR within 3-5 days of combination", "CBC weekly x4 weeks", "Signs of bleeding"],
        "management": ["Avoid combination if possible", "If unavoidable, reduce warfarin dose 25-50%", "Increase INR monitoring frequency", "Educate patient on bleeding signs"],
        "risk_factors": ["Advanced age", "Renal impairment", "Prior bleeding history", "Concurrent anticoagulants"],
    },
    "Metformin": {
        "clinical_consequences": ["Lactic acidosis (potentially fatal)", "Acute kidney injury", "Elevated plasma lactate"],
        "monitoring": ["Serum creatinine before contrast", "eGFR assessment", "Lactate levels if symptomatic"],
        "management": ["Hold metformin 48h before and after contrast", "Re-start only after eGFR confirms stable renal function", "Hydrate adequately peri-procedure"],
        "risk_factors": ["Pre-existing renal impairment", "Dehydration", "Large contrast volume", "Repeated contrast exposure"],
    },
    "Simvastatin": {
        "clinical_consequences": ["Myopathy (muscle pain, weakness)", "Rhabdomyolysis", "Acute kidney injury from myoglobinuria"],
        "monitoring": ["CK levels at baseline and after 4 weeks", "Renal function", "Symptom assessment (muscle pain)"],
        "management": ["Limit simvastatin to 20mg/day with amiodarone (FDA limit)", "Consider switching to pravastatin or rosuvastatin (less CYP3A4 dependent)"],
        "risk_factors": ["Age >65", "Female sex", "Renal impairment", "Hypothyroidism", "High-dose statin"],
    },
    "Digoxin": {
        "clinical_consequences": ["Bradycardia", "AV block", "Ventricular arrhythmias", "GI toxicity (nausea, vomiting)"],
        "monitoring": ["Serum digoxin level 5-7 days after starting amiodarone", "12-lead ECG", "Electrolytes (K+, Mg2+)"],
        "management": ["Reduce digoxin dose by 50% when starting amiodarone", "Monitor levels weekly for 4 weeks", "Hold if HR <60 bpm or signs of toxicity"],
        "risk_factors": ["Hypokalemia", "Hypomagnesemia", "Renal impairment", "Advanced age"],
    },
    "Clopidogrel": {
        "clinical_consequences": ["Reduced antiplatelet efficacy", "Cardiovascular events (MI, stent thrombosis)", "Stroke in high-risk patients"],
        "monitoring": ["Platelet function testing (optional)", "Clinical cardiovascular endpoints"],
        "management": ["Switch omeprazole to pantoprazole (weak CYP2C19 inhibitor)", "Consider rabeprazole as safest PPI option", "Document clinical rationale"],
        "risk_factors": ["CYP2C19 poor metabolizer genotype", "Recent ACS/PCI", "Drug-eluting stent"],
    },
    "Methotrexate": {
        "clinical_consequences": ["Myelosuppression (pancytopenia)", "Mucositis", "Hepatotoxicity", "Nephrotoxicity"],
        "monitoring": ["CBC with differential weekly", "LFTs monthly", "Serum creatinine", "Methotrexate plasma levels"],
        "management": ["Avoid NSAIDs in MTX patients", "Hold NSAIDs 24h before and 24h after MTX dose", "Consider acetaminophen as safer analgesic alternative"],
        "risk_factors": ["Renal impairment", "Dehydration", "High-dose MTX", "Concurrent nephrotoxins"],
    },
    "Lithium": {
        "clinical_consequences": ["Lithium toxicity (tremor, ataxia, confusion)", "Cardiac arrhythmias", "Nephrogenic diabetes insipidus"],
        "monitoring": ["Serum lithium level within 5 days of adding NSAID", "Renal function", "Neurological status"],
        "management": ["Avoid NSAIDs in lithium patients", "Use acetaminophen for analgesia", "If NSAID essential, reduce lithium dose 25% and monitor levels"],
        "risk_factors": ["Dehydration", "Low-sodium diet", "Renal impairment", "Advanced age"],
    },
    "Sertraline": {
        "clinical_consequences": ["Serotonin syndrome (hyperthermia, agitation, clonus)", "Autonomic instability", "Potentially fatal"],
        "monitoring": ["Temperature", "Heart rate and blood pressure", "Neuromuscular signs (clonus, hyperreflexia)"],
        "management": ["Avoid combination", "If tramadol required for pain, consider non-serotonergic opioid (morphine, hydromorphone)", "Discontinue and treat serotonin syndrome with cyproheptadine if occurs"],
        "risk_factors": ["High doses of either drug", "Multiple serotonergic agents", "CYP2D6 poor metabolizer status"],
    },
}


def get_clinical_data(drug_a: str, drug_b: str) -> dict:
    """Return enriched clinical data for a drug pair, matched by drug name."""
    for drug_name, data in CLINICAL_DATA.items():
        if drug_name.lower() in drug_a.lower() or drug_name.lower() in drug_b.lower():
            return data
    # Generic fallback
    return {
        "clinical_consequences": [
            "Adverse pharmacokinetic or pharmacodynamic interaction",
            "Potential for increased toxicity or reduced efficacy",
            "Patient-specific risks depending on comorbidities",
        ],
        "monitoring": [
            "Clinical assessment within 1 week of combination",
            "Relevant laboratory parameters per drug class",
            "Patient-reported symptoms",
        ],
        "management": [
            "Evaluate whether both drugs are clinically necessary",
            "Consider dose adjustment based on interaction severity",
            "Increase monitoring frequency",
            "Document clinical rationale for combination",
        ],
        "risk_factors": [
            "Renal or hepatic impairment",
            "Advanced age (>65)",
            "Polypharmacy",
            "Narrow therapeutic index drugs",
        ],
    }


@router.post("/check", response_model=Optional[InteractionOut])
async def check_interaction(
    data: InteractionCheck,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(DrugInteraction).where(
            or_(
                (DrugInteraction.drug_a_cui == data.drug_a_cui) & (DrugInteraction.drug_b_cui == data.drug_b_cui),
                (DrugInteraction.drug_a_cui == data.drug_b_cui) & (DrugInteraction.drug_b_cui == data.drug_a_cui),
            )
        )
    )
    return result.scalar_one_or_none()


@router.get("", response_model=List[InteractionOut])
async def list_interactions(
    severity: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = select(DrugInteraction)
    if severity:
        query = query.where(DrugInteraction.severity == severity)
    if search:
        query = query.where(
            or_(
                DrugInteraction.drug_a_name.ilike(f"%{search}%"),
                DrugInteraction.drug_b_name.ilike(f"%{search}%"),
            )
        )
    query = query.offset(skip).limit(limit)
    result = await db.execute(query)
    return result.scalars().all()


@router.get("/{interaction_id}/ai-insight")
async def get_ai_insight(
    interaction_id: str,
    tab_type: Optional[str] = Query(None, description="Tab type: insight | alternatives | management"),
    patient_id: Optional[str] = Query(None, description="Optional patient ID for patient-specific context"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Return AI-generated clinical insight for a specific interaction.

    tab_type controls which content is returned:
    - 'insight' (default): mechanism of action + risk summary
    - 'alternatives': list of alternative drugs with lower interaction risk
    - 'management': monitoring protocol (lab tests, frequency, warning signs)
    """
    from app.models import Patient
    result = await db.execute(select(DrugInteraction).where(DrugInteraction.id == interaction_id))
    interaction = result.scalar_one_or_none()
    if not interaction:
        raise HTTPException(status_code=404, detail="Interaction not found")

    # Load patient context if patient_id provided
    patient_context = None
    if patient_id:
        pt_result = await db.execute(select(Patient).where(Patient.id == patient_id))
        patient = pt_result.scalar_one_or_none()
        if patient:
            from datetime import date
            age = None
            if patient.dob:
                try:
                    dob = patient.dob if isinstance(patient.dob, date) else date.fromisoformat(str(patient.dob))
                    age = (date.today() - dob).days // 365
                except Exception:
                    age = None
            patient_context = {
                "age": age,
                "weight_kg": patient.weight_kg,
                "egfr": patient.egfr,
                "child_pugh_class": patient.child_pugh_class,
                "full_name": patient.full_name,
            }

    clinical = get_clinical_data(interaction.drug_a_name, interaction.drug_b_name)

    # Compute confidence score based on evidence level
    evidence = interaction.evidence_level or ""
    if "Level 1" in evidence or "High" in evidence:
        confidence_score = 0.92
        confidence_label = "High"
    elif "Level 2" in evidence or "Moderate" in evidence:
        confidence_score = 0.75
        confidence_label = "Moderate"
    else:
        confidence_score = 0.55
        confidence_label = "Low"

    # Tab-specific content
    resolved_tab = (tab_type or "insight").lower()

    if resolved_tab == "alternatives":
        alternatives_a = ai_service.suggest_alternatives(
            interaction.drug_a_name, patient_context=patient_context
        )
        alternatives_b = ai_service.suggest_alternatives(
            interaction.drug_b_name, patient_context=patient_context
        )
        return {
            "interaction_id": interaction_id,
            "drug_a": interaction.drug_a_name,
            "drug_b": interaction.drug_b_name,
            "severity": interaction.severity,
            "tab_type": "alternatives",
            "confidence_score": confidence_score,
            "confidence_label": confidence_label,
            "patient_context": patient_context,
            "alternatives_for_drug_a": alternatives_a[:3],
            "alternatives_for_drug_b": alternatives_b[:3],
            # Empty for non-relevant fields
            "ai_explanation": "",
            "clinical_consequences": [],
            "monitoring_parameters": [],
            "management_recommendations": [],
            "risk_amplifiers": [],
        }

    if resolved_tab == "management":
        # Management tab: specific monitoring protocol
        monitoring_text = ai_service.assess_dose_adjustment(
            drug_name=f"{interaction.drug_a_name} + {interaction.drug_b_name}",
            egfr=patient_context.get("egfr") if patient_context else None,
            child_pugh=patient_context.get("child_pugh_class") if patient_context else None,
        )
        # Build patient-specific management note
        patient_note = ""
        if patient_context:
            parts = []
            if patient_context.get("egfr") is not None:
                egfr = patient_context["egfr"]
                if egfr < 30:
                    parts.append(f"SEVERE renal impairment (eGFR {egfr} mL/min) — significantly impairs drug clearance")
                elif egfr < 60:
                    parts.append(f"Moderate renal impairment (eGFR {egfr} mL/min) — monitor drug levels closely")
                else:
                    parts.append(f"Adequate renal function (eGFR {egfr} mL/min)")
            if patient_context.get("child_pugh_class"):
                cp = patient_context["child_pugh_class"]
                cp_labels = {"A": "mild", "B": "moderate", "C": "severe"}
                parts.append(f"Child-Pugh {cp} ({cp_labels.get(cp, 'unknown')} hepatic impairment)")
            if patient_context.get("age"):
                parts.append(f"Age {patient_context['age']}y")
            if patient_context.get("weight_kg"):
                parts.append(f"Weight {patient_context['weight_kg']} kg")
            if parts:
                patient_note = "Patient-specific factors: " + "; ".join(parts) + "."

        return {
            "interaction_id": interaction_id,
            "drug_a": interaction.drug_a_name,
            "drug_b": interaction.drug_b_name,
            "severity": interaction.severity,
            "tab_type": "management",
            "confidence_score": confidence_score,
            "confidence_label": confidence_label,
            "patient_context": patient_context,
            "patient_note": patient_note,
            "dose_adjustment_guidance": monitoring_text,
            "monitoring_parameters": clinical["monitoring"],
            "management_recommendations": clinical["management"],
            "risk_amplifiers": clinical["risk_factors"],
            # Empty for non-relevant fields
            "ai_explanation": "",
            "clinical_consequences": [],
            "alternatives_for_drug_a": [],
            "alternatives_for_drug_b": [],
        }

    # Default: "insight" tab — mechanism of action + risk summary
    explanation = ai_service.explain_interaction(
        drug_a=interaction.drug_a_name,
        drug_b=interaction.drug_b_name,
        mechanism_text=interaction.mechanism_text,
        severity=interaction.severity,
    )

    # Build patient-specific risk note for insight tab
    patient_note = ""
    if patient_context:
        parts = []
        if patient_context.get("egfr") is not None:
            egfr = patient_context["egfr"]
            if egfr < 30:
                parts.append(f"CRITICAL: eGFR {egfr} mL/min (severe renal impairment amplifies toxicity risk)")
            elif egfr < 60:
                parts.append(f"NOTE: eGFR {egfr} mL/min (moderate renal impairment — dose adjustment likely required)")
            else:
                parts.append(f"eGFR {egfr} mL/min (adequate renal function)")
        if patient_context.get("child_pugh_class"):
            cp = patient_context["child_pugh_class"]
            if cp == "C":
                parts.append(f"CRITICAL: Child-Pugh C (severe hepatic impairment — markedly impaired drug metabolism)")
            elif cp == "B":
                parts.append(f"NOTE: Child-Pugh B (moderate hepatic impairment — reduced hepatic clearance)")
        if patient_context.get("age") and patient_context["age"] >= 65:
            parts.append(f"Elderly patient (age {patient_context['age']}y) — higher sensitivity to drug interactions")
        if patient_context.get("weight_kg") and patient_context["weight_kg"] < 55:
            parts.append(f"Low body weight ({patient_context['weight_kg']} kg) — consider dose adjustment")
        if parts:
            patient_note = "\n\nPatient-Specific Risk Factors for this interaction:\n• " + "\n• ".join(parts)

    full_explanation = explanation + patient_note

    return {
        "interaction_id": interaction_id,
        "drug_a": interaction.drug_a_name,
        "drug_b": interaction.drug_b_name,
        "severity": interaction.severity,
        "tab_type": "insight",
        "confidence_score": confidence_score,
        "confidence_label": confidence_label,
        "patient_context": patient_context,
        "ai_explanation": full_explanation,
        "clinical_consequences": clinical["clinical_consequences"],
        "monitoring_parameters": clinical["monitoring"],
        "management_recommendations": clinical["management"],
        "risk_amplifiers": clinical["risk_factors"],
        "alternatives_for_drug_a": [],
        "alternatives_for_drug_b": [],
    }


@router.post("/{interaction_id}/ai-followup")
async def ai_followup(
    interaction_id: str,
    body: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Handle follow-up questions about a specific drug interaction."""
    result = await db.execute(select(DrugInteraction).where(DrugInteraction.id == interaction_id))
    interaction = result.scalar_one_or_none()
    if not interaction:
        raise HTTPException(status_code=404, detail="Interaction not found")

    question = body.get("question", "").strip()
    if not question:
        raise HTTPException(status_code=400, detail="question field is required")

    context = f"{interaction.drug_a_name} + {interaction.drug_b_name} ({interaction.severity}): {interaction.mechanism_text}"
    answer = ai_service.answer_followup(
        drug_a=interaction.drug_a_name,
        drug_b=interaction.drug_b_name,
        severity=interaction.severity,
        mechanism_text=interaction.mechanism_text,
        question=question,
    )
    return {
        "interaction_id": interaction_id,
        "question": question,
        "answer": answer,
        "drug_a": interaction.drug_a_name,
        "drug_b": interaction.drug_b_name,
    }


@router.post("/seed")
async def seed_interactions(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    existing_result = await db.execute(select(DrugInteraction))
    existing = existing_result.scalars().all()
    existing_pairs = {(i.drug_a_cui, i.drug_b_cui) for i in existing}

    created = 0
    for item in SAMPLE_INTERACTIONS:
        pair = (item["drug_a_cui"], item["drug_b_cui"])
        reverse = (item["drug_b_cui"], item["drug_a_cui"])
        if pair not in existing_pairs and reverse not in existing_pairs:
            interaction = DrugInteraction(id=str(uuid.uuid4()), **item)
            db.add(interaction)
            created += 1

    if created > 0:
        log = AuditLog(
            actor_id=current_user.id,
            action="seed_interactions",
            entity_type="drug_interaction",
            entity_id="bulk",
            details=f'{{"count": {created}}}',
        )
        db.add(log)
        await db.commit()

    total = len(existing) + created
    return {
        "message": f"Seeded {created} new interactions ({total} total in database)",
        "count": total,
        "added": created,
    }
