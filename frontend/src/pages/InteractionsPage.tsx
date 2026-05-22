import React, { useEffect, useState } from 'react'
import { Pill, Search as SearchIcon } from 'lucide-react'
import api from '../api/client'
import { DrugInteraction, AlternativeDrug } from '../api/types'
import SeverityBadge from '../components/SeverityBadge'
import AIBadge from '../components/AIBadge'
import toast from 'react-hot-toast'

// ── Severity colour map ───────────────────────────────────────────────────────
const severityColors: Record<string, { border: string; bg: string; text: string; bar: string }> = {
  contraindicated: { border: 'border-red-600', bg: 'bg-red-900/20', text: 'text-red-400', bar: 'bg-red-500' },
  major:           { border: 'border-orange-500', bg: 'bg-orange-900/20', text: 'text-orange-400', bar: 'bg-orange-500' },
  moderate:        { border: 'border-yellow-500', bg: 'bg-yellow-900/20', text: 'text-yellow-400', bar: 'bg-yellow-500' },
  minor:           { border: 'border-blue-500', bg: 'bg-blue-900/20', text: 'text-blue-400', bar: 'bg-blue-500' },
}

// ── Evidence progress bar ─────────────────────────────────────────────────────
function EvidenceBar({ level }: { level: string | null }) {
  if (!level) return null
  const width = level.includes('1') ? 'w-full' : level.includes('2') ? 'w-2/3' : 'w-1/3'
  const label = level.includes('1') ? 'High' : level.includes('2') ? 'Moderate' : 'Low'
  const color = level.includes('1') ? 'bg-green-500' : level.includes('2') ? 'bg-yellow-500' : 'bg-gray-500'
  return (
    <div className="flex items-center gap-2">
      <span className="text-xs text-gray-500 w-24 shrink-0">Evidence</span>
      <div className="flex-1 bg-gray-700 rounded-full h-1.5">
        <div className={`${color} ${width} h-1.5 rounded-full`} />
      </div>
      <span className="text-xs text-gray-400 w-14 text-right">{label}</span>
    </div>
  )
}

// ── CYP pathway chip ──────────────────────────────────────────────────────────
function CYPChip({ pathway }: { pathway: string | null }) {
  if (!pathway) return null
  return (
    <span className="inline-flex items-center gap-1 bg-purple-900/40 border border-purple-700 text-purple-300 text-xs font-mono px-2 py-0.5 rounded-full">
      <span className="text-purple-400">⚗</span> {pathway}
    </span>
  )
}

// ── Checklist row ─────────────────────────────────────────────────────────────
function CheckRow({ text, color = 'text-gray-300' }: { text: string; color?: string }) {
  return (
    <li className={`flex items-start gap-2 text-sm ${color}`}>
      <span className="mt-0.5 shrink-0 text-green-500">✓</span>
      {text}
    </li>
  )
}

// ── Warning row ───────────────────────────────────────────────────────────────
function WarnRow({ text }: { text: string }) {
  return (
    <li className="flex items-start gap-2 text-sm text-orange-300">
      <span className="mt-0.5 shrink-0">⚠</span>
      {text}
    </li>
  )
}

// ── Alternative drug card ─────────────────────────────────────────────────────
function AltCard({ alt }: { alt: AlternativeDrug }) {
  return (
    <div className="bg-gray-800 border border-gray-700 rounded-lg p-3 space-y-1">
      <div className="flex items-center justify-between">
        <span className="text-sm font-semibold text-white">{alt.drug_name}</span>
        <span className="text-xs bg-gray-700 text-gray-400 px-2 py-0.5 rounded-full">{alt.drug_class}</span>
      </div>
      <p className="text-xs text-gray-400">{alt.rationale}</p>
      <p className="text-xs text-yellow-500/80 italic">{alt.monitoring_notes}</p>
    </div>
  )
}

// ── Confidence badge ──────────────────────────────────────────────────────────
function ConfidenceBadge({ label, score }: { label: string; score: number }) {
  const colorMap: Record<string, string> = {
    High: 'bg-green-900/50 border-green-700 text-green-300',
    Moderate: 'bg-yellow-900/50 border-yellow-700 text-yellow-300',
    Low: 'bg-gray-800 border-gray-600 text-gray-400',
  }
  const color = colorMap[label] ?? colorMap.Low
  return (
    <span className={`inline-flex items-center gap-1.5 border text-xs px-2.5 py-1 rounded-full font-medium ${color}`}>
      <span className="w-1.5 h-1.5 rounded-full bg-current opacity-80" />
      AI Confidence: {label} ({Math.round(score * 100)}%)
    </span>
  )
}

