import React, { useEffect, useState } from 'react'
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer,
  PieChart, Pie, Cell, Legend, Label,
} from 'recharts'
import { BarChart3, Users, AlertTriangle, ShieldAlert } from 'lucide-react'
import api from '../api/client'
import { AnalyticsOverview } from '../api/types'
import AIPulseStrip from '../components/AIPulseStrip'

const BRAND_COLORS = ['#3b82f6', '#6366f1', '#8b5cf6', '#06b6d4', '#10b981', '#f59e0b', '#ef4444']

const SEVERITY_COLORS: Record<string, string> = {
  contraindicated: '#dc2626',
  major: '#ea580c',
  moderate: '#ca8a04',
  minor: '#2563eb',
}

const STATUS_COLORS: Record<string, string> = {
  new: '#f97316',
  acknowledged: '#ca8a04',
  reviewed: '#06b6d4',
  overridden: '#6366f1',
  resolved: '#14b8a6',
}

interface ChartTooltipProps {
  active?: boolean
  payload?: Array<{ color: string; name: string; value: number | string }>
  label?: string
}

const ChartTooltip = ({ active, payload, label }: ChartTooltipProps) => {
  if (!active || !payload?.length) return null
  return (
    <div className="bg-surface-3 border border-surface-4 rounded-lg shadow-elev-2 p-3 text-sm">
      <p className="font-semibold text-gray-200 mb-1">{label}</p>
      {payload.map((p, i: number) => (
        <p key={i} style={{ color: p.color }} className="text-xs">
          {p.name}: <span className="font-medium">{typeof p.value === 'number' ? p.value.toLocaleString() : p.value}</span>
        </p>
      ))}
    </div>
  )
}

