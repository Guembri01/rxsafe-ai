import { Sparkles } from 'lucide-react'

interface AIBadgeProps {
  label?: string
  confidence?: number          // 0-100
  size?: 'sm' | 'md'
  tone?: 'solid' | 'soft'
}

/**
 * AIBadge — visual marker that signals AI-generated or AI-assisted content.
 * Renders the gradient ✨ chip used across the product to make AI value obvious.
 */
export default function AIBadge({
  label = 'AI',
  confidence,
  size = 'sm',
  tone = 'soft',
}: AIBadgeProps) {
  const pad = size === 'sm' ? 'px-2 py-0.5 text-[10px]' : 'px-2.5 py-1 text-xs'
  const iconSize = size === 'sm' ? 10 : 12

  const base =
    tone === 'solid'
      ? 'bg-gradient-ai text-white shadow-glow-ai'
      : 'bg-gradient-ai-soft text-ai-300 border border-ai-500/40'

  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full font-semibold tracking-wide ${pad} ${base}`}
      aria-label={confidence !== undefined ? `AI generated, confidence ${confidence}%` : 'AI generated'}
    >
      <Sparkles size={iconSize} className="text-ai-200" aria-hidden="true" />
      {label}
      {confidence !== undefined && (
        <span className="text-ai-200/80 font-mono">· {confidence}%</span>
      )}
    </span>
  )
}
