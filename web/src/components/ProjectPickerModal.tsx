import { useMemo, useRef, useState } from 'react'
import {
  Check,
  CircleAlert,
  FolderOpen,
  History,
  Loader2,
  PlayCircle,
  Upload,
  X,
} from 'lucide-react'
import { loadSampleProject, parseFiles, parsePath } from '../api'
import type { ParseResponse, RecentProject } from '../types'

interface ProjectPickerModalProps {
  open: boolean
  onClose: () => void
  onLoaded: (response: ParseResponse, recent: RecentProject, reload: () => Promise<void>) => void
  dialects: { id: string; label: string }[]
  recents: RecentProject[]
}

interface FoundFiles {
  manifest: File | null
  catalog: File | null
  project: File | null
  runResults: File | null
  rootName: string
}

const EMPTY_FILES: FoundFiles = {
  manifest: null,
  catalog: null,
  project: null,
  runResults: null,
  rootName: '',
}

function pick(files: FileList | null): FoundFiles {
  const result: FoundFiles = { ...EMPTY_FILES }
  if (!files) return result
  const list = Array.from(files)
  result.rootName = list[0]?.webkitRelativePath?.split('/')[0] ?? 'proyek'
  list.forEach((file) => {
    const path = (file as File & { webkitRelativePath?: string }).webkitRelativePath ?? file.name
    const normalized = path.replace(/\\/g, '/')
    const lower = normalized.toLowerCase()
    if (lower.endsWith('target/manifest.json')) result.manifest = file
    else if (lower.endsWith('target/catalog.json')) result.catalog = file
    else if (lower.endsWith('target/run_results.json')) result.runResults = file
    else if (lower.endsWith('dbt_project.yml')) result.project = file
  })
  return result
}

