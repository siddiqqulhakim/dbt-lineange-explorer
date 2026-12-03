import { memo, useRef, useState, type MouseEvent, type ReactNode } from 'react'
import { Handle, Position, type NodeProps } from '@xyflow/react'
import { CheckCircle2, Table2 } from 'lucide-react'
import { useLineage } from '../lineageContext'
import { MAX_VISIBLE_COLUMNS } from '../layout'
import type { NodeInfo } from '../types'
import { ColumnTooltip, HeaderTooltip, Tooltip } from './Tooltip'

export interface TableNodeData extends Record<string, unknown> {
  node: NodeInfo
  dimmed: boolean
}

const RESOURCE_STYLE: Record<string, string> = {
  source: 'border-slate-500/40 bg-slate-500/10 text-slate-300',
  model: 'border-[#38BDF8]/40 bg-[#38BDF8]/10 text-[#38BDF8]',
  seed: 'border-emerald-500/40 bg-emerald-500/10 text-emerald-300',
  snapshot: 'border-amber-500/40 bg-amber-500/10 text-amber-300',
}

interface TooltipState {
  x: number
  y: number
  content: ReactNode
}

function TableNodeComponent({ data }: NodeProps) {
  const { node, dimmed } = data as TableNodeData
  const lineage = useLineage()
  const [tooltip, setTooltip] = useState<TooltipState | null>(null)
  const timer = useRef<number | undefined>(undefined)

  const expanded = lineage.expanded.has(node.id)
  const shown = expanded ? node.columns : node.columns.slice(0, MAX_VISIBLE_COLUMNS)
  const hidden = node.columns.length - shown.length
  const allTestsPassed = node.tests.total > 0 && node.tests.failed === 0 && node.tests.passed === node.tests.total

  const showTooltip = (event: MouseEvent, content: ReactNode) => {
    window.clearTimeout(timer.current)
    timer.current = window.setTimeout(() => {
      setTooltip({ x: event.clientX, y: event.clientY, content })
    }, 150)
  }

  const hideTooltip = () => {
    window.clearTimeout(timer.current)
    setTooltip(null)
  }

  return (
    <div
      className={[
        'w-[280px] rounded-[10px] border border-[#2A354D] bg-[#151B2B] shadow-xl shadow-black/40 transition-opacity',
        dimmed ? 'opacity-25' : 'opacity-100',
      ].join(' ')}
    >
      <div
        className="flex cursor-pointer items-center gap-2 rounded-t-[10px] border-b border-[#2A354D] px-3 py-2"
        onMouseEnter={(event) => showTooltip(event, <HeaderTooltip node={node} />)}
        onMouseLeave={hideTooltip}
        onClick={() => lineage.onNodeSelect(node.id)}
      >
        <Handle type="target" position={Position.Left} id="table" />
        <Table2 size={14} className="shrink-0 text-[#64748B]" />
        <span
          className={[
            'shrink-0 rounded border px-1.5 py-0.5 font-mono text-[9px] uppercase tracking-wide',
            RESOURCE_STYLE[node.resource_type] ?? RESOURCE_STYLE.model,
          ].join(' ')}
        >
          {node.resource_type}
        </span>
        <span className="truncate font-mono text-[12px] font-semibold text-[#F1F5F9]" title={node.name}>
          {node.name}
        </span>
        {allTestsPassed && <CheckCircle2 size={13} className="ml-auto shrink-0 text-emerald-400" />}
        <Handle type="source" position={Position.Right} id="table" />
      </div>

      <div>
        {shown.map((column) => (
          <div
            key={column.name}
            className="relative flex h-8 cursor-pointer items-center justify-between gap-2 px-3 hover:bg-[#1E293B]"
            onMouseEnter={(event) => {
              lineage.setHoveredColumn({ nodeId: node.id, column: column.name })
              showTooltip(event, <ColumnTooltip column={column} />)
            }}
            onMouseLeave={() => {
              lineage.setHoveredColumn(null)
              hideTooltip()
            }}
            onClick={() => {
              lineage.setPinnedColumn({ nodeId: node.id, column: column.name })
              lineage.setHoveredColumn(null)
            }}
          >
            <Handle type="target" position={Position.Left} id={`c:${column.name}`} />
            <span className="truncate font-mono text-[11px] text-[#F1F5F9]" title={column.name}>
              {column.name}
            </span>
            <span className="shrink-0 font-mono text-[10px] text-[#94A3B8]">
              {column.data_type ?? ''}
            </span>
            <Handle type="source" position={Position.Right} id={`c:${column.name}`} />
          </div>
        ))}
      </div>

      {hidden > 0 && (
        <button
          type="button"
          className="w-full rounded-b-[10px] border-t border-[#1E293B] px-3 py-1.5 text-left text-[11px] text-[#38BDF8] hover:bg-[#1E293B]"
          onClick={() => lineage.toggleExpanded(node.id)}
        >
          {expanded
            ? 'Tampilkan lebih sedikit kolom'
            : `Tampilkan ${hidden} kolom lainnya`}
        </button>
      )}

      {tooltip && <Tooltip x={tooltip.x} y={tooltip.y}>{tooltip.content}</Tooltip>}
    </div>
  )
}

export const TableNode = memo(TableNodeComponent)
