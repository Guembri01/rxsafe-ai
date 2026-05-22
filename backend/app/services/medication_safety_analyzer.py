"""Phase B — voice pharmacist consultation ↔ patient medication record.

Per the PDF spec for project_28 (RxSafe AI):
    "Cross-references the verbal consultation against the patient's active rx
     list + interaction database + clinical alerts. Flags missing rx mentions,
     undisclosed OTC / supplement use, allergy contradictions, and dose-change
     drift. Produces a pharmacist consultation brief."

This service:
- Reads the voice transcript
- Extracts drug mentions (matches against patient's active medications by
  loose token match) + OTC keywords (ibuprofen / acetaminophen / aspirin) +
  supplement keywords (St John's Wort / fish oil / turmeric / ginkgo)
- Detects allergy mentions ("allergic to X")
- Detects dose-change language ("increasing / decreasing / hold / stop /
  switch to X mg")
- Cross-checks: voice rx mentions vs active medications → missing rx
  (counsel didn't mention an active rx the patient is on)
- Cross-checks OTC + supplements against drug-interaction database for the
  patient's active medications → flag potential interactions
- Returns: voice_rx_mentions, missing_rx_in_voice, otc_mentions, supplement_mentions,
  potential_interactions, allergy_mentions, dose_changes, talking_points
"""
from __future__ import annotations

import os
import re
from typing import Any, Dict, List, Optional, Set


# OTC + supplement keyword maps (lowercase canonical → patterns).
_OTC_PATTERNS: Dict[str, List[str]] = {
    "ibuprofen":    [r"\bibuprofen\b", r"\badvil\b", r"\bmotrin\b"],
    "acetaminophen": [r"\bacetaminophen\b", r"\btylenol\b", r"\bparacetamol\b"],
    "aspirin":      [r"\baspirin\b", r"\basa\b"],
    "naproxen":     [r"\bnaproxen\b", r"\baleve\b"],
    "diphenhydramine": [r"\bdiphenhydramine\b", r"\bbenadryl\b"],
    "loperamide":   [r"\bloperamide\b", r"\bimodium\b"],
    "famotidine":   [r"\bfamotidine\b", r"\bpepcid\b"],
    "omeprazole_otc": [r"\bomeprazole\s+otc\b", r"\bprilosec\s+otc\b"],
}

_SUPPLEMENT_PATTERNS: Dict[str, List[str]] = {
    "st_johns_wort": [r"\bst\.?\s*john'?s\s+wort\b"],
    "fish_oil":      [r"\bfish\s+oil\b", r"\bomega[-\s]?3\b"],
    "turmeric":      [r"\bturmeric\b", r"\bcurcumin\b"],
    "ginkgo":        [r"\bginkgo\b", r"\bginkgo\s+biloba\b"],
    "ginseng":       [r"\bginseng\b"],
    "garlic":        [r"\bgarlic\s+(supplement|capsules?|tablets?)\b"],
    "vitamin_k":     [r"\bvitamin\s+k\b"],
    "coq10":         [r"\bcoq10\b", r"\bcoenzyme\s+q10\b"],
}

# OTC / supplement → patient-medication drug class that triggers a known interaction risk.
# This is a deliberately conservative map keyed off common pharmacy-school CYP / hemostasis
# interactions. The patient-active-drug match is by lowercased name substring.
_INTERACTION_RISK_MAP: Dict[str, List[Dict[str, str]]] = {
    "ibuprofen": [
        {"with": "warfarin", "risk": "increased_bleeding", "mechanism": "NSAID + anticoagulant → bleeding risk"},
        {"with": "aspirin",  "risk": "gi_bleeding", "mechanism": "Dual antiplatelet + NSAID → GI bleed"},
        {"with": "lisinopril", "risk": "renal_function", "mechanism": "NSAID blunts ACEi + risk AKI"},
    ],
    "aspirin": [
        {"with": "warfarin", "risk": "increased_bleeding", "mechanism": "Dual anticoagulant/antiplatelet"},
    ],
    "naproxen": [
        {"with": "warfarin", "risk": "increased_bleeding", "mechanism": "NSAID + anticoagulant"},
        {"with": "lisinopril", "risk": "renal_function", "mechanism": "NSAID blunts ACEi"},
    ],
    "st_johns_wort": [
        {"with": "warfarin",   "risk": "reduced_anticoagulation", "mechanism": "CYP3A4 induction → ↓ warfarin"},
        {"with": "sertraline", "risk": "serotonin_syndrome",      "mechanism": "Serotonergic + SSRI"},
        {"with": "ssri",       "risk": "serotonin_syndrome",      "mechanism": "Serotonergic + SSRI"},
    ],
    "fish_oil": [
        {"with": "warfarin", "risk": "increased_bleeding", "mechanism": "Antiplatelet effect at high doses"},
    ],
    "turmeric": [
        {"with": "warfarin", "risk": "increased_bleeding", "mechanism": "Curcumin antiplatelet"},
    ],
    "ginkgo": [
        {"with": "warfarin", "risk": "increased_bleeding", "mechanism": "Antiplatelet"},
        {"with": "aspirin",  "risk": "increased_bleeding", "mechanism": "Antiplatelet"},
    ],
    "vitamin_k": [
        {"with": "warfarin", "risk": "reduced_anticoagulation", "mechanism": "Vit K antagonist reversal"},
    ],
}