// ── AI Insight panel (insight tab) ────────────────────────────────────────────
interface InsightData {
  ai_explanation: string
  clinical_consequences: string[]
  monitoring_parameters: string[]
  management_recommendations: string[]
  risk_amplifiers: string[]
  alternatives_for_drug_a: AlternativeDrug[]
  alternatives_for_drug_b: AlternativeDrug[]
  drug_a: string
  drug_b: string
  confidence_score: number
  confidence_label: string
  patient_note?: string
}

interface AlternativesData {
  drug_a: string
  drug_b: string
  alternatives_for_drug_a: AlternativeDrug[]
  alternatives_for_drug_b: AlternativeDrug[]
  confidence_score: number
  confidence_label: string
  patient_context?: Record<string, unknown> | null
}

interface ManagementData {
  monitoring_parameters: string[]
  management_recommendations: string[]
  risk_amplifiers: string[]
  dose_adjustment_guidance: string
  patient_note?: string
  confidence_score: number
  confidence_label: string
}

function AIInsightTabPanel({ data }: { data: InsightData }) {
  return (
    <div className="space-y-5 mt-4">
      {/* AI explanation */}
      <div className="bg-green-950/30 border border-green-800/50 rounded-xl p-4">
        <div className="flex items-center justify-between gap-2 mb-3 flex-wrap">
          <div className="flex items-center gap-2">
            <span className="text-green-400 text-lg">✦</span>
            <span className="text-green-400 text-xs font-bold uppercase tracking-widest">AI Clinical Analysis</span>
          </div>
          <ConfidenceBadge label={data.confidence_label} score={data.confidence_score} />
        </div>
        {data.patient_note && (
          <div className="bg-yellow-900/20 border border-yellow-800/40 rounded-lg p-3 mb-3 text-xs text-yellow-300 whitespace-pre-line">
            {data.patient_note}
          </div>
        )}
        <p className="text-gray-300 text-sm leading-relaxed whitespace-pre-line">{data.ai_explanation}</p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {/* Clinical consequences */}
        <div className="bg-gray-800/60 rounded-xl p-4">
          <h4 className="text-xs font-bold uppercase tracking-widest text-red-400 mb-3">Clinical Consequences</h4>
          <ul className="space-y-1.5">
            {data.clinical_consequences.map((c, i) => (
              <WarnRow key={i} text={c} />
            ))}
          </ul>
        </div>

        {/* Risk amplifiers */}
        <div className="bg-gray-800/60 rounded-xl p-4">
          <h4 className="text-xs font-bold uppercase tracking-widest text-yellow-400 mb-3">Risk Amplifiers</h4>
          <ul className="space-y-1.5">
            {data.risk_amplifiers.map((r, i) => (
              <li key={i} className="flex items-start gap-2 text-sm text-yellow-300">
                <span className="mt-0.5 shrink-0 text-yellow-500">▲</span>
                {r}
              </li>
            ))}
          </ul>
        </div>

        {/* Monitoring */}
        <div className="bg-gray-800/60 rounded-xl p-4">
          <h4 className="text-xs font-bold uppercase tracking-widest text-blue-400 mb-3">Monitoring Parameters</h4>
          <ul className="space-y-1.5">
            {data.monitoring_parameters.map((m, i) => (
              <CheckRow key={i} text={m} color="text-blue-200" />
            ))}
          </ul>
        </div>

        {/* Management */}
        <div className="bg-gray-800/60 rounded-xl p-4">
          <h4 className="text-xs font-bold uppercase tracking-widest text-green-400 mb-3">Management Steps</h4>
          <ol className="space-y-1.5">
            {data.management_recommendations.map((m, i) => (
              <li key={i} className="flex items-start gap-2 text-sm text-gray-300">
                <span className="shrink-0 w-5 h-5 rounded-full bg-green-800 text-green-300 text-xs flex items-center justify-center font-bold">{i + 1}</span>
                {m}
              </li>
            ))}
          </ol>
        </div>
      </div>
    </div>
  )
}

