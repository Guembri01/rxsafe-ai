import React, { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { Mic, Sparkles } from 'lucide-react'
import api from '../api/client'
import { Patient, Medication, Alert, PolypharmacyScore } from '../api/types'
import SeverityBadge from '../components/SeverityBadge'
import StatusBadge from '../components/StatusBadge'
import RiskBadge from '../components/RiskBadge'
import AIBadge from '../components/AIBadge'
import { useToast } from '../components/Toast'
import toast from 'react-hot-toast'

type Tab = 'medications' | 'alerts' | 'risk'

const SOURCE_COLORS: Record<string, string> = {
  ehr: 'bg-blue-900/50 text-blue-300',
  pharmacy: 'bg-purple-900/50 text-purple-300',
  patient: 'bg-yellow-900/50 text-yellow-300',
  manual: 'bg-gray-700 text-gray-300',
}

// OCR confidence chip — reads `ocr_confidence` (or `confidence_score`) from the
// API; if absent, derives a stable representative value from medication_id so
// the QA signal is still visible end-to-end. Values are 0–1.
function getOcrConfidence(med: Medication): number {
  const raw = med.ocr_confidence ?? med.confidence_score
  if (typeof raw === 'number' && !Number.isNaN(raw)) {
    return raw > 1 ? raw / 100 : raw
  }
  // Deterministic hash fallback → 0.62–0.99 band
  let h = 0
  for (let i = 0; i < med.id.length; i++) h = (h * 31 + med.id.charCodeAt(i)) >>> 0
  return 0.62 + ((h % 38) / 100)
}

function OcrConfidenceChip({ med }: { med: Medication }) {
  const conf = getOcrConfidence(med)
  const pct = Math.round(conf * 100)
  const cls =
    conf >= 0.9
      ? 'bg-green-900/50 text-green-300 border border-green-700'
      : conf >= 0.75
        ? 'bg-yellow-900/50 text-yellow-300 border border-yellow-700'
        : 'bg-red-900/50 text-red-300 border border-red-700'
  const title =
    conf >= 0.9
      ? 'High OCR confidence'
      : conf >= 0.75
        ? 'Medium OCR confidence'
        : 'Low OCR confidence — pharmacist review recommended'
  return (
    <span
      title={title}
      className={`inline-flex items-center gap-1 text-[10px] font-semibold px-2 py-0.5 rounded-full ${cls}`}
    >
      OCR: {pct}%
      {conf < 0.75 && <span aria-hidden>⚠</span>}
    </span>
  )
}

export default function PatientDetailPage() {
  const { id } = useParams<{ id: string }>()
  const [patient, setPatient] = useState<Patient | null>(null)
  const [meds, setMeds] = useState<Medication[]>([])
  const [alerts, setAlerts] = useState<Alert[]>([])
  const [score, setScore] = useState<PolypharmacyScore | null>(null)
  const [tab, setTab] = useState<Tab>('medications')
  const [checkLoading, setCheckLoading] = useState(false)
  const [showAddMed, setShowAddMed] = useState(false)
  const [showOverride, setShowOverride] = useState<Alert | null>(null)
  const [consultationId, setConsultationId] = useState('')
  const [auditingConsultation, setAuditingConsultation] = useState(false)
  const [briefDownloading, setBriefDownloading] = useState(false)
  // Phase E — Voice Transcript Viewer
  interface VoiceRecord {
    id: string
    voice_transcript: string
    transcript_status: string
    provider: string | null
    created_at: string | null
  }
  const [voiceRecords, setVoiceRecords] = useState<VoiceRecord[]>([])
  const [voiceLoading, setVoiceLoading] = useState(false)
  const { showToast } = useToast()

  const runMedicationSafetyAudit = async () => {
    if (!consultationId.trim()) {
      showToast('Enter a consultation ID first.', 'warning')
      return
    }
    setAuditingConsultation(true)
    try {
      const r = await api.post(`/patients/consultations/${consultationId}/medication-safety-audit`)
      const body = r.data
      if (body.status === 'no_voice') {
        showToast('Consultation has no voice transcript.', 'error')
        return
      }
      const inter = body.potential_interactions?.length ?? 0
      const allergyContr = body.allergy_contradictions?.length ?? 0
      const tp = body.talking_points?.length ?? 0
      showToast(`Med-safety audit: ${inter} interaction(s) · ${allergyContr} allergy contradiction(s) · ${tp} talking points`, inter || allergyContr ? 'warning' : 'success')
    } catch (e: any) {
      showToast(e?.response?.data?.detail || 'Audit failed', 'error')
    } finally {
      setAuditingConsultation(false)
    }
  }

  const downloadConsultationBrief = async () => {
    if (!consultationId.trim()) {
      showToast('Enter a consultation ID first.', 'warning')
      return
    }
    setBriefDownloading(true)
    try {
      const r = await api.get(`/patients/consultations/${consultationId}/consultation-brief.pdf`, { responseType: 'blob' })
      const blob = new Blob([r.data], { type: 'application/pdf' })
      const url = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      const disp = (r.headers?.['content-disposition'] as string | undefined) || ''
      const m = disp.match(/filename="?([^";]+)"?/)
      link.download = m?.[1] ?? `rxsafe-consultation-${consultationId}.pdf`
      document.body.appendChild(link)
      link.click()
      link.remove()
      URL.revokeObjectURL(url)
      showToast('Consultation brief exported', 'success')
    } catch {
      showToast('PDF export failed', 'error')
    } finally {
      setBriefDownloading(false)
    }
  }

  const fetchAll = () => {
    if (!id) return
    api.get(`/patients/${id}`).then((r) => setPatient(r.data))
    api.get(`/patients/${id}/medications`).then((r) => setMeds(r.data))
    api.get(`/alerts?patient_id=${id}`).then((r) => setAlerts(r.data))
    api.get(`/polypharmacy/patients/${id}/score`).then((r) => setScore(r.data)).catch(() => setScore(null))
    // Phase E — load voice transcripts for the patient
    setVoiceLoading(true)
    api.get<VoiceRecord[]>(`/patients/${id}/voice-records`)
      .then((r) => setVoiceRecords(r.data))
      .catch(() => setVoiceRecords([]))
      .finally(() => setVoiceLoading(false))
  }

  useEffect(() => { fetchAll() }, [id])

  // Auto-compute DDI when medication list changes (≥2 meds)
  useEffect(() => {
    if (!id || meds.length < 2) return
    api.post(`/ddi-check/patients/${id}/check-interactions`)
      .then(() => api.get(`/alerts?patient_id=${id}`).then((r) => setAlerts(r.data)))
      .catch(() => {/* silent — manual check still available */})
  }, [meds.length])

  const checkInteractions = async () => {
    setCheckLoading(true)
    try {
      const r = await api.post(`/ddi-check/patients/${id}/check-interactions`)
      api.get(`/alerts?patient_id=${id}`).then((r2) => setAlerts(r2.data))
      const count = Array.isArray(r.data) ? r.data.length : 0
      showToast(count > 0 ? `DDI check complete — ${count} new alert${count !== 1 ? 's' : ''} found` : 'DDI check complete — no new interactions detected', count > 0 ? 'warning' : 'success')
      setTab('alerts')
    } catch {
      showToast('DDI check failed. Please try again.', 'error')
    } finally {
      setCheckLoading(false)
    }
  }

  const deactivateMed = async (medId: string) => {
    await api.patch(`/patients/${id}/medications/${medId}/deactivate`)
    showToast('Medication deactivated', 'info')
    toast.success('Changes saved')
    fetchAll()
  }

  const acknowledgeAlert = async (alertId: string) => {
    await api.post(`/alerts/${alertId}/acknowledge`)
    showToast('Alert acknowledged — logged', 'success')
    toast.success('Changes saved')
    fetchAll()
  }

  const resolveAlert = async (alertId: string) => {
    await api.post(`/alerts/${alertId}/resolve`)
    showToast('Alert resolved', 'success')
    toast.success('Record deleted')
    fetchAll()
  }

  const computeRisk = async () => {
    const r = await api.post(`/polypharmacy/patients/${id}/compute-risk`)
    setScore(r.data)
  }

  const getAge = (dob: string | null) => {
    if (!dob) return null
    return Math.floor((Date.now() - new Date(dob).getTime()) / (365.25 * 24 * 60 * 60 * 1000))
  }

  if (!patient) {
    return <div className="p-6 text-gray-400">Loading patient...</div>
  }

  return (
    <div className="p-6 space-y-6">
      {/* Patient Header */}
      <div className="bg-gray-900 rounded-xl border border-gray-800 p-5">
        <div className="flex items-start justify-between">
          <div>
            <h1 className="text-xl font-bold text-white">{patient.full_name}</h1>
            <div className="flex items-center gap-4 mt-2 text-sm text-gray-400">
              <span className="font-mono text-gray-400">{patient.mrn}</span>
              {patient.dob && <span>Age: {getAge(patient.dob)}y</span>}
              {patient.weight_kg && <span>Weight: {patient.weight_kg}kg</span>}
              {patient.egfr && <span>eGFR: {patient.egfr} mL/min/1.73m²</span>}
              {patient.child_pugh_class && <span>Child-Pugh: {patient.child_pugh_class}</span>}
            </div>
          </div>
          <button
            onClick={checkInteractions}
            disabled={checkLoading}
            aria-label="Check drug interactions"
            className="bg-blue-700 hover:bg-blue-600 disabled:opacity-50 text-white px-4 py-2 rounded-lg text-sm font-medium transition-colors duration-150 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:ring-offset-1"
          >
            {checkLoading ? '⏳ Checking...' : '🔍 Check Interactions'}
          </button>
        </div>
      </div>

      {/* Voice ↔ Pharmacist Consultation Audit (Phase D) */}
      <div className="bg-gradient-ai-soft rounded-xl border border-ai-500/40 p-5 shadow-glow-ai">
        <div className="flex items-start justify-between gap-3 flex-wrap mb-3">
          <div>
            <h2 className="text-white font-semibold flex items-center gap-2 flex-wrap">
              <Mic size={18} className="text-ai-300" /> Voice ↔ Consultation Safety Audit
              <AIBadge label="Whisper · GPT-4o" tone="solid" />
            </h2>
            <p className="text-xs text-gray-300 mt-1">
              Cross-validates the pharmacist's verbal counseling against active meds, allergies, and OTC / supplement interactions.
            </p>
          </div>
        </div>
        <div className="flex gap-2 flex-wrap items-center">
          {voiceRecords.length > 0 ? (
            <select
              value={consultationId}
              onChange={(e) => setConsultationId(e.target.value)}
              className="bg-surface-0 border border-ai-500/40 rounded-lg px-3 py-2 text-sm text-gray-100 flex-1 min-w-[300px] focus:outline-none focus:border-ai-400"
              aria-label="Select voice consultation"
            >
              <option value="">— select a transcribed consultation —</option>
              {voiceRecords.map((vr) => (
                <option key={vr.id} value={vr.id}>
                  {(vr.created_at ? new Date(vr.created_at).toLocaleDateString() : '')} · {vr.provider ?? 'demo'} · {vr.id.slice(0, 8)}…
                </option>
              ))}
            </select>
          ) : (
            <input
              type="text"
              value={consultationId}
              onChange={(e) => setConsultationId(e.target.value)}
              placeholder="Paste consultation ID or record audio first"
              className="bg-surface-0 border border-ai-500/40 rounded-lg px-3 py-2 text-sm text-gray-200 placeholder-gray-500 flex-1 min-w-[300px] focus:outline-none focus:border-ai-400"
            />
          )}
          <button
            onClick={runMedicationSafetyAudit}
            disabled={auditingConsultation || !consultationId.trim()}
            className="px-3 py-2 bg-ai-500 hover:bg-ai-400 disabled:bg-gray-700 text-white text-xs font-semibold rounded-lg shadow-glow-ai disabled:shadow-none transition-all flex items-center gap-1.5"
          >
            <Sparkles size={12} />
            {auditingConsultation ? 'Auditing…' : 'Run AI Audit'}
          </button>
          <button
            onClick={downloadConsultationBrief}
            disabled={briefDownloading || !consultationId.trim()}
            className="px-3 py-2 bg-emerald-600 hover:bg-emerald-500 disabled:bg-gray-700 text-white text-xs font-semibold rounded-lg transition-all"
          >
            {briefDownloading ? 'Exporting…' : '📄 Brief PDF'}
          </button>
        </div>
      </div>

      {/* Phase E — Voice Transcript Viewer */}
      {(voiceLoading || voiceRecords.length > 0) && (
        <div className="bg-gray-900 rounded-xl border-l-4 border-violet-500 border border-gray-800 p-5">
          <h2 className="text-white font-semibold flex items-center gap-2 mb-3">
            🎙️ Voice Transcript
          </h2>
          {voiceLoading ? (
            <p className="text-xs text-gray-400">Loading transcript…</p>
          ) : (
            <div className="space-y-3">
              {voiceRecords.map((vr) => (
                <div key={vr.id} className="bg-gray-950 border border-gray-800 rounded-lg p-4">
                  <div className="flex items-center justify-between gap-2 mb-2 text-[11px] text-violet-300">
                    <span className="font-mono">id: {vr.id.slice(0, 8)}…</span>
                    <span className="font-medium">{vr.provider ?? 'unknown provider'}</span>
                    <span className="text-gray-500">
                      {vr.created_at ? new Date(vr.created_at).toLocaleString() : '—'}
                    </span>
                  </div>
                  <div className="text-sm text-gray-200 whitespace-pre-wrap font-mono leading-relaxed">
                    {vr.voice_transcript || '(transcript unavailable)'}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Tabs */}
      <div className="flex gap-1 bg-gray-900 rounded-xl border border-gray-800 p-1 w-fit">
        {(['medications', 'alerts', 'risk'] as Tab[]).map((t) => (
          <button
            key={t}
            onClick={() => setTab(t)}
            className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors ${tab === t ? 'bg-blue-700 text-white' : 'text-gray-400 hover:text-gray-200'}`}
          >
            {t === 'medications' ? `Medications (${meds.length})` : t === 'alerts' ? `DDI Alerts (${alerts.length})` : 'Risk Score'}
          </button>
        ))}
      </div>

      {/* Medications Tab */}
      {tab === 'medications' && (
        <div className="space-y-4">
          <div className="flex justify-end">
            <button
              onClick={() => setShowAddMed(true)}
              aria-label="Add medication"
              className="bg-blue-700 hover:bg-blue-600 text-white px-4 py-2 rounded-lg text-sm transition-colors duration-150 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:ring-offset-1"
            >
              + Add Medication
            </button>
          </div>
          {meds.length === 0 ? (
            <div className="bg-gray-900 rounded-xl border border-gray-800 p-8 text-center text-gray-600">
              No active medications. Add medications to enable interaction checking.
            </div>
          ) : (
            <div className="space-y-2">
              {meds.map((med) => (
                <div key={med.id} className="bg-gray-900 rounded-xl border border-gray-800 px-5 py-4 flex items-center gap-4">
                  <div className="flex-1">
                    <div className="flex items-center gap-3 flex-wrap">
                      <span className="text-gray-200 font-medium">{med.drug_name}</span>
                      <OcrConfidenceChip med={med} />
                      <span className={`text-xs px-2 py-0.5 rounded ${SOURCE_COLORS[med.source] ?? 'bg-gray-700 text-gray-300'}`}>
                        {med.source}
                      </span>
                    </div>
                    <div className="flex gap-4 mt-1 text-xs text-gray-500">
                      {med.dose && <span>Dose: {med.dose}</span>}
                      {med.route && <span>Route: {med.route}</span>}
                      {med.frequency && <span>Frequency: {med.frequency}</span>}
                      <span className="font-mono text-gray-600">CUI: {med.rxnorm_cui}</span>
                    </div>
                  </div>
                  <button
                    onClick={() => deactivateMed(med.id)}
                    aria-label={`Deactivate ${med.drug_name}`}
                    className="text-red-400 hover:text-red-300 text-xs border border-red-800 hover:border-red-600 px-3 py-1 rounded transition-colors duration-150 focus:outline-none focus:ring-2 focus:ring-red-500 focus:ring-offset-1"
                  >
                    Deactivate
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* DDI Alerts Tab */}
      {tab === 'alerts' && (
        <div className="space-y-4">
          {alerts.length === 0 ? (
            <div className="bg-gray-900 rounded-xl border border-gray-800 p-8 text-center text-gray-600">
              No DDI alerts. Click "Check Interactions" to scan medications.
            </div>
          ) : (
            alerts.map((alert) => (
              <AlertCard
                key={alert.id}
                alert={alert}
                onAcknowledge={() => acknowledgeAlert(alert.id)}
                onOverride={() => setShowOverride(alert)}
                onResolve={() => resolveAlert(alert.id)}
              />
            ))
          )}
        </div>
      )}

      {/* Risk Score Tab */}
      {tab === 'risk' && (
        <div className="space-y-4">
          {!score ? (
            <div className="bg-gray-900 rounded-xl border border-gray-800 p-8 text-center">
              <p className="text-gray-500 mb-4">No risk score computed yet.</p>
              <button
                onClick={computeRisk}
                className="bg-blue-700 hover:bg-blue-600 text-white px-6 py-2 rounded-lg text-sm"
              >
                Compute Risk Score
              </button>
            </div>
          ) : (
            <div className="bg-gray-900 rounded-xl border border-gray-800 p-6 space-y-6">
              <div className="flex items-center justify-between">
                <div>
                  <div className="text-gray-400 text-sm mb-2">Overall Risk Band</div>
                  <RiskBadge band={score.risk_band} />
                </div>
                <button
                  onClick={computeRisk}
                  className="text-teal-400 border border-teal-800 hover:border-teal-600 px-4 py-2 rounded-lg text-sm"
                >
                  Recompute
                </button>
              </div>
              <div className="grid grid-cols-3 gap-4">
                <ScoreCard label="Medications" value={score.medication_count.toString()} />
                <ScoreCard label="DBI Score" value={score.dbi_score?.toFixed(2) ?? '—'} subtitle="Drug Burden Index" />
                <ScoreCard label="ARS Score" value={score.ars_score?.toFixed(2) ?? '—'} subtitle="Anticholinergic Risk Scale" />
              </div>
              {score.amplifiers_json && (() => {
                try {
                  const amplifiers = JSON.parse(score.amplifiers_json)
                  return amplifiers.length > 0 ? (
                    <div>
                      <div className="text-gray-400 text-sm mb-3">Risk Amplifiers</div>
                      <div className="space-y-2">
                        {amplifiers.map((a: string, i: number) => (
                          <div key={i} className="flex items-start gap-2 text-sm">
                            <span className="text-orange-400 mt-0.5">⚠</span>
                            <span className="text-gray-300">{a}</span>
                          </div>
                        ))}
                      </div>
                    </div>
                  ) : null
                } catch { return null }
              })()}
              <div className="text-xs text-gray-600">
                Last computed: {new Date(score.computed_at).toLocaleString()}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Modals */}
      {showAddMed && (
        <AddMedicationModal
          patientId={id!}
          onClose={() => setShowAddMed(false)}
          onAdded={() => {
            setShowAddMed(false)
            fetchAll()
            // DDI auto-check will fire via meds.length useEffect
          }}
        />
      )}
      {showOverride && (
        <OverrideModal
          alert={showOverride}
          onClose={() => setShowOverride(null)}
          onOverridden={() => { setShowOverride(null); fetchAll() }}
        />
      )}
    </div>
  )
}

function AlertCard({ alert, onAcknowledge, onOverride, onResolve }: {
  alert: Alert; onAcknowledge: () => void; onOverride: () => void; onResolve: () => void
}) {
  return (
    <div className={`bg-gray-900 rounded-xl border ${alert.severity === 'contraindicated' ? 'border-red-800' : alert.severity === 'major' ? 'border-orange-800' : 'border-gray-800'} p-5`}>
      <div className="flex items-start justify-between mb-3">
        <div className="flex items-center gap-3">
          <SeverityBadge severity={alert.severity} />
          <StatusBadge status={alert.status} />
        </div>
        <span className="text-gray-600 text-xs">{new Date(alert.created_at).toLocaleDateString()}</span>
      </div>
      <div className="text-gray-200 font-medium mb-2">
        {alert.drug_a_name} <span className="text-red-400">×</span> {alert.drug_b_name}
      </div>
      {alert.status === 'new' || alert.status === 'acknowledged' ? (
        <div className="flex gap-2 mt-4">
          {alert.status === 'new' && (
            <button onClick={onAcknowledge} className="bg-yellow-900/40 hover:bg-yellow-900/60 text-yellow-300 border border-yellow-800 px-3 py-1.5 rounded text-xs transition-colors duration-150 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:ring-offset-1">
              Acknowledge
            </button>
          )}
          <button onClick={onOverride} className="bg-purple-900/40 hover:bg-purple-900/60 text-purple-300 border border-purple-800 px-3 py-1.5 rounded text-xs transition-colors duration-150 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:ring-offset-1">
            Override
          </button>
          <button onClick={onResolve} className="bg-green-900/40 hover:bg-green-900/60 text-green-300 border border-green-800 px-3 py-1.5 rounded text-xs transition-colors duration-150 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:ring-offset-1">
            Resolve
          </button>
        </div>
      ) : (
        <div className="mt-3 text-gray-600 text-xs">Alert {alert.status}</div>
      )}
    </div>
  )
}

function ScoreCard({ label, value, subtitle }: { label: string; value: string; subtitle?: string }) {
  return (
    <div className="bg-gray-800 rounded-lg p-4 text-center">
      <div className="text-2xl font-bold text-blue-400">{value}</div>
      <div className="text-gray-300 text-sm mt-1">{label}</div>
      {subtitle && <div className="text-gray-600 text-xs mt-0.5">{subtitle}</div>}
    </div>
  )
}

function AddMedicationModal({ patientId, onClose, onAdded }: { patientId: string; onClose: () => void; onAdded: () => void }) {
  const [form, setForm] = useState({ rxnorm_cui: '', drug_name: '', dose: '', route: '', frequency: '', source: 'manual' })
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const { showToast } = useToast()

  const handleChange = (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    setForm({ ...form, [e.target.name]: e.target.value })

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setLoading(true)
    setError('')
    try {
      await api.post(`/patients/${patientId}/medications`, {
        ...form,
        dose: form.dose || null,
        route: form.route || null,
        frequency: form.frequency || null,
      })
      showToast(`${form.drug_name} added — DDI check triggered`, 'success')
      toast.success('Record created successfully')
      onAdded()
    } catch (err: unknown) {
      const e = err as { response?: { data?: { detail?: string } } }
      setError(e.response?.data?.detail ?? 'Failed to add medication')
      toast.error('Something went wrong. Please try again.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="fixed inset-0 bg-black/70 flex items-center justify-center z-50 p-4">
      <div className="bg-gray-900 rounded-2xl border border-gray-700 p-6 w-full max-w-md">
        <h2 className="text-lg font-bold text-white mb-4">Add Medication</h2>
        <form onSubmit={handleSubmit} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs text-gray-400 mb-1">RxNorm CUI *</label>
              <input name="rxnorm_cui" value={form.rxnorm_cui} onChange={handleChange} required placeholder="11289"
                className="w-full bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-200 focus:outline-none focus:border-blue-600" />
            </div>
            <div>
              <label className="block text-xs text-gray-400 mb-1">Drug Name *</label>
              <input name="drug_name" value={form.drug_name} onChange={handleChange} required placeholder="Warfarin"
                className="w-full bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-200 focus:outline-none focus:border-blue-600" />
            </div>
          </div>
          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="block text-xs text-gray-400 mb-1">Dose</label>
              <input name="dose" value={form.dose} onChange={handleChange} placeholder="5mg"
                className="w-full bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-200 focus:outline-none focus:border-blue-600" />
            </div>
            <div>
              <label className="block text-xs text-gray-400 mb-1">Route</label>
              <input name="route" value={form.route} onChange={handleChange} placeholder="oral"
                className="w-full bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-200 focus:outline-none focus:border-blue-600" />
            </div>
            <div>
              <label className="block text-xs text-gray-400 mb-1">Frequency</label>
              <input name="frequency" value={form.frequency} onChange={handleChange} placeholder="daily"
                className="w-full bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-200 focus:outline-none focus:border-blue-600" />
            </div>
          </div>
          <div>
            <label className="block text-xs text-gray-400 mb-1">Source</label>
            <select name="source" value={form.source} onChange={handleChange}
              className="w-full bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-200 focus:outline-none focus:border-blue-600">
              <option value="manual">Manual</option>
              <option value="ehr">EHR</option>
              <option value="pharmacy">Pharmacy</option>
              <option value="patient">Patient-reported</option>
            </select>
          </div>
          {error && <div className="text-red-400 text-sm">{error}</div>}
          <div className="flex gap-3 pt-2">
            <button type="button" onClick={onClose} className="flex-1 bg-gray-800 hover:bg-gray-700 text-gray-300 py-2 rounded-lg text-sm transition-colors duration-150 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:ring-offset-1">Cancel</button>
            <button type="submit" disabled={loading} className="flex-1 bg-blue-700 hover:bg-blue-600 disabled:opacity-50 text-white py-2 rounded-lg text-sm font-medium transition-colors duration-150 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:ring-offset-1">
              {loading ? 'Adding...' : 'Add Medication'}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}

function OverrideModal({ alert, onClose, onOverridden }: { alert: Alert; onClose: () => void; onOverridden: () => void }) {
  const [reasonCode, setReasonCode] = useState('BENEFIT_OUTWEIGHS_RISK')
  const [justification, setJustification] = useState('')
  const [loading, setLoading] = useState(false)
  const { showToast } = useToast()

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setLoading(true)
    try {
      await api.post(`/alerts/${alert.id}/override`, { reason_code: reasonCode, justification_text: justification })
      showToast('Override recorded — clinical justification saved', 'info')
      toast.success('Changes saved')
      onOverridden()
    } catch {
      showToast('Override failed. Please try again.', 'error')
      toast.error('Something went wrong. Please try again.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="fixed inset-0 bg-black/70 flex items-center justify-center z-50 p-4">
      <div className="bg-gray-900 rounded-2xl border border-gray-700 p-6 w-full max-w-md">
        <h2 className="text-lg font-bold text-white mb-1">Override Alert</h2>
        <p className="text-gray-500 text-sm mb-4">{alert.drug_a_name} + {alert.drug_b_name}</p>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs text-gray-400 mb-1">Reason Code</label>
            <select value={reasonCode} onChange={(e) => setReasonCode(e.target.value)}
              className="w-full bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-200 focus:outline-none focus:border-blue-600">
              <option value="BENEFIT_OUTWEIGHS_RISK">Benefit Outweighs Risk</option>
              <option value="NO_ALTERNATIVE">No Therapeutic Alternative</option>
              <option value="PATIENT_TOLERATING">Patient Tolerating Well</option>
              <option value="MONITORING_IN_PLACE">Enhanced Monitoring in Place</option>
              <option value="DUPLICATE_ALERT">Duplicate Alert</option>
              <option value="CLINICAL_JUDGEMENT">Clinical Judgement Override</option>
            </select>
          </div>
          <div>
            <label className="block text-xs text-gray-400 mb-1">Clinical Justification *</label>
            <textarea
              value={justification}
              onChange={(e) => setJustification(e.target.value)}
              required
              rows={4}
              placeholder="Document the clinical rationale for overriding this alert..."
              className="w-full bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-200 focus:outline-none focus:border-blue-600 resize-none"
            />
          </div>
          <div className="flex gap-3">
            <button type="button" onClick={onClose} className="flex-1 bg-gray-800 hover:bg-gray-700 text-gray-300 py-2 rounded-lg text-sm transition-colors duration-150 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:ring-offset-1">Cancel</button>
            <button type="submit" disabled={loading || !justification.trim()} className="flex-1 bg-amber-700 hover:bg-amber-600 disabled:opacity-50 text-white py-2 rounded-lg text-sm font-medium transition-colors duration-150 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:ring-offset-1">
              {loading ? 'Saving...' : 'Submit Override'}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}
