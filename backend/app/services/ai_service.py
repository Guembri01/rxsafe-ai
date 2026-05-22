"""
AI Service for RxSafe AI — Drug-Drug Interaction Detection & Clinical Decision Support.
Works with or without OpenAI API key (falls back to realistic mock data).
"""
import os
import logging
from typing import Optional

logger = logging.getLogger(__name__)


def explain_interaction(drug_a: str, drug_b: str, mechanism_text: str, severity: str) -> str:
    """
    Generate a 150-300 word mechanism explanation for a drug-drug interaction.
    Falls back to realistic mock explanation if OpenAI key not available.
    """
    api_key = os.environ.get("OPENAI_API_KEY")

    if api_key:
        try:
            from openai import OpenAI
            client = OpenAI(api_key=api_key)
            prompt = f"""You are a clinical pharmacist expert. Explain the drug-drug interaction between {drug_a} and {drug_b}.
Severity: {severity}
Known mechanism: {mechanism_text}

Provide a clear, clinically relevant explanation in 150-300 words covering:
1. The pharmacokinetic or pharmacodynamic mechanism
2. Clinical consequences
3. Monitoring parameters
4. Management recommendations
"""
            response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": prompt}],
                max_tokens=400,
                temperature=0.3,
            )
            return response.choices[0].message.content.strip()
        except Exception as exc:  # external API failure path
            logger.warning("AI provider call failed, using deterministic fallback: %s", exc)

    # Realistic mock explanation
    severity_consequences = {
        "contraindicated": "This combination should be absolutely avoided as it poses life-threatening risks.",
        "major": "This interaction can cause severe adverse effects requiring immediate medical intervention.",
        "moderate": "This interaction may cause clinically significant effects requiring dose adjustment or monitoring.",
        "minor": "This interaction may cause mild effects that are generally manageable with routine monitoring.",
    }

    return f"""The interaction between {drug_a} and {drug_b} represents a {severity}-severity drug-drug interaction. {mechanism_text}

From a clinical pharmacology perspective, this interaction occurs through a well-characterized mechanism that affects drug disposition, receptor binding, or physiological pathways. The {severity} classification reflects the documented clinical evidence and potential for patient harm.

{severity_consequences.get(severity, "Clinical monitoring is recommended.")}

Monitoring Parameters: Clinicians should assess the patient's clinical status regularly, including vital signs, laboratory values, and symptom assessment. Therapeutic drug monitoring may be indicated for drugs with narrow therapeutic indices.

Management Recommendations: Before co-prescribing these agents, evaluate whether both drugs are clinically necessary. If the combination cannot be avoided, implement a risk mitigation strategy including dose reduction, enhanced monitoring frequency, patient education on warning signs, and documentation of the clinical rationale. Consider consultation with a clinical pharmacist for complex cases involving multiple high-risk medications.

Always individualize therapy based on the patient's complete medication list, renal function, hepatic function, and comorbidities."""


