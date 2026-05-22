import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { AlertTriangle, Eye } from 'lucide-react'
import api from '../api/client'
import { Alert } from '../api/types'
import SeverityBadge from '../components/SeverityBadge'
import StatusBadge from '../components/StatusBadge'
import { useToast } from '../components/Toast'
import toast from 'react-hot-toast'

const SEVERITY_BORDER: Record<string, string> = {
  contraindicated: '#dc2626',
  major: '#ea580c',
  moderate: '#ca8a04',
  minor: '#2563eb',
}

const SEVERITY_BG: Record<string, string> = {
  contraindicated: 'bg-red-950/30',
  major: 'bg-orange-950/20',
  moderate: 'bg-yellow-950/20',
  minor: 'bg-blue-950/20',
}

const OVERRIDE_REASONS = [
  { value: 'BENEFIT_OUTWEIGHS_RISK', label: 'Benefit outweighs risk' },
  { value: 'PATIENT_SPECIFIC_INDICATION', label: 'Patient-specific indication' },
  { value: 'SPECIALIST_RECOMMENDATION', label: 'Specialist recommendation' },
  { value: 'NO_ALTERNATIVE_AVAILABLE', label: 'No suitable alternative available' },
  { value: 'MONITORING_IN_PLACE', label: 'Enhanced monitoring in place' },
  { value: 'LOW_CLINICAL_RELEVANCE', label: 'Low clinical relevance in this patient' },
]

interface OverrideModal {
  alertId: string
  drugA: string
  drugB: string
}

