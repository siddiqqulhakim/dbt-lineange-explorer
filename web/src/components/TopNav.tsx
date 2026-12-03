import { useEffect, useRef, useState } from 'react'
import {
  ChevronDown,
  FolderOpen,
  GitBranch,
  RefreshCw,
  Search,
  Table2,
} from 'lucide-react'
import type { Stats } from '../types'

interface TopNavProps {
  projectName: string
  stats: Stats | null
  depth: number
  zoomPercent: number
  onDepthChange: (depth: number) => void
  onOpenSwitcher: () => void
  onRefresh: () => void
  onOpenSearch: () => void
  loading: boolean
}

export function TopNav({
  projectName,
  stats,
  depth,
  zoomPercent,
  onDepthChange,
  onOpenSwitcher,
  onRefresh,
  onOpenSearch,
  loading,
}: TopNavProps) {
  const [switcherOpen, setSwitcherOpen] = useState(false)
  const switcherRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const handleClick = (event: MouseEvent) => {
      if (switcherRef.current && !switcherRef.current.contains(event.target as Node)) {
        setSwitcherOpen(false)
      }
    }
    document.addEventListener('mousedown', handleClick)
    return () => document.removeEventListener('mousedown', handleClick)
  }, [])

  return (
    <header className="fixed inset-x-0 top-0 z-30 flex h-14 items-center gap-4 border-b border-[#1E293B] bg-[#0B0F19]/95 px-4 backdrop-blur">
      <div className="flex items-center gap-2">
        <div className="flex h-8 w-8 items-center justify-center rounded-md border border-[#2A354D] bg-[#151B2B]">
          <GitBranch size={16} className="text-[#38BDF8]" />
        </div>
        <span className="text-[14px] font-semibold tracking-tight text-[#F1F5F9]">
          dbt Lineage Explorer
        </span>
      </div>

      <div className="relative" ref={switcherRef}>
        <button
          type="button"
          onClick={() => setSwitcherOpen((open) => !open)}
          className="flex h-8 items-center gap-2 rounded-md border border-[#2A354D] bg-[#151B2B] px-2.5 text-[12px] text-[#CBD5E1] hover:border-[#38BDF8]/60"
        >
          <FolderOpen size={14} className="text-[#94A3B8]" />
          <span className="max-w-[180px] truncate font-mono">{projectName}</span>
          <ChevronDown size={13} className="text-[#64748B]" />
        </button>

        {switcherOpen && (
          <div className="absolute left-0 top-10 w-72 rounded-lg border border-[#2A354D] bg-[#151B2B] p-1 shadow-2xl shadow-black/60">
            <button
              type="button"
              onClick={() => {
                setSwitcherOpen(false)
                onOpenSwitcher()
              }}
              className="flex w-full items-center gap-2 rounded-md px-2.5 py-2 text-left text-[12px] text-[#CBD5E1] hover:bg-[#1E293B]"
            >
              <FolderOpen size={13} />
              Ganti / muat proyek lain
            </button>
            <button
              type="button"
              onClick={() => {
                setSwitcherOpen(false)
                onRefresh()
              }}
              className="flex w-full items-center gap-2 rounded-md px-2.5 py-2 text-left text-[12px] text-[#CBD5E1] hover:bg-[#1E293B]"
            >
              <RefreshCw size={13} className={loading ? 'animate-spin' : ''} />
              Muat ulang manifest (Refresh)
            </button>
            {stats && (
              <div className="mt-1 border-t border-[#1E293B] px-2.5 py-2 text-[11px] leading-relaxed text-[#64748B]">
                <div>{stats.models} model, {stats.sources} source</div>
                <div>{stats.columns} kolom, {stats.column_edges} edge kolom</div>
              </div>
            )}
          </div>
        )}
      </div>

      <div className="flex flex-1 justify-center">
        <button
          type="button"
          onClick={onOpenSearch}
          className="flex h-8 w-full max-w-md items-center gap-2 rounded-md border border-[#2A354D] bg-[#151B2B] px-3 text-left text-[12px] text-[#64748B] hover:border-[#38BDF8]/50"
        >
          <Search size={13} />
          <span className="flex-1">Cari tabel, kolom, atau metadata...</span>
          <kbd className="rounded border border-[#2A354D] bg-[#0B0F19] px-1.5 py-0.5 font-mono text-[10px] text-[#64748B]">
            Ctrl K
          </kbd>
        </button>
      </div>

      <div className="flex items-center gap-3">
        <label className="flex items-center gap-2 text-[11px] text-[#94A3B8]">
          <Table2 size={13} />
          <select
            value={depth}
            onChange={(event) => onDepthChange(Number(event.target.value))}
            className="h-8 rounded-md border border-[#2A354D] bg-[#151B2B] px-2 text-[12px] text-[#CBD5E1] outline-none focus:border-[#38BDF8]"
          >
            <option value={0}>Semua depth</option>
            <option value={1}>Depth +1</option>
            <option value={2}>Depth +2</option>
          </select>
        </label>

        <div className="w-14 text-right font-mono text-[11px] text-[#94A3B8]">{zoomPercent}%</div>
      </div>
    </header>
  )
}
