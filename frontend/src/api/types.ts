export interface User {
  id: string
  email: string
  full_name: string
  npi: string | null
  role: string
  institution: string | null
  account_status: string
  created_at: string
}

export interface Patient {
  id: string
  mrn: string
  full_name: string
  dob: string | null
  weight_kg: number | null
  egfr: number | null
  child_pugh_class: string | null
  created_by: string
  created_at: string
  risk_band: string | null
}

export interface Medication {
  id: string
  patient_id: string
  rxnorm_cui: string
  drug_name: string
  dose: string | null
  route: string | null
  frequency: string | null
  source: string
  is_active: string
  start_date: string | null
  end_date: string | null
  added_by: string
  created_at: string
  ocr_confidence?: number | null
  confidence_score?: number | null
}

export interface DrugInteraction {
  id: string
  drug_a_cui: string
  drug_b_cui: string
  drug_a_name: string
  drug_b_name: string
  severity: 'contraindicated' | 'major' | 'moderate' | 'minor'
  mechanism_text: string
  cyp450_pathway: string | null
  evidence_level: string | null
  source: string
  created_at: string
}

export interface Alert {
  id: string
  patient_id: string
  patient_name: string | null
  interaction_id: string
  drug_a_name: string
  drug_b_name: string
  severity: 'contraindicated' | 'major' | 'moderate' | 'minor'
  status: 'new' | 'acknowledged' | 'reviewed' | 'overridden' | 'resolved'
  assigned_to: string | null
  created_at: string
  updated_at: string
}

export interface PolypharmacyScore {
  id: string
  patient_id: string
  medication_count: number
  risk_band: 'low' | 'moderate' | 'high' | 'critical'
  dbi_score: number | null
  ars_score: number | null
  amplifiers_json: string
  computed_at: string
}

export interface AlternativeDrug {
  drug_name: string
  drug_class: string
  rationale: string
  monitoring_notes: string
}

export interface AIInsight {
  interaction_id: string
  drug_a: string
  drug_b: string
  severity: string
  tab_type?: string
  ai_explanation: string
  clinical_consequences: string[]
  monitoring_parameters: string[]
  management_recommendations: string[]
  risk_amplifiers: string[]
  alternatives_for_drug_a: AlternativeDrug[]
  alternatives_for_drug_b: AlternativeDrug[]
  confidence_score?: number
  confidence_label?: string
  patient_context?: Record<string, unknown> | null
  patient_note?: string
  dose_adjustment_guidance?: string
}

export interface AnalyticsOverview {
  total_patients: number
  total_alerts: number
  new_alerts: number
  overrides_today: number
  high_risk_patients: number
  alerts_by_severity: Record<string, number>
  alerts_by_status: Record<string, number>
  override_rate: number
}