export default function AlertsPage() {
  const navigate = useNavigate()
  const [alerts, setAlerts] = useState<Alert[]>([])
  const [loading, setLoading] = useState(true)
  const [filterSeverity, setFilterSeverity] = useState('')
  const [filterStatus, setFilterStatus] = useState('')
  const [selected, setSelected] = useState<Set<string>>(new Set())
  const [overrideModal, setOverrideModal] = useState<OverrideModal | null>(null)
  const [overrideReason, setOverrideReason] = useState('BENEFIT_OUTWEIGHS_RISK')
  const [overrideJustification, setOverrideJustification] = useState('')
  const [overrideLoading, setOverrideLoading] = useState(false)
  const { showToast } = useToast()

  const fetchAlerts = () => {
    setLoading(true)
    const params = new URLSearchParams()
    if (filterSeverity) params.set('severity', filterSeverity)
    if (filterStatus) params.set('status', filterStatus)
    api.get(`/alerts?${params}&limit=200`)
      .then((r) => setAlerts(r.data))
      .finally(() => setLoading(false))
  }

  useEffect(() => { fetchAlerts() }, [filterSeverity, filterStatus])

  const bulkAcknowledge = async () => {
    await Promise.all([...selected].map((id) => api.post(`/alerts/${id}/acknowledge`)))
    showToast(`${selected.size} alert${selected.size !== 1 ? 's' : ''} acknowledged`, 'success')
    toast.success(`${selected.size} alert${selected.size !== 1 ? 's' : ''} acknowledged`)
    setSelected(new Set())
    fetchAlerts()
  }

  const toggleSelect = (id: string) => {
    const next = new Set(selected)
    if (next.has(id)) next.delete(id); else next.add(id)
    setSelected(next)
  }

  const submitOverride = async () => {
    if (!overrideModal || !overrideJustification.trim()) return
    setOverrideLoading(true)
    try {
      await api.post(`/alerts/${overrideModal.alertId}/override`, {
        reason_code: overrideReason,
        justification_text: overrideJustification,
      })
      showToast('Override recorded — clinical justification saved', 'info')
      toast.success('Changes saved')
      setOverrideModal(null)
      setOverrideJustification('')
      setOverrideReason('BENEFIT_OUTWEIGHS_RISK')
      fetchAlerts()
    } catch {
      showToast('Override failed. Please try again.', 'error')
      toast.error('Something went wrong. Please try again.')
    } finally {
      setOverrideLoading(false)
    }
  }

  // Severity stats
  const counts = alerts.reduce<Record<string, number>>((acc, a) => {
    acc[a.severity] = (acc[a.severity] ?? 0) + 1
    return acc
  }, {})

  const newCount = alerts.filter(a => a.status === 'new').length

  return (
    <div className="p-6 space-y-5">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="flex items-center gap-2 text-2xl font-bold text-white">
            <AlertTriangle size={24} className="text-red-500" />
            DDI Alerts
          </h2>
          <p className="text-gray-400 text-sm mt-1">
            Drug-drug interaction alerts across all patients
            {alerts.length > 0 && (
              <span className="ml-2 text-gray-600">— {alerts.length} total</span>
            )}
          </p>
        </div>
        {selected.size > 0 && (
          <button
            onClick={bulkAcknowledge}
            aria-label={`Acknowledge ${selected.size} selected alerts`}
            className="bg-yellow-700 hover:bg-yellow-600 text-white px-4 py-2 rounded-lg text-sm font-medium transition-colors duration-150 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:ring-offset-1"
          >
            Acknowledge ({selected.size})
          </button>
        )}
      </div>

      {/* Severity stats bar */}
      {alerts.length > 0 && (
        <div className="flex flex-wrap gap-3">
          {newCount > 0 && (
            <StatChip
              label="Pending Review"
              count={newCount}
              color="bg-red-900/60 text-red-300 border-red-800"
            />
          )}
          {['contraindicated', 'major', 'moderate', 'minor'].map((sev) =>
            counts[sev] ? (
              <StatChip
                key={sev}
                label={sev.charAt(0).toUpperCase() + sev.slice(1)}
                count={counts[sev]}
                color={
                  sev === 'contraindicated' ? 'bg-red-950/50 text-red-400 border-red-900' :
                  sev === 'major'           ? 'bg-orange-950/50 text-orange-400 border-orange-900' :
                  sev === 'moderate'        ? 'bg-yellow-950/50 text-yellow-400 border-yellow-900' :
                                             'bg-blue-950/50 text-blue-400 border-blue-900'
                }
                onClick={() => setFilterSeverity(filterSeverity === sev ? '' : sev)}
                active={filterSeverity === sev}
              />
            ) : null
          )}
        </div>
      )}

      {/* Filters */}
      <div className="flex gap-3 items-center">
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
        <select
          value={filterStatus}
          onChange={(e) => setFilterStatus(e.target.value)}
          className="bg-gray-900 border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-200 focus:outline-none focus:border-blue-600"
        >
          <option value="">All Statuses</option>
          <option value="new">New</option>
          <option value="acknowledged">Acknowledged</option>
          <option value="reviewed">Reviewed</option>
          <option value="overridden">Overridden</option>
          <option value="resolved">Resolved</option>
        </select>
        {(filterSeverity || filterStatus) && (
          <button
            onClick={() => { setFilterSeverity(''); setFilterStatus('') }}
            className="text-gray-500 hover:text-gray-300 text-xs underline"
          >
            Clear filters
          </button>
        )}
      </div>

      {/* Table */}
      <div className="bg-gray-900 rounded-xl border border-gray-800 overflow-hidden">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-gray-800 text-gray-500 text-xs uppercase tracking-wide">
              <th className="w-8 px-4 py-3">
                <input
                  type="checkbox"
                  className="rounded"
                  onChange={(e) => {
                    if (e.target.checked) setSelected(new Set(alerts.filter(a => a.status === 'new').map(a => a.id)))
                    else setSelected(new Set())
                  }}
                />
              </th>
              <th className="text-left px-4 py-3">Severity</th>
              <th className="text-left px-4 py-3">Drug Interaction</th>
              <th className="text-left px-4 py-3">Patient</th>
              <th className="text-left px-4 py-3">Status</th>
              <th className="text-left px-4 py-3">Date</th>
              <th className="text-left px-4 py-3">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-800">
            {loading ? (
              <tr><td colSpan={7} className="px-4 py-10 text-center text-gray-600">Loading alerts...</td></tr>
            ) : alerts.length === 0 ? (
              <tr>
                <td colSpan={7} className="px-4 py-12 text-center">
                  <p className="text-gray-500 mb-1">No alerts found</p>
                  <p className="text-gray-600 text-xs">Go to the Dashboard and click "Load Demo Data" to generate sample alerts.</p>
                </td>
              </tr>
            ) : (
              alerts.map((alert) => (
                <tr
                  key={alert.id}
                  className={`hover:bg-gray-800/40 transition-colors ${SEVERITY_BG[alert.severity] ?? ''}`}
                  style={{ borderLeft: `3px solid ${SEVERITY_BORDER[alert.severity] ?? '#374151'}` }}
                >
                  <td className="px-4 py-3">
                    {alert.status === 'new' && (
                      <input
                        type="checkbox"
                        checked={selected.has(alert.id)}
                        onChange={() => toggleSelect(alert.id)}
                        className="rounded"
                      />
                    )}
                  </td>
                  <td className="px-4 py-3">
                    <SeverityBadge severity={alert.severity} />
                  </td>
                  <td className="px-4 py-3">
                    <div className="text-gray-100 font-medium">{alert.drug_a_name}</div>
                    <div className="text-gray-500 text-xs mt-0.5">+ {alert.drug_b_name}</div>
                  </td>
                  <td className="px-4 py-3">
                    <button
                      onClick={() => navigate(`/patients/${alert.patient_id}`)}
                      className="flex items-center gap-1.5 text-gray-200 hover:text-white text-sm font-medium underline decoration-gray-600 hover:decoration-gray-400 text-left"
                    >
                      <Eye size={14} className="shrink-0" />
                      {alert.patient_name ?? 'View patient'}
                    </button>
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge status={alert.status} />
                  </td>
                  <td className="px-4 py-3 text-gray-500 text-xs whitespace-nowrap">
                    {new Date(alert.created_at).toLocaleDateString('en-US', {
                      month: 'short', day: 'numeric', year: 'numeric'
                    })}
                  </td>
                  <td className="px-4 py-3">
                    <AlertActions
                      alert={alert}
                      onRefresh={fetchAlerts}
                      onOverride={() => setOverrideModal({
                        alertId: alert.id,
                        drugA: alert.drug_a_name,
                        drugB: alert.drug_b_name,
                      })}
                    />
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {/* Override modal */}
      {overrideModal && (
        <div className="fixed inset-0 bg-black/70 flex items-center justify-center z-50 p-4">
          <div className="bg-gray-900 border border-gray-700 rounded-xl shadow-2xl w-full max-w-lg">
            <div className="px-6 py-4 border-b border-gray-800">
              <h3 className="text-white font-semibold">Override Alert</h3>
              <p className="text-gray-400 text-sm mt-1">
                {overrideModal.drugA} + {overrideModal.drugB}
              </p>
            </div>
            <div className="px-6 py-5 space-y-4">
              <div>
                <label className="block text-xs text-gray-400 mb-1.5 uppercase tracking-wide">Reason Code</label>
                <select
                  value={overrideReason}
                  onChange={(e) => setOverrideReason(e.target.value)}
                  className="w-full bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-200 focus:outline-none focus:border-blue-600"
                >
                  {OVERRIDE_REASONS.map((r) => (
                    <option key={r.value} value={r.value}>{r.label}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs text-gray-400 mb-1.5 uppercase tracking-wide">
                  Clinical Justification <span className="text-red-400">*</span>
                </label>
                <textarea
                  rows={4}
                  value={overrideJustification}
                  onChange={(e) => setOverrideJustification(e.target.value)}
                  placeholder="Document the clinical rationale for overriding this interaction alert..."
                  className="w-full bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-200 focus:outline-none focus:border-blue-600 resize-none"
                />
              </div>
            </div>
            <div className="px-6 py-4 border-t border-gray-800 flex justify-end gap-3">
              <button
                onClick={() => { setOverrideModal(null); setOverrideJustification('') }}
                className="px-4 py-2 text-sm text-gray-400 hover:text-gray-200 transition-colors duration-150 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:ring-offset-1 rounded-lg"
              >
                Cancel
              </button>
              <button
                onClick={submitOverride}
                disabled={overrideLoading || !overrideJustification.trim()}
                className="px-5 py-2 bg-amber-700 hover:bg-amber-600 disabled:opacity-50 text-white text-sm font-medium rounded-lg transition-colors duration-150 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:ring-offset-1"
              >
                {overrideLoading ? 'Saving...' : 'Confirm Override'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

function StatChip({
  label, count, color, onClick, active,
}: {
  label: string
  count: number
  color: string
  onClick?: () => void
  active?: boolean
}) {
  return (
    <button
      onClick={onClick}
      className={`flex items-center gap-2 px-3 py-1.5 rounded-full border text-xs font-medium transition-colors ${color} ${active ? 'ring-2 ring-offset-1 ring-offset-gray-950 ring-current' : ''}`}
    >
      <span className="font-bold text-sm">{count}</span>
      {label}
    </button>
  )
}

function AlertActions({
  alert, onRefresh, onOverride,
}: {
  alert: Alert
  onRefresh: () => void
  onOverride: () => void
}) {
  const { showToast } = useToast()

  if (alert.status === 'resolved' || alert.status === 'overridden') {
    return <span className="text-gray-700 text-xs">—</span>
  }

  return (
    <div className="flex items-center gap-2 flex-wrap">
      {alert.status === 'new' && (
        <ActionBtn
          label="Ack"
          color="text-yellow-400 hover:text-yellow-300"
          onClick={async () => {
            await api.post(`/alerts/${alert.id}/acknowledge`)
            showToast('Alert acknowledged — logged', 'success')
            toast.success('Changes saved')
            onRefresh()
          }}
        />
      )}
      {(alert.status === 'new' || alert.status === 'acknowledged') && (
        <ActionBtn
          label="Override"
          color="text-purple-400 hover:text-purple-300"
          onClick={onOverride}
        />
      )}
      <ActionBtn
        label="Resolve"
        color="text-green-400 hover:text-green-300"
        onClick={async () => {
          await api.post(`/alerts/${alert.id}/resolve`)
          showToast('Alert resolved', 'success')
          toast.success('Record deleted')
          onRefresh()
        }}
      />
    </div>
  )
}

function ActionBtn({ label, color, onClick }: { label: string; color: string; onClick: () => void }) {
  return (
    <button onClick={onClick} className={`${color} text-xs font-medium transition-colors duration-150 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:ring-offset-1 rounded px-1`}>
      {label}
    </button>
  )
}