_ALLERGY_RE = re.compile(
    r"\ballergic\s+to\s+([A-Za-z][\w\-]{2,40})\b",
    re.IGNORECASE,
)

_DOSE_CHANGE_RE = re.compile(
    r"\b(increas\w+|decreas\w+|reduc\w+|titrat\w+|hold|stop|discontinu\w+|switch\w+\s+to|start)\b"
    r"[^.]{0,80}"
    r"\b([\w\-]{3,40})\b"
    r"(?:[^.]{0,40}\b(\d+(?:\.\d+)?)\s*(mg|mcg|g|ml|units?)\b)?",
    re.IGNORECASE,
)


def _find(text: str, patterns: List[str]) -> List[str]:
    if not text:
        return []
    out: list[str] = []
    for pat in patterns:
        for m in re.finditer(pat, text, flags=re.IGNORECASE):
            start = max(0, m.start() - 20)
            end = min(len(text), m.end() + 50)
            span = text[start:end].strip()
            if span and span not in out:
                out.append(span)
    return out[:3]


def detect_otc_mentions(transcript: str) -> Dict[str, List[str]]:
    return {k: ev for k, p in _OTC_PATTERNS.items() if (ev := _find(transcript, p))}


def detect_supplement_mentions(transcript: str) -> Dict[str, List[str]]:
    return {k: ev for k, p in _SUPPLEMENT_PATTERNS.items() if (ev := _find(transcript, p))}


