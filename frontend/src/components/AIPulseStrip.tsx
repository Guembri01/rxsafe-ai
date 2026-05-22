import { Sparkles, Mic, Brain, ShieldCheck } from 'lucide-react'

interface PulseStat {
  icon: 'sparkle' | 'mic' | 'brain' | 'shield'
  label: string
  value: string | number
}

const iconMap = {
  sparkle: Sparkles,
  mic: Mic,
  brain: Brain,
  shield: ShieldCheck,
}

/**
 * AIPulseStrip — narrow horizontal banner that reinforces the AI narrative
 * across pages without taking real estate from the data tables/charts.
 */
export default function AIPulseStrip({ stats }: { stats: PulseStat[] }) {
  return (
    <div className="relative rounded-2xl border border-ai-500/30 bg-gradient-ai-soft px-5 py-3 overflow-hidden">
      <div className="pointer-events-none absolute -top-10 -right-10 h-32 w-32 rounded-full bg-ai-500/20 blur-3xl" />
      <div className="pointer-events-none absolute -bottom-10 -left-10 h-32 w-32 rounded-full bg-cyan-500/15 blur-3xl" />
      <div className="relative flex flex-wrap items-center gap-x-8 gap-y-2">
        <div className="flex items-center gap-2">
          <span className="relative flex h-2.5 w-2.5">
            <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-ai-400 opacity-60" />
            <span className="relative inline-flex h-2.5 w-2.5 rounded-full bg-ai-400" />
          </span>
          <span className="text-xs font-semibold uppercase tracking-wider text-ai-200">
            AI&nbsp;Pulse
          </span>
        </div>
        {stats.map((s, i) => {
          const Icon = iconMap[s.icon]
          return (
            <div key={i} className="flex items-center gap-2 text-sm">
              <Icon size={14} className="text-ai-300" aria-hidden="true" />
              <span className="text-gray-400">{s.label}</span>
              <span className="text-white font-semibold tabular-nums">{s.value}</span>
            </div>
          )
        })}
      </div>
    </div>
  )
}
