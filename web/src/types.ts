export type TestStatus = 'passed' | 'failed' | 'unknown'

export interface ColumnTest {
  name: string
  type: string
  status: TestStatus
  args: Record<string, unknown>
}

export interface UpstreamRef {
  node_id: string
  node_name: string
  column: string
}

export interface ColumnInfo {
  name: string
  data_type: string | null
  description: string | null
  tags: string[]
  tests: ColumnTest[]
  upstream: UpstreamRef[]
  inferred: boolean
}

export interface TestSummary {
  total: number
  passed: number
  failed: number
  unknown: number
}

export type ResourceType = 'model' | 'source' | 'seed' | 'snapshot'

export interface NodeInfo {
  id: string
  name: string
  resource_type: ResourceType
  database: string | null
  schema: string | null
  alias: string | null
  relation: string | null
  description: string | null
  materialized: string | null
  path: string | null
  tags: string[]
  columns: ColumnInfo[]
  tests: TestSummary
  parents: string[]
  children: string[]
  has_compiled_code: boolean
  column_count: number
}

export interface EdgeInfo {
  id: string
  source: string
  target: string
  kind: 'table' | 'column'
  source_column: string | null
  target_column: string | null
}

export interface ProjectInfo {
  name: string
  dialect: string
  dbt_version: string | null
  source: 'files' | 'path' | 'sample'
  root_path: string | null
  has_catalog: boolean
  has_run_results: boolean
  has_project_yml: boolean
}

export interface Stats {
  nodes: number
  models: number
  sources: number
  seeds: number
  snapshots: number
  columns: number
  table_edges: number
  column_edges: number
  tests: number
}

export interface ParseResponse {
  project: ProjectInfo
  nodes: NodeInfo[]
  edges: EdgeInfo[]
  column_edges: EdgeInfo[]
  stats: Stats
  warnings: string[]
  cached: boolean
}

export interface RecentProject {
  label: string
  path: string | null
  dialect: string
  source: 'files' | 'path' | 'sample'
  loadedAt: number
}
