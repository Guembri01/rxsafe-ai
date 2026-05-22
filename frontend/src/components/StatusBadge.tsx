// NEW uses orange to distinguish from CONTRAINDICATED severity (red)
// RESOLVED uses teal-green reserved for safe/positive clinical states
// OVERRIDDEN uses indigo for its own distinct identity
// REVIEWED uses cyan (informational)
const statusConfig: Record<string, string> = {
  new: 'bg-orange-900/50 text-orange-300 border border-orange-600',
  acknowledged: 'bg-yellow-900/50 text-yellow-300 border border-yellow-700',
  reviewed: 'bg-cyan-900/50 text-cyan-300 border border-cyan-700',
  overridden: 'bg-indigo-900/50 text-indigo-300 border border-indigo-700',
  resolved: 'bg-teal-900/50 text-teal-300 border border-teal-700',
}

export default function StatusBadge({ status }: { status: string }) {
  const cls = statusConfig[status] ?? 'bg-gray-700 text-gray-300'
  return (
    <span className={`inline-flex px-2 py-0.5 rounded text-xs font-medium ${cls}`}>
      {status.toUpperCase()}
    </span>
  )
}
