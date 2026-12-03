import { useLayoutEffect, useRef, useState, type ReactNode } from 'react'
import { createPortal } from 'react-dom'
import { Check, X } from 'lucide-react'
import type { ColumnInfo, NodeInfo } from '../types'

interface TooltipProps {
  x: number
  y: number
  children: ReactNode
}

export function Tooltip({ x, y, children }: TooltipProps) {
  const ref = useRef<HTMLDivElement>(null)
  const [position, setPosition] = useState({ left: x + 16, top: y + 16 })

  useLayoutEffect(() => {
    const element = ref.current
    if (!element) return
    const rect = element.getBoundingClientRect()
    let left = x + 16
    let top = y + 16
    if (left + rect.width > window.innerWidth - 12) left = x - rect.width - 16
    if (top + rect.height > window.innerHeight - 12) top = y - rect.height - 16
    setPosition({ left: Math.max(12, left), top: Math.max(12, top) })
  }, [x, y, children])

  return createPortal(
    <div
      ref={ref}
      style={{ position: 'fixed', left: position.left, top: position.top, zIndex: 60 }}
      className="pointer-events-none w-[320px] rounded-lg border border-[#2A354D] bg-[#151B2B] p-3 shadow-2xl shadow-black/60"
    >
      {children}
    </div>,
    document.body,
  )
}

const TEST_LABEL: Record<string, string> = {
  not_null: 'not_null',
  unique: 'unique',
  accepted_values: 'accepted_values',
  relationships: 'relationships',
}

export function ColumnTooltip({ column }: { column: ColumnInfo }) {
  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-center gap-2">
        <span className="font-mono text-[12px] font-semibold text-[#38BDF8]">{column.name}</span>
        {column.data_type && (
          <span className="rounded border border-[#2A354D] bg-[#0B0F19] px-1.5 py-0.5 font-mono text-[10px] text-[#94A3B8]">
            {column.data_type}
          </span>
        )}
      </div>

      {column.description && (
        <p className="text-[11px] leading-relaxed text-[#CBD5E1]">{column.description}</p>
      )}

      {column.tests.length > 0 && (
        <div className="flex flex-wrap gap-1">
          {column.tests.map((test, index) => (
            <span
              key={`${test.name}-${index}`}
              className={[
                'inline-flex items-center gap-1 rounded border px-1.5 py-0.5 font-mono text-[10px]',
                test.status === 'passed'
                  ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-300'
                  : test.status === 'failed'
                    ? 'border-rose-500/40 bg-rose-500/10 text-rose-300'
                    : 'border-[#2A354D] bg-[#0B0F19] text-[#94A3B8]',
              ].join(' ')}
            >
              {test.status === 'passed' ? (
                <Check size={10} />
              ) : test.status === 'failed' ? (
                <X size={10} />
              ) : (
                <span className="text-[9px]">?</span>
              )}
              {TEST_LABEL[test.name] ?? test.name}
            </span>
          ))}
        </div>
      )}

      {column.upstream.length > 0 && (
        <div className="flex flex-col gap-1 border-t border-[#2A354D] pt-2">
          <span className="text-[10px] uppercase tracking-wide text-[#64748B]">Sumber</span>
          {column.upstream.map((upstream, index) => (
            <span key={`${upstream.node_id}-${upstream.column}-${index}`} className="font-mono text-[11px] text-[#94A3B8]">
              {upstream.node_name}.{upstream.column}
            </span>
          ))}
        </div>
      )}
    </div>
  )
}

export function HeaderTooltip({ node }: { node: NodeInfo }) {
  return (
    <div className="flex flex-col gap-2">
      <div className="font-mono text-[11px] text-[#38BDF8]">{node.relation ?? node.name}</div>
      {node.description && (
        <p className="text-[11px] leading-relaxed text-[#CBD5E1]">{node.description}</p>
      )}
      <div className="flex flex-col gap-1 border-t border-[#2A354D] pt-2 text-[11px] text-[#94A3B8]">
        <span>Tipe resource: {node.resource_type}</span>
        {node.materialized && <span>Materialisasi: {node.materialized}</span>}
        {node.path && <span>File: {node.path}</span>}
        {node.tests.total > 0 && (
          <span>
            dbt tests: {node.tests.passed} lulus / {node.tests.failed} gagal / {node.tests.total} total
          </span>
        )}
      </div>
      {node.tags.length > 0 && (
        <div className="flex flex-wrap gap-1">
          {node.tags.map((tag) => (
            <span key={tag} className="rounded bg-[#0B0F19] px-1.5 py-0.5 font-mono text-[10px] text-[#94A3B8]">
              #{tag}
            </span>
          ))}
        </div>
      )}
    </div>
  )
}