def detect_active_rx_mentions(
    transcript: str, active_medications: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """For each active medication, did the pharmacist's voice mention it?"""
    if not transcript or not active_medications:
        return {"mentioned": [], "missing": []}
    tlow = transcript.lower()
    mentioned: list[dict] = []
    missing: list[dict] = []
    for m in active_medications:
        drug_name = (m.get("drug_name") or "").strip()
        if not drug_name:
            continue
        # Match the first salient word (≥4 chars) of the drug name in the transcript.
        word = next((w for w in re.findall(r"[a-z]{4,}", drug_name.lower())), None)
        seen = bool(word and word in tlow) or drug_name.lower() in tlow
        rec = {
            "drug_name": drug_name,
            "rxnorm_cui": m.get("rxnorm_cui"),
            "dose": m.get("dose"),
            "frequency": m.get("frequency"),
        }
        if seen:
            mentioned.append(rec)
        else:
            missing.append(rec)
    return {"mentioned": mentioned, "missing": missing}


def detect_potential_interactions(
    otc: Dict[str, List[str]],
    supplements: Dict[str, List[str]],
    active_medications: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """For every OTC/supplement detected in voice, look up the static risk map
    and emit an alert if any of the patient's active drugs appears in the
    "with" target (loose substring match)."""
    out: list[dict] = []
    pool = {}
    pool.update(otc)
    pool.update(supplements)
    if not pool or not active_medications:
        return out
    actives_low = [(m.get("drug_name") or "").lower() for m in active_medications]
    for voice_drug in pool.keys():
        for entry in _INTERACTION_RISK_MAP.get(voice_drug, []):
            target = entry["with"].lower()
            for med_name in actives_low:
                if target in med_name or any(target == w for w in re.findall(r"[a-z]+", med_name)):
                    out.append({
                        "voice_drug": voice_drug,
                        "active_drug": med_name,
                        "risk": entry["risk"],
                        "mechanism": entry["mechanism"],
                        "severity": "high" if "bleed" in entry["risk"] or "syndrome" in entry["risk"] else "medium",
                        "note": (
                            f"Voice mention of {voice_drug.replace('_', ' ')} + active {med_name} → "
                            f"{entry['risk'].replace('_', ' ')} ({entry['mechanism']})."
                        ),
                    })
                    break
    return out


def detect_allergies(transcript: str) -> List[str]:
    if not transcript:
        return []
    return sorted({m.group(1).lower() for m in _ALLERGY_RE.finditer(transcript)})


def detect_allergy_contradictions(
    voice_allergies: List[str], active_medications: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Voice says allergic to X — but X (or an X-class drug) is on the active rx list."""
    out: list[dict] = []
    if not voice_allergies or not active_medications:
        return out
    for allergen in voice_allergies:
        for med in active_medications:
            mname = (med.get("drug_name") or "").lower()
            # Cross-reactivity heuristic: penicillin → amoxicillin/ampicillin
            cross = False
            if allergen == "penicillin" and any(
                token in mname for token in ("amoxicillin", "ampicillin", "penicillin", "augmentin")
            ):
                cross = True
            elif allergen in mname:
                cross = True
            if cross:
                out.append({
                    "type": "allergy_contradiction",
                    "allergen": allergen,
                    "active_drug": med.get("drug_name"),
                    "severity": "critical",
                    "note": (
                        f"Patient reports allergy to {allergen!r} but active medication "
                        f"{med.get('drug_name')!r} is in the same class — STOP the rx and "
                        "page the prescriber before dispensing."
                    ),
                })
    return out


def detect_dose_changes(transcript: str) -> List[Dict[str, Any]]:
    if not transcript:
        return []
    out: list[dict] = []
    for m in _DOSE_CHANGE_RE.finditer(transcript):
        verb = m.group(1).lower()
        drug = m.group(2).lower()
        qty = m.group(3)
        unit = m.group(4)
        # Skip very-common words that match the wide regex
        if drug in {"the", "your", "with", "from", "this", "that", "her", "his", "their"}:
            continue
        out.append({
            "action": verb,
            "drug": drug,
            "quantity": qty,
            "unit": unit,
        })
    # Dedupe
    seen = set()
    dedup: list[dict] = []
    for r in out:
        k = (r["action"], r["drug"], r["quantity"], r["unit"])
        if k in seen:
            continue
        seen.add(k)
        dedup.append(r)
    return dedup[:8]


class MedicationSafetyAnalyzer:
    """Cross-validate a pharmacist voice consultation against patient rx + interactions."""

    def __init__(self) -> None:
        self.mock_mode = (
            os.environ.get("MOCK_FRAUD_GPT", "").lower() in {"1", "true", "yes"}
            or not os.environ.get("OPENAI_API_KEY")
        )

    async def analyze(
        self,
        transcript: str,
        patient: Dict[str, Any],
        active_medications: List[Dict[str, Any]],
        recorded_interactions: List[Dict[str, Any]] | None = None,
    ) -> Dict[str, Any]:
        if not (transcript or "").strip():
            return {
                "mode": "no_transcript",
                "rx_mentions": {"mentioned": [], "missing": []},
                "otc_mentions": {},
                "supplement_mentions": {},
                "allergy_mentions": [],
                "allergy_contradictions": [],
                "potential_interactions": [],
                "dose_changes": [],
                "talking_points": [],
            }

        otc = detect_otc_mentions(transcript)
        supps = detect_supplement_mentions(transcript)
        rx = detect_active_rx_mentions(transcript, active_medications or [])
        allergies = detect_allergies(transcript)
        contra = detect_allergy_contradictions(allergies, active_medications or [])
        interactions = detect_potential_interactions(otc, supps, active_medications or [])
        dose = detect_dose_changes(transcript)

        talking_points: list[dict] = []
        for c in contra:
            talking_points.append({
                "topic": "allergy_contradiction", "severity": "critical", "point": c["note"],
            })
        for i in interactions:
            talking_points.append({
                "topic": "potential_interaction", "severity": i.get("severity", "medium"), "point": i["note"],
            })
        if rx["missing"]:
            talking_points.append({
                "topic": "missing_rx_mention",
                "severity": "medium",
                "point": (
                    f"{len(rx['missing'])} active rx not referenced during the consultation: "
                    + ", ".join(m["drug_name"] for m in rx["missing"][:5])
                    + ". Confirm patient is still taking each before finalising the counsel."
                ),
            })
        if otc or supps:
            talking_points.append({
                "topic": "patient_self_reported",
                "severity": "info",
                "point": (
                    "Patient disclosed OTC/supplements: "
                    + ", ".join(list(otc.keys()) + list(supps.keys()))
                    + ". Update the patient profile before discharge."
                ),
            })
        if not contra and not interactions and not rx["missing"] and not (otc or supps):
            talking_points.append({
                "topic": "summary",
                "severity": "info",
                "point": "Consultation transcript is consistent with the patient's rx record.",
            })

        return {
            "mode": "deterministic",
            "rx_mentions": rx,
            "otc_mentions": otc,
            "supplement_mentions": supps,
            "allergy_mentions": allergies,
            "allergy_contradictions": contra,
            "potential_interactions": interactions,
            "dose_changes": dose,
            "talking_points": talking_points,
        }