def answer_followup(drug_a: str, drug_b: str, severity: str, mechanism_text: str, question: str) -> str:
    """
    Answer a follow-up question about a specific drug-drug interaction.
    Falls back to a rule-based response if OpenAI is unavailable.
    """
    api_key = os.environ.get("OPENAI_API_KEY")

    if api_key:
        try:
            from openai import OpenAI
            client = OpenAI(api_key=api_key)
            prompt = f"""You are a clinical pharmacist expert. A clinician is asking a follow-up question about the {drug_a} + {drug_b} interaction (severity: {severity}).

Interaction mechanism: {mechanism_text}

Follow-up question: {question}

Answer concisely (2-4 sentences) with clinically actionable information. Be direct and practical."""
            response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": prompt}],
                max_tokens=250,
                temperature=0.3,
            )
            return response.choices[0].message.content.strip()
        except Exception as exc:  # external API failure path
            logger.warning("AI provider call failed, using deterministic fallback: %s", exc)

    # Rule-based fallback for common follow-up patterns
    q_lower = question.lower()

    if any(w in q_lower for w in ["dose", "dosing", "reduce", "adjust"]):
        return (
            f"For the {drug_a} + {drug_b} interaction, dose adjustment depends on the clinical indication and "
            f"severity ({severity}). Generally, consider reducing the dose of the more pharmacokinetically "
            f"affected agent by 25-50% and increasing monitoring frequency. Consult the product prescribing "
            f"information or clinical pharmacist for specific dose adjustment guidance."
        )
    elif any(w in q_lower for w in ["monitor", "lab", "test", "check"]):
        return (
            f"For the {drug_a} + {drug_b} ({severity}) interaction, monitoring should include relevant "
            f"laboratory parameters specific to each drug's toxicity profile. Baseline labs before starting "
            f"the combination, then repeat at 1 week, 1 month, and periodically thereafter. "
            f"Clinical assessment for signs of toxicity should occur at each patient contact."
        )
    elif any(w in q_lower for w in ["alternative", "instead", "replace", "switch"]):
        return (
            f"When selecting an alternative to manage the {drug_a} + {drug_b} interaction, "
            f"consider drugs from the same therapeutic class with a more favorable interaction profile. "
            f"Consult the 'Alternatives' tab for specific drug recommendations with rationale and monitoring notes. "
            f"Patient-specific factors (renal function, hepatic function, other medications) should guide selection."
        )
    elif any(w in q_lower for w in ["safe", "ok", "okay", "together", "combine"]):
        if severity in ("contraindicated",):
            return (
                f"The {drug_a} + {drug_b} combination is classified as CONTRAINDICATED and should generally "
                f"be avoided. If clinical circumstances make the combination unavoidable, it must be managed "
                f"with an override documented with clinical justification, enhanced monitoring, and specialist consultation."
            )
        else:
            return (
                f"The {drug_a} + {drug_b} combination carries a {severity}-severity interaction. "
                f"Co-administration may be possible with appropriate monitoring and dose adjustment, "
                f"but requires a documented clinical decision and regular reassessment. "
                f"The prescribing clinician should weigh the risks and benefits for this specific patient."
            )
    else:
        return (
            f"Regarding the {drug_a} + {drug_b} interaction (severity: {severity}): {mechanism_text} "
            f"For specific clinical questions, please consult the full prescribing information for both agents "
            f"or contact a clinical pharmacist for individualized patient-specific guidance."
        )


