import { useEffect, useMemo, useRef, useState } from 'react'
import { CircleAlert, Search, Table2 } from 'lucide-react'
import type { NodeInfo } from '../types'

interface SearchPaletteProps {
  open: boolean
  nodes: NodeInfo[]
  onClose: () => void
  onSelectNode: (nodeId: string) => void
  onSelectColumn: (nodeId: string, column: string) => void
}

export function SearchPalette({ open, nodes, onClose, onSelectNode, onSelectColumn }: SearchPaletteProps) {
  const [query, setQuery] = useState('')
  const inputRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    if (open) {
      setQuery('')
      window.setTimeout(() => inputRef.current?.focus(), 30)
    }
  }, [open])

  const results = useMemo(() => {
    const term = query.trim().toLowerCase()
    const tableHits: NodeInfo[] = []
    const columnHits: { node: NodeInfo; column: string }[] = []
    if (!term) return { tableHits, columnHits }

    nodes.forEach((node) => {
      if (
        node.name.toLowerCase().includes(term) ||
        (node.relation ?? '').toLowerCase().includes(term) ||
        (node.description ?? '').toLowerCase().includes(term)
      ) {
        tableHits.push(node)
      }
      node.columns.forEach((column) => {
        if (
          column.name.toLowerCase().includes(term) ||
          (column.description ?? '').toLowerCase().includes(term) ||
          (column.data_type ?? '').toLowerCase().includes(term)
        ) {
          columnHits.push({ node, column: column.name })
        }
      })
    })

    return { tableHits: tableHits.slice(0, 12), columnHits: columnHits.slice(0, 24) }
  }, [query, nodes])

  if (!open) return null

  const empty = query.trim().length > 0 && results.tableHits.length === 0 && results.columnHits.length === 0

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center bg-black/70 p-6 backdrop-blur-sm">
      <div className="mt-24 w-full max-w-2xl overflow-hidden rounded-xl border border-[#2A354D] bg-[#151B2B] shadow-2xl shadow-black/60">
        <div className="flex items-center gap-2 border-b border-[#1E293B] px-4 py-3">
          <Search size={15} className="text-[#64748B]" />
          <input
            ref={inputRef}
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === 'Escape') onClose()
            }}
            placeholder="Cari tabel, kolom, atau metadata..."
            className="flex-1 bg-transparent text-[13px] text-[#F1F5F9] outline-none placeholder:text-[#475569]"
          />
          <kbd className="rounded border border-[#2A354D] bg-[#0B0F19] px-1.5 py-0.5 font-mono text-[10px] text-[#64748B]">
            Esc
          </kbd>
        </div>

        <div className="max-h-[55vh] overflow-y-auto p-2">
          {empty && (
            <div className="flex items-center gap-2 px-3 py-6 text-[12px] text-[#64748B]">
              <CircleAlert size={14} />
              Tidak ada tabel atau kolom yang cocok dengan &quot;{query}&quot;.
            </div>
          )}

          {results.tableHits.length > 0 && (
            <div className="mb-2">
              <div className="px-3 py-1 text-[10px] uppercase tracking-wide text-[#64748B]">Tabel</div>
              {results.tableHits.map((node) => (
                <button
                  key={node.id}
                  type="button"
                  onClick={() => {
                    onSelectNode(node.id)
                    onClose()
                  }}
                  className="flex w-full items-center gap-2 rounded-md px-3 py-2 text-left hover:bg-[#1E293B]"
                >
                  <Table2 size={13} className="text-[#38BDF8]" />
                  <span className="font-mono text-[12px] text-[#F1F5F9]">{node.name}</span>
                  <span className="font-mono text-[10px] text-[#64748B]">{node.relation}</span>
                  <span className="ml-auto text-[10px] text-[#64748B]">{node.resource_type}</span>
                </button>
              ))}
            </div>
          )}

          {results.columnHits.length > 0 && (
            <div>
              <div className="px-3 py-1 text-[10px] uppercase tracking-wide text-[#64748B]">Kolom</div>
              {results.columnHits.map(({ node, column }) => (
                <button
                  key={`${node.id}-${column}`}
                  type="button"
                  onClick={() => {
                    onSelectColumn(node.id, column)
                    onClose()
                  }}
                  className="flex w-full items-center gap-2 rounded-md px-3 py-1.5 text-left hover:bg-[#1E293B]"
                >
                  <span className="w-2" />
                  <span className="font-mono text-[11px] text-[#38BDF8]">{column}</span>
                  <span className="font-mono text-[11px] text-[#64748B]">dari {node.name}</span>
                </button>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