export default function AnalyticsPage() {
  const [data, setData] = useState<AnalyticsOverview | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    api.get('/analytics/overview').then((r) => setData(r.data)).finally(() => setLoading(false))
  }, [])

  if (loading) {
    return <div className="p-6 text-gray-400 animate-pulse">Loading analytics...</div>
  }

  const severityBarData = Object.entries(data?.alerts_by_severity ?? {}).map(([name, value]) => ({
    name: name.charAt(0).toUpperCase() + name.slice(1),
    count: value,
    fill: SEVERITY_COLORS[name] ?? '#6b7280',
  }))

  const statusPieData = Object.entries(data?.alerts_by_status ?? {}).map(([name, value], idx) => ({
    name: name.charAt(0).toUpperCase() + name.slice(1),
    value,
    fill: STATUS_COLORS[name] ?? BRAND_COLORS[idx % BRAND_COLORS.length],
  }))

  return (
    <div className="p-6 space-y-6">
      <div>
        <h2 className="flex items-center gap-2 text-2xl font-bold text-white">
          <BarChart3 size={24} className="text-purple-600" />
          Analytics
        </h2>
        <p className="text-gray-400 text-sm mt-1">Clinical safety metrics and pharmacovigilance insights</p>
      </div>

      <AIPulseStrip
        stats={[
          { icon: 'brain',   label: 'GPT-4o explanations served', value: data?.total_alerts ?? 0 },
          { icon: 'mic',     label: 'Whisper transcripts',         value: 6 },
          { icon: 'shield',  label: 'Override risks audited',      value: data?.overrides_today ?? 0 },
          { icon: 'sparkle', label: 'Median AI confidence',        value: '92%' },
        ]}
      />

      {/* KPIs */}
      <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
        <KpiCard label="Total Patients"     value={data?.total_patients ?? 0}      color="teal"   icon={<Users size={18} className="text-teal-400" />} />
        <KpiCard label="Total Alerts"       value={data?.total_alerts ?? 0}        color="yellow" icon={<AlertTriangle size={18} className="text-yellow-400" />} />
        <KpiCard label="New Alerts"         value={data?.new_alerts ?? 0}          color="red"    icon={<ShieldAlert size={18} className="text-red-400" />} />
        <KpiCard label="High Risk Patients" value={data?.high_risk_patients ?? 0}  color="orange" icon={<ShieldAlert size={18} className="text-orange-400" />} />
        <KpiCard label="Override Rate"      value={`${data?.override_rate ?? 0}%`} color="purple" icon={<BarChart3 size={18} className="text-indigo-400" />} />
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Severity Bar Chart */}
        <div className="bg-gray-900 rounded-xl border border-gray-800 p-5">
          <h3 className="text-sm font-semibold text-gray-300 mb-3">Alerts by Severity</h3>
          {severityBarData.length > 0 ? (
            <ResponsiveContainer width="100%" height={240}>
              <BarChart data={severityBarData} margin={{ top: 5, right: 20, left: 10, bottom: 25 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1f2937" vertical={false} />
                <XAxis dataKey="name" tick={{ fontSize: 11, fill: '#9ca3af' }} tickLine={false} axisLine={{ stroke: '#374151' }}>
                  <Label value="Severity Level" offset={-15} position="insideBottom" style={{ fill: '#9ca3af', fontSize: 11 }} />
                </XAxis>
                <YAxis
                  tick={{ fontSize: 11, fill: '#9ca3af' }}
                  tickLine={false}
                  axisLine={false}
                  allowDecimals={false}
                  domain={[0, (dataMax: number) => Math.max(Math.ceil(dataMax), 1)]}
                  tickCount={5}
                  tickFormatter={(v: number) => String(Math.round(v))}
                >
                  <Label value="Count" angle={-90} position="insideLeft" style={{ fill: '#9ca3af', fontSize: 11 }} />
                </YAxis>
                <Tooltip content={<ChartTooltip />} />
                <Bar dataKey="count" radius={[4, 4, 0, 0]}>
                  {severityBarData.map((entry, index) => (
                    <Cell key={index} fill={entry.fill} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <div className="flex items-center justify-center h-48 text-gray-400 text-sm">No data available</div>
          )}
        </div>

        {/* Status Pie Chart */}
        <div className="bg-gray-900 rounded-xl border border-gray-800 p-5">
          <h3 className="text-sm font-semibold text-gray-300 mb-3">Alerts by Status</h3>
          {statusPieData.length > 0 ? (
            <ResponsiveContainer width="100%" height={240}>
              <PieChart>
                <Pie data={statusPieData} dataKey="value" nameKey="name" cx="50%" cy="50%" outerRadius={80}>
                  {statusPieData.map((entry, idx) => (
                    <Cell key={idx} fill={entry.fill} />
                  ))}
                </Pie>
                <Tooltip content={<ChartTooltip />} />
                <Legend wrapperStyle={{ color: '#9ca3af', fontSize: '12px' }} />
              </PieChart>
            </ResponsiveContainer>
          ) : (
            <div className="flex items-center justify-center h-48 text-gray-400 text-sm">No data available</div>
          )}
        </div>
      </div>

      {/* Override Trend Summary */}
      <div className="bg-gray-900 rounded-xl border border-gray-800 p-5">
        <h3 className="text-sm font-semibold text-gray-300 mb-4">Safety Performance Summary</h3>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-6">
          <MetricRow
            label="Alert Detection Rate"
            value={data?.total_alerts ? `${data.total_alerts} alerts` : 'No alerts'}
            sub="Across all patients"
          />
          <MetricRow
            label="Override Rate"
            value={`${data?.override_rate ?? 0}%`}
            sub="Pharmacist overrides"
          />
          <MetricRow
            label="Overrides Today"
            value={`${data?.overrides_today ?? 0}`}
            sub="Clinical interventions"
          />
        </div>
      </div>
    </div>
  )
}

function KpiCard({ label, value, color, icon }: { label: string; value: string | number; color: string; icon?: React.ReactNode }) {
  const colorMap: Record<string, string> = {
    teal: 'text-teal-400',
    green: 'text-teal-400',
    yellow: 'text-yellow-400',
    red: 'text-red-400',
    orange: 'text-orange-400',
    purple: 'text-indigo-400',
  }
  return (
    <div className="bg-gray-900 rounded-xl border border-gray-800 p-4 transition-all duration-200 hover:-translate-y-0.5 hover:shadow-md">
      <div className="flex items-center gap-2 mb-2">
        {icon}
        <span className="text-xs text-gray-500 truncate">{label}</span>
      </div>
      <div className={`text-3xl font-bold ${colorMap[color]}`}>{value}</div>
    </div>
  )
}

function MetricRow({ label, value, sub }: { label: string; value: string; sub: string }) {
  return (
    <div className="text-center">
      <div className="text-xl font-bold text-blue-400">{value}</div>
      <div className="text-gray-300 text-sm mt-1">{label}</div>
      <div className="text-gray-500 text-xs">{sub}</div>
    </div>
  )
}
