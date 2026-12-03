import { createContext, useContext } from 'react'
import type { NodeInfo } from './types'

export interface ColumnRef {
  nodeId: string
  column: string
}

export interface LineageContextValue {
  hoveredColumn: ColumnRef | null
  pinnedColumn: ColumnRef | null
  expanded: Set<string>
  toggleExpanded: (nodeId: string) => void
  setHoveredColumn: (value: ColumnRef | null) => void
  setPinnedColumn: (value: ColumnRef | null) => void
  onNodeSelect: (nodeId: string) => void
  selectedNodeId: string | null
}

export const LineageContext = createContext<LineageContextValue>({
  hoveredColumn: null,
  pinnedColumn: null,
  expanded: new Set<string>(),
  toggleExpanded: () => undefined,
  setHoveredColumn: () => undefined,
  setPinnedColumn: () => undefined,
  onNodeSelect: () => undefined,
  selectedNodeId: null,
})

export function useLineage(): LineageContextValue {
  return useContext(LineageContext)
}

export interface ColumnChain {
  nodeIds: Set<string>
  edgeIds: Set<string>
}

const key = (nodeId: string, column: string) => `${nodeId}::${column.toLowerCase()}`

/** Trace the upstream and downstream chain of one column. */
export function computeColumnChain(
  columnEdges: { id: string; source: string; target: string; source_column: string | null; target_column: string | null }[],
  focus: ColumnRef | null,
): ColumnChain {
  const chain: ColumnChain = { nodeIds: new Set<string>(), edgeIds: new Set<string>() }
  if (!focus) return chain

  const upstream = new Map<string, { edgeId: string; nodeId: string; column: string }[]>()
  const downstream = new Map<string, { edgeId: string; nodeId: string; column: string }[]>()

  columnEdges.forEach((edge) => {
    if (!edge.source_column || !edge.target_column) return
    const targetKey = key(edge.target, edge.target_column)
    const sourceKey = key(edge.source, edge.source_column)
    const list = upstream.get(targetKey) ?? []
    list.push({ edgeId: edge.id, nodeId: edge.source, column: edge.source_column })
    upstream.set(targetKey, list)

    const downList = downstream.get(sourceKey) ?? []
    downList.push({ edgeId: edge.id, nodeId: edge.target, column: edge.target_column })
    downstream.set(sourceKey, downList)
  })

  const visited = new Set<string>()
  const queue: { nodeId: string; column: string }[] = [
    { nodeId: focus.nodeId, column: focus.column },
  ]

  while (queue.length > 0) {
    const current = queue.shift()!
    const currentKey = key(current.nodeId, current.column)
    if (visited.has(currentKey)) continue
    visited.add(currentKey)

    chain.nodeIds.add(current.nodeId)

    const parents = upstream.get(currentKey) ?? []
    parents.forEach((parent) => {
      chain.edgeIds.add(parent.edgeId)
      chain.nodeIds.add(parent.nodeId)
      queue.push({ nodeId: parent.nodeId, column: parent.column })
    })

    const children = downstream.get(currentKey) ?? []
    children.forEach((child) => {
      chain.edgeIds.add(child.edgeId)
      chain.nodeIds.add(child.nodeId)
      queue.push({ nodeId: child.nodeId, column: child.column })
    })
  }

  return chain
}

/** Hop distance of every node from the roots (nodes without upstream). */
export function computeDepths(
  nodes: NodeInfo[],
  edges: { source: string; target: string }[],
): Map<string, number> {
  const neighbours = new Map<string, Set<string>>()
  const known = new Set(nodes.map((node) => node.id))
  nodes.forEach((node) => neighbours.set(node.id, new Set<string>()))

  edges.forEach((edge) => {
    if (!known.has(edge.source) || !known.has(edge.target)) return
    neighbours.get(edge.source)?.add(edge.target)
    neighbours.get(edge.target)?.add(edge.source)
  })

  const roots = nodes.filter((node) => node.parents.length === 0).map((node) => node.id)
  const depths = new Map<string, number>()
  const queue: string[] = roots.length > 0 ? [...roots] : nodes.slice(0, 1).map((node) => node.id)
  queue.forEach((root) => depths.set(root, 0))

  while (queue.length > 0) {
    const current = queue.shift()!
    const currentDepth = depths.get(current) ?? 0
    neighbours.get(current)?.forEach((next) => {
      if (depths.has(next)) return
      depths.set(next, currentDepth + 1)
      queue.push(next)
    })
  }

  nodes.forEach((node) => {
    if (!depths.has(node.id)) depths.set(node.id, 0)
  })
  return depths
}
