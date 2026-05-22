export type Severity = 'contraindicated' | 'major' | 'moderate' | 'minor'

const severityConfig: Record<Severity, { label: string; className: string }> = {
  contraindicated: { label: 'CONTRAINDICATED', className: 'bg-red-900 text-red-100 border border-red-700' },
  major: { label: 'MAJOR', className: 'bg-orange-900/60 text-orange-300 border border-orange-700' },
  moderate: { label: 'MODERATE', className: 'bg-yellow-900/60 text-yellow-300 border border-yellow-700' },
  minor: { label: 'MINOR', className: 'bg-blue-900/60 text-blue-300 border border-blue-700' },
}

export default function SeverityBadge({ severity }: { severity: string }) {
  const cfg = severityConfig[severity as Severity] ?? { label: severity, className: 'bg-gray-700 text-gray-300' }
  return (
    <span className={`inline-flex px-2 py-0.5 rounded text-xs font-bold ${cfg.className}`}>
      {cfg.label}
    </span>
  )
}
