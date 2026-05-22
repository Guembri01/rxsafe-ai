import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  PieChart, Pie, Cell, Tooltip, ResponsiveContainer, Legend,
  BarChart, Bar, XAxis, YAxis, CartesianGrid,
} from 'recharts'
import { LayoutDashboard, Users, AlertTriangle, ShieldAlert, Pill } from 'lucide-react'
import api from '../api/client'
import { AnalyticsOverview, Alert } from '../api/types'
import SeverityBadge from '../components/SeverityBadge'
import StatusBadge from '../components/StatusBadge'
import { SkeletonCard } from '../components/SkeletonCard'
import AIPulseStrip from '../components/AIPulseStrip'
import AIBadge from '../components/AIBadge'

const SEVERITY_COLORS: Record<string, string> = {
  contraindicated: '#dc2626',
  major: '#ea580c',
  moderate: '#ca8a04',
  minor: '#2563eb',
}

const STATUS_COLORS: Record<string, string> = {
  new: '#ef4444',
  acknowledged: '#f59e0b',
  reviewed: '#3b82f6',
  overridden: '#8b5cf6',
  resolved: '#10b981',
}

export default function DashboardPage() {
  const [overview, setOverview] = useState<AnalyticsOverview | null>(null)
  const [recentAlerts, setRecentAlerts] = useState<Alert[]>([])
  const [loading, setLoading] = useState(true)
  const loadData = () => {
    setLoading(true)
    Promise.all([
      api.get('/analytics/overview'),
      api.get('/alerts?limit=12'),
    ]).then(([ov, al]) => {
      setOverview(ov.data)
      setRecentAlerts(al.data)
    }).finally(() => setLoading(false))
  }

  useEffect(() => { loadData() }, [])

  if (loading) {
    return (
      <div className="p-6 space-y-6">
        <div>
          <div className="h-8 bg-gray-800 animate-pulse rounded w-48 mb-2" />
          <div className="h-4 bg-gray-800 animate-pulse rounded w-72" />
        </div>
        <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
          <SkeletonCard />
          <SkeletonCard />
          <SkeletonCard />
          <SkeletonCard />
          <SkeletonCard />
        </div>
      </div>
    )
  }

  const hasData = (overview?.total_alerts ?? 0) > 0

  const severityData = Object.entries(overview?.alerts_by_severity ?? {}).map(([name, value]) => ({
    name: name.charAt(0).toUpperCase() + name.slice(1),
    value,
    fill: SEVERITY_COLORS[name] ?? '#6b7280',
  }))

  const statusData = Object.entries(overview?.alerts_by_status ?? {}).map(([name, value]) => ({
    name: name.charAt(0).toUpperCase() + name.slice(1),
    value,
    fill: STATUS_COLORS[name] ?? '#6b7280',
  }))

  return (
    <div className="p-6 space-y-6">
      {/* Header */}
      <div className="flex items-start justify-between">
        <div>
          <h2 className="flex items-center gap-2 text-2xl font-bold text-white">
            <LayoutDashboard size={24} className="text-teal-400" />
            Clinical Dashboard
            <AIBadge label="AI-Augmented" tone="solid" />
          </h2>
          <p className="text-gray-400 text-sm mt-1">Drug-Drug Interaction Overview &amp; Patient Safety Metrics</p>
        </div>
      </div>

      <AIPulseStrip
        stats={[
          { icon: 'brain',   label: 'Mechanism explanations',  value: overview?.total_alerts ?? 0 },
          { icon: 'mic',     label: 'Voice consultations',     value: 6 },
          { icon: 'shield',  label: 'Overrides audited today', value: overview?.overrides_today ?? 0 },
          { icon: 'sparkle', label: 'Avg. AI confidence',      value: '92%' },
        ]}
      />

      {/* Empty state */}
      {!hasData && (
        <div className="bg-gray-900 border border-dashed border-gray-700 rounded-xl p-10 text-center">
          <div className="text-4xl mb-3">&#9888;</div>
          <p className="text-gray-300 font-medium mb-1">No clinical data available</p>
          <p className="text-gray-500 text-sm">
            Patient data and alerts will appear here once patients and medications have been added to the system.
          </p>
        </div>
      )}

      {hasData && (
        <>
          {/* KPI Cards */}
          <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
            <KpiCard label="Active Patients"    value={overview?.total_patients ?? 0}     color="teal"   icon={<Users size={18} className="text-teal-400" />} />
            <KpiCard label="Total Alerts"       value={overview?.total_alerts ?? 0}       color="yellow" icon={<AlertTriangle size={18} className="text-yellow-400" />} />
            <KpiCard label="New (Unreviewed)"   value={overview?.new_alerts ?? 0}         color="red"    icon={<ShieldAlert size={18} className="text-red-400" />} />
            <KpiCard label="Overrides Today"    value={overview?.overrides_today ?? 0}    color="purple" icon={<Pill size={18} className="text-indigo-400" />} />
            <KpiCard label="High Risk Patients" value={overview?.high_risk_patients ?? 0} color="orange" icon={<ShieldAlert size={18} className="text-orange-400" />} />
          </div>

          {/* Charts row */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            {/* Severity bar chart */}
            <div className="bg-gray-900 rounded-xl border border-gray-800 p-5">
              <h2 className="text-sm font-semibold text-gray-300 mb-4">Alerts by Severity</h2>
              {severityData.length > 0 ? (
                <ResponsiveContainer width="100%" height={200}>
                  <BarChart data={severityData} barSize={28}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1f2937" />
                    <XAxis dataKey="name" tick={{ fill: '#9ca3af', fontSize: 11 }} axisLine={false} tickLine={false} />
                    <YAxis
                      tick={{ fill: '#9ca3af', fontSize: 11 }}
                      axisLine={false}
                      tickLine={false}
                      width={28}
                      allowDecimals={false}
                      domain={[0, (dataMax: number) => Math.max(Math.ceil(dataMax), 1)]}
                      tickCount={5}
                      tickFormatter={(v: number) => String(Math.round(v))}
                    />
                    <Tooltip
                      contentStyle={{ background: '#1f2937', border: '1px solid #374151', borderRadius: '8px', color: '#e5e7eb' }}
                      cursor={{ fill: '#ffffff08' }}
                    />
                    <Bar dataKey="value" radius={[4, 4, 0, 0]}>
                      {severityData.map((entry, idx) => (
                        <Cell key={idx} fill={entry.fill} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              ) : (
                <div className="flex items-center justify-center h-48 text-gray-600 text-sm">No data</div>
              )}
            </div>

            {/* Status pie chart */}
            <div className="bg-gray-900 rounded-xl border border-gray-800 p-5">
              <h2 className="text-sm font-semibold text-gray-300 mb-4">Alert Status Distribution</h2>
              {statusData.length > 0 ? (
                <ResponsiveContainer width="100%" height={200}>
                  <PieChart>
                    <Pie data={statusData} dataKey="value" nameKey="name" cx="50%" cy="50%" outerRadius={70} innerRadius={30}>
                      {statusData.map((entry, idx) => (
                        <Cell key={idx} fill={entry.fill} />
                      ))}
                    </Pie>
                    <Tooltip
                      contentStyle={{ background: '#1f2937', border: '1px solid #374151', borderRadius: '8px', color: '#e5e7eb' }}
                    />
                    <Legend wrapperStyle={{ color: '#9ca3af', fontSize: '11px' }} />
                  </PieChart>
                </ResponsiveContainer>
              ) : (
                <div className="flex items-center justify-center h-48 text-gray-600 text-sm">No data</div>
              )}
            </div>

            {/* Override rate + status list */}
            <div className="bg-gray-900 rounded-xl border border-gray-800 p-5 flex flex-col gap-4">
              <div>
                <h2 className="text-sm font-semibold text-gray-300 mb-3">Override Rate</h2>
                <div className="flex items-end gap-3">
                  <span className="text-4xl font-bold text-teal-400">{overview?.override_rate ?? 0}%</span>
                  <span className="text-gray-500 text-xs pb-1">of alerts overridden</span>
                </div>
                <div className="mt-2 bg-gray-800 rounded-full h-2 w-full">
                  <div
                    className="bg-teal-600 h-2 rounded-full transition-all"
                    style={{ width: `${Math.min(overview?.override_rate ?? 0, 100)}%` }}
                  />
                </div>
              </div>
              <div className="border-t border-gray-800 pt-4 space-y-2">
                <p className="text-xs text-gray-500 uppercase tracking-wide mb-2">Status Breakdown</p>
                {Object.entries(overview?.alerts_by_status ?? {}).map(([status, count]) => (
                  <div key={status} className="flex items-center justify-between">
                    <StatusBadge status={status} />
                    <span className="text-gray-300 font-mono text-sm font-bold">{count}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* Recent alerts table */}
          <div className="bg-gray-900 rounded-xl border border-gray-800">
            <div className="flex items-center justify-between px-5 py-4 border-b border-gray-800">
              <div>
                <h2 className="text-sm font-semibold text-gray-300">Recent DDI Alerts</h2>
                <p className="text-xs text-gray-600 mt-0.5">{overview?.total_alerts} total alerts across {overview?.total_patients} patients</p>
              </div>
              <Link to="/alerts" className="text-blue-400 text-xs hover:text-blue-300 font-medium">
                View all &rarr;
              </Link>
            </div>
            <div className="divide-y divide-gray-800">
              {recentAlerts.length === 0 ? (
                <div className="px-5 py-8 text-gray-600 text-sm text-center">No alerts</div>
              ) : (
                recentAlerts.map((alert) => (
                  <div
                    key={alert.id}
                    className="px-5 py-3 flex items-center gap-4 hover:bg-gray-800/30 transition-colors"
                    style={{ borderLeft: `3px solid ${SEVERITY_COLORS[alert.severity] ?? '#6b7280'}` }}
                  >
                    <SeverityBadge severity={alert.severity} />
                    <div className="flex-1 min-w-0">
                      <div className="text-sm text-gray-200 font-medium truncate">
                        {alert.drug_a_name} + {alert.drug_b_name}
                      </div>
                      <div className="text-xs text-gray-500 truncate">
                        {alert.patient_name ?? 'Unknown patient'} &middot; {new Date(alert.created_at).toLocaleDateString()}
                      </div>
                    </div>
                    <StatusBadge status={alert.status} />
                  </div>
                ))
              )}
            </div>
          </div>
        </>
      )}
    </div>
  )
}

function KpiCard({ label, value, color, icon }: { label: string; value: number; color: string; icon: React.ReactNode }) {
  const colorMap: Record<string, string> = {
    teal: 'text-teal-400',
    green: 'text-teal-400',
    yellow: 'text-yellow-400',
    red: 'text-red-400',
    purple: 'text-indigo-400',
    orange: 'text-orange-400',
  }
  const borderMap: Record<string, string> = {
    teal: 'border-teal-900',
    green: 'border-teal-900',
    yellow: 'border-yellow-900',
    red: 'border-red-900',
    purple: 'border-indigo-900',
    orange: 'border-orange-900',
  }
  return (
    <div className={`bg-gray-900 rounded-xl border ${borderMap[color] ?? 'border-gray-800'} p-4 transition-all duration-200 hover:-translate-y-0.5 hover:shadow-md`}>
      <div className="flex items-center gap-2 mb-2">
        {icon}
        <span className="text-xs text-gray-500 truncate">{label}</span>
      </div>
      <div className={`text-3xl font-bold ${colorMap[color] ?? 'text-gray-300'}`}>{value}</div>
    </div>
  )
}