def suggest_alternatives(drug_name: str, drug_class: Optional[str] = None, patient_context: Optional[dict] = None) -> list:
    """
    Suggest safe alternative drugs for a given medication.
    Returns list of dicts with drug info.
    """
    api_key = os.environ.get("OPENAI_API_KEY")

    if api_key:
        try:
            from openai import OpenAI
            client = OpenAI(api_key=api_key)
            context_str = str(patient_context) if patient_context else "standard adult patient"
            prompt = f"""As a clinical pharmacist, suggest 3 alternative medications for {drug_name} (class: {drug_class or 'unknown'}).
Patient context: {context_str}
Return a JSON array with objects containing: drug_name, drug_class, rationale, monitoring_notes."""
            response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": prompt}],
                max_tokens=300,
                temperature=0.3,
            )
            import json
            content = response.choices[0].message.content.strip()
            return json.loads(content)
        except Exception as exc:  # external API failure path
            logger.warning("AI provider call failed, using deterministic fallback: %s", exc)

    # Mock alternatives database
    alternatives_db = {
        "warfarin": [
            {"drug_name": "Apixaban", "drug_class": "Factor Xa inhibitor", "rationale": "Lower bleeding risk, no routine INR monitoring required", "monitoring_notes": "Renal function monitoring; avoid in severe renal impairment"},
            {"drug_name": "Rivaroxaban", "drug_class": "Factor Xa inhibitor", "rationale": "Once-daily dosing, predictable pharmacokinetics", "monitoring_notes": "Monitor renal function; avoid CrCl <15 mL/min"},
            {"drug_name": "Dabigatran", "drug_class": "Direct thrombin inhibitor", "rationale": "Reversible with idarucizumab; no INR monitoring", "monitoring_notes": "Renal function critical; avoid CrCl <30 mL/min"},
        ],
        "aspirin": [
            {"drug_name": "Clopidogrel", "drug_class": "P2Y12 inhibitor", "rationale": "Alternative antiplatelet with different mechanism", "monitoring_notes": "Check CYP2C19 genotype; watch for bleeding"},
            {"drug_name": "Ticagrelor", "drug_class": "P2Y12 inhibitor", "rationale": "More potent antiplatelet, reversible binding", "monitoring_notes": "Avoid in severe hepatic impairment; watch for dyspnea"},
            {"drug_name": "Acetaminophen", "drug_class": "Analgesic/antipyretic", "rationale": "For pain/fever without antiplatelet effect needed", "monitoring_notes": "Max 4g/day; reduce dose in hepatic impairment"},
        ],
        "ibuprofen": [
            {"drug_name": "Acetaminophen", "drug_class": "Analgesic/antipyretic", "rationale": "Safer alternative without GI or renal risks", "monitoring_notes": "Max 4g/day; hepatotoxicity risk with alcohol"},
            {"drug_name": "Celecoxib", "drug_class": "COX-2 selective inhibitor", "rationale": "Reduced GI risk compared to non-selective NSAIDs", "monitoring_notes": "Cardiovascular risk; avoid in sulfonamide allergy"},
            {"drug_name": "Naproxen", "drug_class": "NSAID", "rationale": "Longer half-life allowing twice-daily dosing", "monitoring_notes": "Similar NSAID precautions; renal and GI monitoring"},
        ],
        "simvastatin": [
            {"drug_name": "Pravastatin", "drug_class": "HMG-CoA reductase inhibitor", "rationale": "Not metabolized by CYP3A4; fewer drug interactions", "monitoring_notes": "Monitor LFTs; less potent than simvastatin"},
            {"drug_name": "Rosuvastatin", "drug_class": "HMG-CoA reductase inhibitor", "rationale": "High potency, minimal CYP3A4 metabolism", "monitoring_notes": "Dose adjustment in Asian patients; renal monitoring"},
            {"drug_name": "Fluvastatin", "drug_class": "HMG-CoA reductase inhibitor", "rationale": "CYP2C9 metabolism; fewer interactions with CYP3A4 inhibitors", "monitoring_notes": "LFT monitoring; less effective for severe dyslipidemia"},
        ],
    }

    drug_lower = drug_name.lower()
    for key, alternatives in alternatives_db.items():
        if key in drug_lower or drug_lower in key:
            return alternatives

    return [
        {"drug_name": "Consult Clinical Pharmacist", "drug_class": "N/A", "rationale": f"Individualized alternative selection required for {drug_name}", "monitoring_notes": "Patient-specific assessment needed"},
        {"drug_name": "Therapeutic Review Required", "drug_class": "N/A", "rationale": "Review indication and consider non-pharmacological alternatives", "monitoring_notes": "Full medication reconciliation recommended"},
    ]


def compute_polypharmacy_risk(medications: list, patient: dict) -> dict:
    """
    Compute polypharmacy risk score for a patient.
    Returns dict with risk_band, dbi_score, ars_score, amplifiers.
    """
    api_key = os.environ.get("OPENAI_API_KEY")
    med_count = len(medications)

    if api_key and med_count > 0:
        try:
            from openai import OpenAI
            client = OpenAI(api_key=api_key)
            med_names = [m.get("drug_name", "") for m in medications]
            prompt = f"""As a clinical pharmacist, compute a polypharmacy risk assessment.
Patient: eGFR={patient.get('egfr', 'unknown')}, Child-Pugh={patient.get('child_pugh_class', 'N/A')}, Weight={patient.get('weight_kg', 'unknown')}kg
Medications ({med_count}): {', '.join(med_names)}

Provide JSON with: risk_band (low/moderate/high/critical), dbi_score (0-4), ars_score (0-10), amplifiers (list of risk factors as strings)"""
            response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": prompt}],
                max_tokens=200,
                temperature=0.2,
            )
            import json
            content = response.choices[0].message.content.strip()
            if "```" in content:
                content = content.split("```")[1].replace("json", "").strip()
            return json.loads(content)
        except Exception as exc:  # external API failure path
            logger.warning("AI provider call failed, using deterministic fallback: %s", exc)

    # Rule-based polypharmacy scoring
    amplifiers = []

    # Anticholinergic Drug Burden Index (DBI) approximation
    anticholinergic_drugs = ["diphenhydramine", "oxybutynin", "amitriptyline", "paroxetine", "chlorphenamine"]
    dbi_score = sum(0.5 for m in medications if any(d in m.get("drug_name", "").lower() for d in anticholinergic_drugs))

    # Anticholinergic Risk Scale (ARS) approximation
    ars_score = min(10.0, med_count * 0.4 + dbi_score * 0.5)

    # Risk amplifiers
    egfr = patient.get("egfr")
    if egfr and egfr < 30:
        amplifiers.append("Severe renal impairment (eGFR < 30)")
        ars_score += 2
    elif egfr and egfr < 60:
        amplifiers.append("Moderate renal impairment (eGFR 30-60)")
        ars_score += 1

    child_pugh = patient.get("child_pugh_class")
    if child_pugh == "C":
        amplifiers.append("Severe hepatic impairment (Child-Pugh C)")
        ars_score += 2
        dbi_score += 0.5
    elif child_pugh == "B":
        amplifiers.append("Moderate hepatic impairment (Child-Pugh B)")
        ars_score += 1

    if med_count >= 10:
        amplifiers.append(f"High pill burden ({med_count} medications)")
    elif med_count >= 5:
        amplifiers.append(f"Moderate polypharmacy ({med_count} medications)")

    # Determine risk band
    if med_count >= 10 or ars_score >= 8:
        risk_band = "critical"
    elif med_count >= 7 or ars_score >= 5:
        risk_band = "high"
    elif med_count >= 5 or ars_score >= 3:
        risk_band = "moderate"
    else:
        risk_band = "low"

    return {
        "risk_band": risk_band,
        "dbi_score": round(dbi_score, 2),
        "ars_score": round(min(ars_score, 10.0), 2),
        "amplifiers": amplifiers,
    }