function AIAlternativesTabPanel({ data }: { data: AlternativesData }) {
  const hasAlts = data.alternatives_for_drug_a.length > 0 || data.alternatives_for_drug_b.length > 0
  return (
    <div className="space-y-5 mt-4">
      <div className="bg-purple-950/30 border border-purple-800/50 rounded-xl p-4">
        <div className="flex items-center justify-between gap-2 mb-3 flex-wrap">
          <div className="flex items-center gap-2">
            <span className="text-purple-400 text-lg">⇄</span>
            <span className="text-purple-400 text-xs font-bold uppercase tracking-widest">Safer Drug Alternatives</span>
          </div>
          <ConfidenceBadge label={data.confidence_label} score={data.confidence_score} />
        </div>
        <p className="text-gray-400 text-sm">
          Alternative agents with lower interaction risk to replace one or both drugs in this combination.
          {data.patient_context && (
            <span className="text-yellow-400/80"> Patient context applied.</span>
          )}
        </p>
      </div>

      {!hasAlts ? (
        <div className="text-gray-500 text-sm py-4 text-center">No specific alternatives available for this drug pair.</div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          {data.alternatives_for_drug_a.length > 0 && (
            <div>
              <p className="text-xs font-semibold text-gray-400 uppercase tracking-wide mb-3">
                Alternatives to {data.drug_a}
              </p>
              <div className="space-y-2">
                {data.alternatives_for_drug_a.map((alt, i) => <AltCard key={i} alt={alt} />)}
              </div>
            </div>
          )}
          {data.alternatives_for_drug_b.length > 0 && (
            <div>
              <p className="text-xs font-semibold text-gray-400 uppercase tracking-wide mb-3">
                Alternatives to {data.drug_b}
              </p>
              <div className="space-y-2">
                {data.alternatives_for_drug_b.map((alt, i) => <AltCard key={i} alt={alt} />)}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  )
}

function AIManagementTabPanel({ data }: { data: ManagementData }) {
  return (
    <div className="space-y-5 mt-4">
      <div className="bg-blue-950/30 border border-blue-800/50 rounded-xl p-4">
        <div className="flex items-center justify-between gap-2 mb-3 flex-wrap">
          <div className="flex items-center gap-2">
            <span className="text-blue-400 text-lg">📋</span>
            <span className="text-blue-400 text-xs font-bold uppercase tracking-widest">Monitoring Protocol</span>
          </div>
          <ConfidenceBadge label={data.confidence_label} score={data.confidence_score} />
        </div>
        {data.patient_note && (
          <div className="bg-yellow-900/20 border border-yellow-800/40 rounded-lg p-3 mb-3 text-xs text-yellow-300">
            {data.patient_note}
          </div>
        )}
        {data.dose_adjustment_guidance && (
          <p className="text-gray-300 text-sm leading-relaxed">{data.dose_adjustment_guidance}</p>
        )}
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {/* Monitoring parameters */}
        <div className="bg-gray-800/60 rounded-xl p-4">
          <h4 className="text-xs font-bold uppercase tracking-widest text-blue-400 mb-3">Lab Tests &amp; Monitoring Schedule</h4>
          <ul className="space-y-1.5">
            {data.monitoring_parameters.map((m, i) => (
              <CheckRow key={i} text={m} color="text-blue-200" />
            ))}
          </ul>
        </div>

        {/* Management steps */}
        <div className="bg-gray-800/60 rounded-xl p-4">
          <h4 className="text-xs font-bold uppercase tracking-widest text-green-400 mb-3">Management Steps</h4>
          <ol className="space-y-1.5">
            {data.management_recommendations.map((m, i) => (
              <li key={i} className="flex items-start gap-2 text-sm text-gray-300">
                <span className="shrink-0 w-5 h-5 rounded-full bg-green-800 text-green-300 text-xs flex items-center justify-center font-bold">{i + 1}</span>
                {m}
              </li>
            ))}
          </ol>
        </div>

        {/* Warning signs */}
        <div className="bg-gray-800/60 rounded-xl p-4 md:col-span-2">
          <h4 className="text-xs font-bold uppercase tracking-widest text-red-400 mb-3">Warning Signs &amp; Toxicity Triggers</h4>
          <ul className="space-y-1.5">
            {data.risk_amplifiers.map((r, i) => (
              <WarnRow key={i} text={r} />
            ))}
          </ul>
        </div>
      </div>
    </div>
  )
}

// ── Follow-up prompt ──────────────────────────────────────────────────────────
function FollowUpPrompt({ interactionId, drugA, drugB }: { interactionId: string; drugA: string; drugB: string }) {
  const [question, setQuestion] = useState('')
  const [answer, setAnswer] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!question.trim()) return
    setLoading(true)
    setError('')
    setAnswer('')
    try {
      const r = await api.post(`/interactions/${interactionId}/ai-followup`, { question })
      setAnswer(r.data.answer)
    } catch {
      setError('Failed to get AI response. Please try again.')
      toast.error('Something went wrong. Please try again.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="mt-5 bg-gray-800/40 border border-gray-700 rounded-xl p-4">
      <div className="flex items-center gap-2 mb-3">
        <span className="text-green-400 text-sm">💬</span>
        <span className="text-xs font-semibold text-gray-400 uppercase tracking-widest">Ask a follow-up about {drugA} + {drugB}</span>
      </div>
      <form onSubmit={submit} className="flex gap-2">
        <input
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder={`e.g. "What if we reduce the dose?" or "Which labs do I check first?"`}
          className="flex-1 bg-gray-900 border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-200 placeholder-gray-600 focus:outline-none focus:border-blue-600"
        />
        <button
          type="submit"
          disabled={loading || !question.trim()}
          aria-label="Ask AI follow-up question"
          className="bg-teal-900/60 hover:bg-teal-800/70 disabled:opacity-50 border border-teal-700 text-teal-300 text-sm font-medium px-4 py-2 rounded-lg transition-colors duration-150 whitespace-nowrap focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:ring-offset-1"
        >
          {loading ? (
            <span className="flex items-center gap-1.5">
              <svg className="animate-spin h-3.5 w-3.5" viewBox="0 0 24 24" fill="none">
                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8z" />
              </svg>
              Asking...
            </span>
          ) : 'Ask AI'}
        </button>
      </form>
      {error && <p className="text-red-400 text-xs mt-2">{error}</p>}
      {answer && (
        <div className="mt-3 bg-green-950/30 border border-green-800/40 rounded-lg p-3">
          <p className="text-xs text-green-400 font-semibold mb-1.5 uppercase tracking-widest">AI Response</p>
          <p className="text-gray-300 text-sm leading-relaxed">{answer}</p>
        </div>
      )}
    </div>
  )
}

// ── Expanded interaction card ──────────────────────────────────────────────────
type AITab = 'insight' | 'alternatives' | 'management'

function InteractionCard({ inter }: { inter: DrugInteraction }) {
  const [expanded, setExpanded] = useState(false)
  const [activeTab, setActiveTab] = useState<AITab>('insight')
  const [insightData, setInsightData] = useState<InsightData | null>(null)
  const [alternativesData, setAlternativesData] = useState<AlternativesData | null>(null)
  const [managementData, setManagementData] = useState<ManagementData | null>(null)
  const [loadingTab, setLoadingTab] = useState<AITab | null>(null)
  const [tabErrors, setTabErrors] = useState<Partial<Record<AITab, string>>>({})
  const [aiShown, setAiShown] = useState(false)
  const colors = severityColors[inter.severity] ?? severityColors.minor

  const loadTab = async (tab: AITab) => {
    if (tab === 'insight' && insightData) return
    if (tab === 'alternatives' && alternativesData) return
    if (tab === 'management' && managementData) return

    setLoadingTab(tab)
    setTabErrors((prev) => ({ ...prev, [tab]: '' }))
    try {
      const r = await api.get(`/interactions/${inter.id}/ai-insight?tab_type=${tab}`)
      if (tab === 'insight') setInsightData(r.data)
      else if (tab === 'alternatives') setAlternativesData(r.data)
      else setManagementData(r.data)
    } catch {
      setTabErrors((prev) => ({ ...prev, [tab]: 'Failed to load AI data. Please try again.' }))
    } finally {
      setLoadingTab(null)
    }
  }

  const handleGenerateAI = () => {
    setAiShown(true)
    loadTab('insight')
  }

  const handleTabClick = (tab: AITab) => {
    setActiveTab(tab)
    loadTab(tab)
  }

  const tabConfig: { key: AITab; label: string; icon: string }[] = [
    { key: 'insight', label: 'Insight', icon: '✦' },
    { key: 'alternatives', label: 'Alternatives', icon: '⇄' },
    { key: 'management', label: 'Management', icon: '📋' },
  ]

  return (
    <div className={`bg-gray-900 rounded-xl border ${expanded ? colors.border : 'border-gray-800'} overflow-hidden transition-all`}>
      {/* Header row */}
      <div
        className="px-5 py-4 flex items-center gap-4 cursor-pointer hover:bg-gray-800/30 transition-colors"
        onClick={() => setExpanded(!expanded)}
      >
        <SeverityBadge severity={inter.severity} />
        <div className="flex-1 min-w-0">
          <div className="text-gray-200 font-semibold">
            {inter.drug_a_name}
            <span className="text-gray-500 mx-2">↔</span>
            {inter.drug_b_name}
          </div>
          <div className="flex flex-wrap gap-3 mt-1.5 items-center">
            <CYPChip pathway={inter.cyp450_pathway} />
            {inter.evidence_level && (
              <span className="text-xs text-gray-500">{inter.evidence_level}</span>
            )}
            <span className="text-xs text-gray-600">Source: {inter.source}</span>
          </div>
        </div>
        {/* Evidence mini-bar (desktop only) */}
        <div className="hidden lg:flex w-40 shrink-0">
          <EvidenceBar level={inter.evidence_level} />
        </div>
        <span className={`shrink-0 transition-transform duration-200 ${colors.text} ${expanded ? 'rotate-180' : ''}`}>
          ▼
        </span>
      </div>

      {/* Expanded panel */}
      {expanded && (
        <div className={`border-t ${colors.border} ${colors.bg} px-5 pb-5 pt-4`}>

          {/* Mechanism */}
          <div className="mb-4">
            <h4 className="text-xs font-bold uppercase tracking-widest text-gray-500 mb-2">Pharmacological Mechanism</h4>
            <p className="text-gray-300 text-sm leading-relaxed">{inter.mechanism_text}</p>
          </div>

          {/* CUI codes row */}
          <div className="flex gap-6 mb-4 text-xs">
            <div>
              <span className="text-gray-600">RxNorm CUI — {inter.drug_a_name}: </span>
              <span className="font-mono text-gray-400">{inter.drug_a_cui}</span>
            </div>
            <div>
              <span className="text-gray-600">RxNorm CUI — {inter.drug_b_name}: </span>
              <span className="font-mono text-gray-400">{inter.drug_b_cui}</span>
            </div>
          </div>

          {/* AI Insight section */}
          {!aiShown ? (
            <button
              onClick={handleGenerateAI}
              aria-label="Generate AI clinical insight"
              className="flex items-center gap-2 bg-teal-900/50 hover:bg-teal-800/60 border border-teal-700 text-teal-300 text-sm font-medium px-4 py-2 rounded-lg transition-colors duration-150 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:ring-offset-1"
            >
              <span className="text-base">✦</span>
              Generate AI Clinical Insight
            </button>
          ) : (
            <div>
              {/* Tab switcher */}
              <div className="flex gap-1 bg-gray-800/60 rounded-xl p-1 w-fit mb-1">
                {tabConfig.map(({ key, label, icon }) => (
                  <button
                    key={key}
                    onClick={() => handleTabClick(key)}
                    className={`flex items-center gap-1.5 px-4 py-1.5 rounded-lg text-xs font-medium transition-colors duration-150 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:ring-offset-1 ${
                      activeTab === key
                        ? 'bg-blue-700 text-white'
                        : 'text-gray-400 hover:text-gray-200'
                    }`}
                  >
                    <span>{icon}</span>
                    {label}
                  </button>
                ))}
              </div>

              {/* Tab descriptions */}
              <div className="text-xs text-gray-600 mb-3 ml-1">
                {activeTab === 'insight' && 'Mechanism of action, risk summary, and clinical consequences'}
                {activeTab === 'alternatives' && 'Alternative drugs with lower interaction risk for each agent'}
                {activeTab === 'management' && 'Monitoring protocol, lab schedule, frequency, and warning signs'}
              </div>

              {/* Loading state */}
              {loadingTab === activeTab && (
                <div className="flex items-center gap-3 text-green-400 text-sm py-6">
                  <svg className="animate-spin h-5 w-5" viewBox="0 0 24 24" fill="none">
                    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                    <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8z" />
                  </svg>
                  <span>
                    {activeTab === 'insight' && 'Analysing interaction with AI clinical model...'}
                    {activeTab === 'alternatives' && 'Identifying safer drug alternatives...'}
                    {activeTab === 'management' && 'Generating monitoring protocol...'}
                  </span>
                </div>
              )}

              {/* Error state */}
              {tabErrors[activeTab] && loadingTab !== activeTab && (
                <p className="text-red-400 text-sm py-2">{tabErrors[activeTab]}</p>
              )}

              {/* Tab content */}
              {activeTab === 'insight' && insightData && loadingTab !== 'insight' && (
                <AIInsightTabPanel data={insightData} />
              )}
              {activeTab === 'alternatives' && alternativesData && loadingTab !== 'alternatives' && (
                <AIAlternativesTabPanel data={alternativesData} />
              )}
              {activeTab === 'management' && managementData && loadingTab !== 'management' && (
                <AIManagementTabPanel data={managementData} />
              )}

              {/* Follow-up prompt — always visible once AI is shown */}
              <FollowUpPrompt
                interactionId={inter.id}
                drugA={inter.drug_a_name}
                drugB={inter.drug_b_name}
              />
            </div>
          )}
        </div>
      )}
    </div>
  )
}

// ── Severity counts pill ──────────────────────────────────────────────────────
function SeverityPill({ label, count, color }: { label: string; count: number; color: string }) {
  return (
    <div className={`flex items-center gap-1.5 px-3 py-1.5 rounded-full border ${color} text-xs font-medium`}>
      <span>{count}</span>
      <span className="uppercase tracking-wide">{label}</span>
    </div>
  )
}

// ── Main page ─────────────────────────────────────────────────────────────────
export default function InteractionsPage() {
  const [interactions, setInteractions] = useState<DrugInteraction[]>([])
  const [loading, setLoading] = useState(true)
  const [search, setSearch] = useState('')
  const [filterSeverity, setFilterSeverity] = useState('')
  const fetchInteractions = () => {
    setLoading(true)
    const params = new URLSearchParams()
    if (search) params.set('search', search)
    if (filterSeverity) params.set('severity', filterSeverity)
    api.get(`/interactions?${params}`).then((r) => setInteractions(r.data)).finally(() => setLoading(false))
  }

  useEffect(() => { fetchInteractions() }, [search, filterSeverity])

  const counts = {
    contraindicated: interactions.filter(i => i.severity === 'contraindicated').length,
    major: interactions.filter(i => i.severity === 'major').length,
    moderate: interactions.filter(i => i.severity === 'moderate').length,
    minor: interactions.filter(i => i.severity === 'minor').length,
  }

  return (
    <div className="p-6 space-y-6">
      {/* Header */}
      <div className="flex items-start justify-between flex-wrap gap-3">
        <div>
          <h2 className="flex items-center gap-2 text-2xl font-bold text-white">
            <Pill size={24} className="text-ai-400" />
            Interaction Knowledge Base
            <AIBadge label="GPT-4o explainers" tone="solid" />
          </h2>
          <p className="text-gray-400 text-sm mt-1">
            {interactions.length} drug-drug interactions · FDA-sourced · AI-powered mechanism &amp; alternative-drug insights
          </p>
        </div>
      </div>

      {/* Severity counts */}
      {interactions.length > 0 && (
        <div className="flex flex-wrap gap-2">
          <SeverityPill label="Contraindicated" count={counts.contraindicated} color="border-red-700 text-red-400 bg-red-950/30" />
          <SeverityPill label="Major" count={counts.major} color="border-orange-700 text-orange-400 bg-orange-950/30" />
          <SeverityPill label="Moderate" count={counts.moderate} color="border-yellow-700 text-yellow-400 bg-yellow-950/30" />
          <SeverityPill label="Minor" count={counts.minor} color="border-blue-700 text-blue-400 bg-blue-950/30" />
        </div>
      )}

      {/* Filters */}
      <div className="flex gap-3 flex-wrap">
        <div className="relative">
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search drug name..."
            className="bg-gray-900 border border-gray-700 rounded-lg pl-9 pr-4 py-2 text-sm text-gray-200 focus:outline-none focus:border-blue-600 w-64"
          />
          <SearchIcon size={14} className="absolute left-3 top-2.5 text-gray-500" />
        </div>
        <select
          value={filterSeverity}
          onChange={(e) => setFilterSeverity(e.target.value)}
          className="bg-gray-900 border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-200 focus:outline-none focus:border-blue-600"
        >
          <option value="">All Severities</option>
          <option value="contraindicated">Contraindicated</option>
          <option value="major">Major</option>
          <option value="moderate">Moderate</option>
          <option value="minor">Minor</option>
        </select>
      </div>

      {/* Interactions list */}
      <div className="space-y-2">
        {loading ? (
          <div className="text-center text-gray-600 py-12">Loading interactions...</div>
        ) : interactions.length === 0 ? (
          <div className="bg-gray-900 rounded-xl border border-gray-800 p-10 text-center text-gray-600">
            No interactions found. Use the Admin panel to populate the database.
          </div>
        ) : (
          interactions.map((inter) => <InteractionCard key={inter.id} inter={inter} />)
        )}
      </div>
    </div>
  )
}
