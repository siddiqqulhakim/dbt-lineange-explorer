import dagre from '@dagrejs/dagre'
import type { EdgeInfo, NodeInfo } from './types'

export const NODE_WIDTH = 280
export const HEADER_HEIGHT = 40
export const ROW_HEIGHT = 32
export const MAX_VISIBLE_COLUMNS = 10

export function visibleColumnCount(node: NodeInfo, expanded: boolean): number {
  if (expanded) return node.columns.length
  return Math.min(node.columns.length, MAX_VISIBLE_COLUMNS)
}

export function nodeHeight(node: NodeInfo, expanded: boolean): number {
  const rows = visibleColumnCount(node, expanded)
  const extra = expanded && node.columns.length > MAX_VISIBLE_COLUMNS ? 28 : 0
  return HEADER_HEIGHT + rows * ROW_HEIGHT + extra + 8
}

export interface Position {
  x: number
  y: number
}

export interface Bounds {
  minX: number
  minY: number
  maxX: number
  maxY: number
  width: number
  height: number
}

/** Bounding box of the laid out graph, used to compute the initial viewport. */
export function graphBounds(
  nodes: NodeInfo[],
  expanded: Set<string>,
  positions: Map<string, Position>,
): Bounds {
  let minX = Infinity
  let minY = Infinity
  let maxX = -Infinity
  let maxY = -Infinity
  nodes.forEach((node) => {
    const position = positions.get(node.id)
    if (!position) return
    const height = nodeHeight(node, expanded.has(node.id))
    minX = Math.min(minX, position.x)
    minY = Math.min(minY, position.y)
    maxX = Math.max(maxX, position.x + NODE_WIDTH)
    maxY = Math.max(maxY, position.y + height)
  })
  if (!Number.isFinite(minX)) {
    return { minX: 0, minY: 0, maxX: 0, maxY: 0, width: 0, height: 0 }
  }
  return { minX, minY, maxX, maxY, width: maxX - minX, height: maxY - minY }
}

export function layoutGraph(
  nodes: NodeInfo[],
  edges: EdgeInfo[],
  expanded: Set<string>,
): Map<string, Position> {
  const graph = new dagre.graphlib.Graph()
  graph.setDefaultEdgeLabel(() => ({}))
  graph.setGraph({ rankdir: 'LR', nodesep: 48, ranksep: 150, marginx: 40, marginy: 40 })

  const known = new Set(nodes.map((node) => node.id))
  nodes.forEach((node) => {
    graph.setNode(node.id, { width: NODE_WIDTH, height: nodeHeight(node, expanded.has(node.id)) })
  })
  edges.forEach((edge) => {
    if (known.has(edge.source) && known.has(edge.target)) {
      graph.setEdge(edge.source, edge.target)
    }
  })

  dagre.layout(graph)

  const positions = new Map<string, Position>()
  nodes.forEach((node) => {
    const placed = graph.node(node.id)
    if (!placed) return
    positions.set(node.id, {
      x: placed.x - NODE_WIDTH / 2,
      y: placed.y - placed.height / 2,
    })
  })
  return positions
}