def assess_dose_adjustment(drug_name: str, egfr: Optional[float] = None, child_pugh: Optional[str] = None) -> str:
    """
    Assess whether dose adjustment is needed based on renal/hepatic function.
    """
    api_key = os.environ.get("OPENAI_API_KEY")

    if api_key:
        try:
            from openai import OpenAI
            client = OpenAI(api_key=api_key)
            prompt = f"""As a clinical pharmacist, assess dose adjustment for {drug_name}.
eGFR: {egfr or 'unknown'} mL/min/1.73m²
Child-Pugh: {child_pugh or 'not assessed'}

Provide a concise 2-3 sentence dose adjustment recommendation."""
            response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": prompt}],
                max_tokens=150,
                temperature=0.2,
            )
            return response.choices[0].message.content.strip()
        except Exception as exc:  # external API failure path
            logger.warning("AI provider call failed, using deterministic fallback: %s", exc)

    # Mock dose adjustment guidance
    recommendations = []

    if egfr is not None:
        if egfr < 15:
            recommendations.append(f"{drug_name}: Contraindicated or use with extreme caution in end-stage renal disease (eGFR < 15 mL/min/1.73m²). Consider renal replacement therapy status.")
        elif egfr < 30:
            recommendations.append(f"{drug_name}: Significant dose reduction required in severe renal impairment (eGFR {egfr:.0f} mL/min/1.73m²). Typically 50% dose reduction; consult product labeling.")
        elif egfr < 60:
            recommendations.append(f"{drug_name}: Moderate dose reduction may be needed (eGFR {egfr:.0f} mL/min/1.73m²). Review product labeling for specific guidance.")
        else:
            recommendations.append(f"{drug_name}: No renal dose adjustment required (eGFR {egfr:.0f} mL/min/1.73m²). Normal dosing may apply.")

    if child_pugh is not None:
        if child_pugh == "C":
            recommendations.append(f"Severe hepatic impairment (Child-Pugh C): {drug_name} may be contraindicated or require significant dose reduction. Consult hepatology.")
        elif child_pugh == "B":
            recommendations.append(f"Moderate hepatic impairment (Child-Pugh B): {drug_name} may require dose reduction. Monitor closely for hepatotoxicity.")
        elif child_pugh == "A":
            recommendations.append(f"Mild hepatic impairment (Child-Pugh A): {drug_name} typically does not require dose adjustment but monitor liver function tests.")

    if not recommendations:
        return f"No specific dose adjustment information available for {drug_name} based on provided parameters. Consult product prescribing information or clinical pharmacist."

    return " ".join(recommendations)
