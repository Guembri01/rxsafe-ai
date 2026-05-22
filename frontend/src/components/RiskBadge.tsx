const riskConfig: Record<string, { label: string; className: string }> = {
  low: { label: 'LOW RISK', className: 'bg-green-900/60 text-green-300 border border-green-700' },
  moderate: { label: 'MODERATE RISK', className: 'bg-yellow-900/60 text-yellow-300 border border-yellow-700' },
  high: { label: 'HIGH RISK', className: 'bg-orange-900/60 text-orange-300 border border-orange-700' },
  critical: { label: 'CRITICAL RISK', className: 'bg-red-900/60 text-red-300 border border-red-700' },
}

export default function RiskBadge({ band }: { band: string }) {
  const cfg = riskConfig[band] ?? { label: band, className: 'bg-gray-700 text-gray-300' }
  return (
    <span className={`inline-flex px-3 py-1 rounded-full text-sm font-bold ${cfg.className}`}>
      {cfg.label}
    </span>
  )
}