export function ProjectPickerModal({
  open,
  onClose,
  onLoaded,
  dialects,
  recents,
}: ProjectPickerModalProps) {
  const [dialect, setDialect] = useState('snowflake')
  const [path, setPath] = useState('')
  const [files, setFiles] = useState<FoundFiles>(EMPTY_FILES)
  const [busy, setBusy] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const inputRef = useRef<HTMLInputElement>(null)

  const checklist = useMemo(
    () => [
      { label: 'dbt_project.yml', found: Boolean(files.project) },
      { label: 'manifest.json', found: Boolean(files.manifest) },
      { label: 'catalog.json', found: Boolean(files.catalog), optional: true },
      { label: 'run_results.json', found: Boolean(files.runResults), optional: true },
    ],
    [files],
  )

  if (!open) return null

  const handleFiles = (event: React.ChangeEvent<HTMLInputElement>) => {
    setError(null)
    setFiles(pick(event.target.files))
  }

  const handleUpload = async (): Promise<void> => {
    if (!files.manifest) {
      setError('manifest.json tidak ditemukan. Pastikan folder berisi target/manifest.json (jalankan `dbt compile`).')
      return
    }
    setBusy('Mengunggah dan mem-parsing...')
    setError(null)
    try {
      const response = await parseFiles(
        {
          manifest: files.manifest,
          catalog: files.catalog,
          project: files.project,
          runResults: files.runResults,
        },
        dialect,
      )
      onLoaded(
        response,
        {
          label: files.rootName || 'Proyek (upload)',
          path: null,
          dialect,
          source: 'files',
          loadedAt: Date.now(),
        },
        handleUpload,
      )
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(null)
    }
  }

  const handlePath = async (): Promise<void> => {
    if (!path.trim()) {
      setError('Isi path folder proyek dbt terlebih dahulu.')
      return
    }
    setBusy('Membaca folder...')
    setError(null)
    try {
      const response = await parsePath(path.trim(), dialect)
      onLoaded(
        response,
        {
          label: response.project.name,
          path: path.trim(),
          dialect,
          source: 'path',
          loadedAt: Date.now(),
        },
        handlePath,
      )
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(null)
    }
  }

  const handleSample = async (): Promise<void> => {
    setBusy('Memuat proyek demo...')
    setError(null)
    try {
      const response = await loadSampleProject(dialect)
      onLoaded(
        response,
        {
          label: 'Proyek Demo (e-commerce)',
          path: null,
          dialect,
          source: 'sample',
          loadedAt: Date.now(),
        },
        handleSample,
      )
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(null)
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-black/70 p-6 backdrop-blur-sm">
      <div className="mt-12 w-full max-w-3xl rounded-xl border border-[#2A354D] bg-[#151B2B] shadow-2xl shadow-black/60">
        <div className="flex items-center justify-between border-b border-[#1E293B] px-5 py-4">
          <div>
            <h1 className="text-[15px] font-semibold text-[#F1F5F9]">Pilih proyek dbt</h1>
            <p className="mt-0.5 text-[12px] text-[#94A3B8]">
              Muat folder proyek dbt untuk melihat lineage tabel dan kolomnya.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-md p-1.5 text-[#64748B] hover:bg-[#1E293B] hover:text-[#CBD5E1]"
            aria-label="Tutup"
          >
            <X size={16} />
          </button>
        </div>

        <div className="flex flex-col gap-5 px-5 py-5">
          <div className="flex flex-wrap items-end gap-3 rounded-lg border border-[#1E293B] bg-[#0B0F19] px-4 py-3">
            <label className="flex flex-col gap-1">
              <span className="text-[11px] uppercase tracking-wide text-[#64748B]">SQL Dialect</span>
              <select
                value={dialect}
                onChange={(event) => setDialect(event.target.value)}
                className="h-8 rounded-md border border-[#2A354D] bg-[#151B2B] px-2 text-[12px] text-[#CBD5E1] outline-none focus:border-[#38BDF8]"
              >
                {dialects.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.label}
                  </option>
                ))}
              </select>
            </label>
            <p className="flex-1 text-[11px] leading-relaxed text-[#64748B]">
              Dialect dipakai saat SQL di-parse untuk menelusuri lineage kolom. Manifest dbt 1.9 menyimpan SQL
              dalam bentuk Snowflake, jadi pilih Snowflake untuk hasil paling akurat.
            </p>
          </div>

          <section className="flex flex-col gap-3">
            <h2 className="flex items-center gap-2 text-[13px] font-semibold text-[#CBD5E1]">
              <Upload size={14} className="text-[#38BDF8]" /> 1. Pilih Folder Proyek dbt
            </h2>
            <input
              ref={inputRef}
              type="file"
              webkitdirectory=""
              directory=""
              className="hidden"
              onChange={handleFiles}
            />
            <button
              type="button"
              onClick={() => inputRef.current?.click()}
              className="flex items-center justify-center gap-2 rounded-lg border border-dashed border-[#2A354D] bg-[#0B0F19] px-4 py-6 text-[13px] text-[#CBD5E1] transition-colors hover:border-[#38BDF8]/70 hover:text-[#38BDF8]"
            >
              <FolderOpen size={16} />
              Select dbt Project Folder
            </button>
            <p className="text-[11px] leading-relaxed text-[#64748B]">
              Hanya 4 file yang diambil dari folder yang dipilih (dbt_project.yml, target/manifest.json,
              target/catalog.json, target/run_results.json). Folder berat seperti .venv atau dbt_packages tidak
              pernah dikirim ke server.
            </p>

            {files.rootName && (
              <div className="rounded-lg border border-[#1E293B] bg-[#0B0F19] p-3">
                <div className="mb-2 font-mono text-[11px] text-[#94A3B8]">Folder: {files.rootName}</div>
                <ul className="flex flex-col gap-1">
                  {checklist.map((item) => (
                    <li key={item.label} className="flex items-center gap-2 text-[11px]">
                      {item.found ? (
                        <Check size={12} className="text-emerald-400" />
                      ) : (
                        <CircleAlert size={12} className={item.optional ? 'text-[#475569]' : 'text-amber-400'} />
                      )}
                      <span className={item.found ? 'text-[#CBD5E1]' : 'text-[#64748B]'}>
                        {item.label} {item.found ? 'ditemukan' : item.optional ? 'tidak ada (opsional)' : 'tidak ditemukan'}
                      </span>
                    </li>
                  ))}
                </ul>
                <button
                  type="button"
                  onClick={handleUpload}
                  disabled={busy !== null}
                  className="mt-3 flex w-full items-center justify-center gap-2 rounded-md bg-[#38BDF8] px-3 py-2 text-[12px] font-semibold text-[#0B0F19] disabled:opacity-50"
                >
                  {busy ? <Loader2 size={14} className="animate-spin" /> : <Upload size={14} />}
                  Muat Proyek dari Folder
                </button>
              </div>
            )}
          </section>

          <section className="flex flex-col gap-3">
            <h2 className="flex items-center gap-2 text-[13px] font-semibold text-[#CBD5E1]">
              <FolderOpen size={14} className="text-[#38BDF8]" /> 2. Local Folder Path
            </h2>
            <div className="flex flex-col gap-2 sm:flex-row">
              <input
                type="text"
                value={path}
                onChange={(event) => setPath(event.target.value)}
                placeholder="C:\work\my-dbt-project  (atau folder target/)"
                className="h-9 flex-1 rounded-md border border-[#2A354D] bg-[#0B0F19] px-3 font-mono text-[12px] text-[#CBD5E1] outline-none placeholder:text-[#475569] focus:border-[#38BDF8]"
              />
              <button
                type="button"
                onClick={handlePath}
                disabled={busy !== null}
                className="flex h-9 items-center justify-center gap-2 rounded-md bg-[#38BDF8] px-4 text-[12px] font-semibold text-[#0B0F19] disabled:opacity-50"
              >
                {busy ? <Loader2 size={14} className="animate-spin" /> : null}
                Load Project
              </button>
            </div>
          </section>

          <section className="flex flex-col gap-3">
            <h2 className="flex items-center gap-2 text-[13px] font-semibold text-[#CBD5E1]">
              <History size={14} className="text-[#38BDF8]" /> 3. Proyek Terakhir & Demo
            </h2>
            {recents.length > 0 && (
              <ul className="flex flex-col gap-1">
                {recents.map((recent) => (
                  <li key={`${recent.label}-${recent.loadedAt}`}>
                    <button
                      type="button"
                      onClick={() => {
                        if (recent.source === 'sample') {
                          void handleSample()
                        } else if (recent.source === 'path' && recent.path) {
                          setPath(recent.path)
                          setDialect(recent.dialect)
                          void handlePath()
                        }
                      }}
                      className="flex w-full items-center gap-2 rounded-md border border-[#1E293B] bg-[#0B0F19] px-3 py-2 text-left text-[12px] text-[#CBD5E1] hover:border-[#38BDF8]/50"
                    >
                      <FolderOpen size={13} className="text-[#64748B]" />
                      <span className="truncate font-mono">{recent.label}</span>
                      <span className="ml-auto text-[10px] text-[#64748B]">
                        {recent.source === 'sample' ? 'demo' : recent.path ?? recent.source}
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
            <button
              type="button"
              onClick={handleSample}
              disabled={busy !== null}
              className="flex items-center justify-center gap-2 rounded-md border border-[#2A354D] bg-[#0B0F19] px-4 py-2.5 text-[12px] text-[#CBD5E1] hover:border-[#38BDF8]/60 hover:text-[#38BDF8] disabled:opacity-50"
            >
              <PlayCircle size={14} />
              Load Demo Project
            </button>
          </section>

          {busy && (
            <div className="flex items-center gap-2 rounded-md border border-[#2A354D] bg-[#0B0F19] px-3 py-2 text-[12px] text-[#94A3B8]">
              <Loader2 size={13} className="animate-spin" />
              {busy}
            </div>
          )}

          {error && (
            <div className="flex items-start gap-2 rounded-md border border-rose-500/40 bg-rose-500/10 px-3 py-2 text-[12px] text-rose-200">
              <CircleAlert size={14} className="mt-0.5 shrink-0" />
              <span>{error}</span>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
