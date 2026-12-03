import type { ParseResponse } from './types'

const BASE = '/api'

async function readError(response: Response): Promise<string> {
  try {
    const body = await response.json()
    if (typeof body?.detail === 'string') return body.detail
    if (Array.isArray(body?.detail)) {
      return body.detail.map((item: { msg?: string }) => item.msg ?? '').join('; ')
    }
    return `Permintaan gagal (${response.status})`
  } catch {
    return `Permintaan gagal (${response.status})`
  }
}

export async function parsePath(path: string, dialect: string): Promise<ParseResponse> {
  const response = await fetch(`${BASE}/parse-path`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ path, dialect }),
  })
  if (!response.ok) throw new Error(await readError(response))
  return response.json()
}

export interface UploadBundle {
  manifest: File | null
  catalog: File | null
  project: File | null
  runResults: File | null
}

export async function parseFiles(bundle: UploadBundle, dialect: string): Promise<ParseResponse> {
  const form = new FormData()
  if (bundle.manifest) form.append('manifest', bundle.manifest)
  if (bundle.catalog) form.append('catalog', bundle.catalog)
  if (bundle.project) form.append('dbt_project', bundle.project)
  if (bundle.runResults) form.append('run_results', bundle.runResults)
  form.append('dialect', dialect)

  const response = await fetch(`${BASE}/parse-files`, { method: 'POST', body: form })
  if (!response.ok) throw new Error(await readError(response))
  return response.json()
}

export async function loadSampleProject(dialect: string): Promise<ParseResponse> {
  const response = await fetch(`${BASE}/sample-project?dialect=${encodeURIComponent(dialect)}`)
  if (!response.ok) throw new Error(await readError(response))
  return response.json()
}

export async function fetchDialects(): Promise<{ id: string; label: string }[]> {
  const response = await fetch(`${BASE}/dialects`)
  if (!response.ok) throw new Error(await readError(response))
  return response.json()
}
