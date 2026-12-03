import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import {
  Background,
  BackgroundVariant,
  MiniMap,
  ReactFlow,
  ReactFlowProvider,
  useNodesState,
  useReactFlow,
  useViewport,
  type Edge,
  type Node,
  type NodeTypes,
} from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import { LayoutGrid, Maximize2, Minus, Plus } from 'lucide-react'

import { fetchDialects } from './api'
import { computeColumnChain, computeDepths, LineageContext, type ColumnRef } from './lineageContext'
import { graphBounds, layoutGraph, NODE_WIDTH, nodeHeight, type Position } from './layout'
import { ProjectPickerModal } from './components/ProjectPickerModal'
import { SearchPalette } from './components/SearchPalette'
import { TableNode, type TableNodeData } from './components/TableNode'
import { TopNav } from './components/TopNav'
import type { ParseResponse, RecentProject } from './types'

const RECENTS_KEY = 'dbt-lineage-explorer:recents'
const LAST_KEY = 'dbt-lineage-explorer:last-project'

/** Below this zoom the table cards stop being readable, so the graph never opens smaller. */
const MIN_READABLE_ZOOM = 0.45

const nodeTypes: NodeTypes = { table: TableNode }

const RESOURCE_COLOR: Record<string, string> = {
  source: '#64748B',
  model: '#38BDF8',
  seed: '#34D399',
  snapshot: '#FBBF24',
}

function readRecents(): RecentProject[] {
  try {
    const raw = localStorage.getItem(RECENTS_KEY)
    if (!raw) return []
    const parsed = JSON.parse(raw)
    return Array.isArray(parsed) ? parsed : []
  } catch {
    return []
  }
}

function Explorer() {
  const [graph, setGraph] = useState<ParseResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [pickerOpen, setPickerOpen] = useState(false)
  const [searchOpen, setSearchOpen] = useState(false)
  const [depth, setDepth] = useState(0)
  const [hoveredColumn, setHoveredColumn] = useState<ColumnRef | null>(null)
  const [pinnedColumn, setPinnedColumn] = useState<ColumnRef | null>(null)
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null)
  const [expanded, setExpanded] = useState<Set<string>>(new Set())
  const [nodes, setNodes, onNodesChange] = useNodesState<Node>([])
  const [manualPositions, setManualPositions] = useState<Record<string, Position>>({})
  const [recents, setRecents] = useState<RecentProject[]>(readRecents)
  const [dialects, setDialects] = useState<{ id: string; label: string }[]>([
    { id: 'snowflake', label: 'Snowflake' },
    { id: 'bigquery', label: 'BigQuery' },
    { id: 'postgres', label: 'Postgres' },
    { id: 'duckdb', label: 'DuckDB' },
  ])

  const reloadRef = useRef<(() => Promise<void>) | null>(null)
  const { fitView, zoomIn, zoomOut, setViewport } = useReactFlow()
  const viewport = useViewport()

  useEffect(() => {
    fetchDialects()
      .then(setDialects)
      .catch(() => undefined)
  }, [])

  useEffect(() => {
    if (!localStorage.getItem(LAST_KEY)) setPickerOpen(true)
  }, [])

  const activeFocus = pinnedColumn ?? hoveredColumn

  const chain = useMemo(
    () => computeColumnChain(graph?.column_edges ?? [], activeFocus),
    [graph, activeFocus],
  )

  const depths = useMemo(() => computeDepths(graph?.nodes ?? [], graph?.edges ?? []), [graph])

  const visibleIds = useMemo(() => {
    if (!graph) return new Set<string>()
    if (activeFocus) return new Set(graph.nodes.map((node) => node.id))
    if (depth === 0) return new Set(graph.nodes.map((node) => node.id))
    const ids = new Set<string>()
    graph.nodes.forEach((node) => {
      if ((depths.get(node.id) ?? 0) <= depth) ids.add(node.id)
    })
    return ids
  }, [graph, depth, depths, activeFocus])

  const layoutPositions = useMemo(
    () => (graph ? layoutGraph(graph.nodes, graph.edges, expanded) : new Map<string, Position>()),
    [graph, expanded],
  )

  // Positions follow the automatic layout until the user drags a card somewhere else.
  useEffect(() => {
    if (!graph) {
      setNodes([])
      return
    }
    setNodes((previous) => {
      const existing = new Map(previous.map((node) => [node.id, node]))
      return graph.nodes.map((node) => ({
        ...(existing.get(node.id) ?? {}),
        id: node.id,
        type: 'table',
        position: manualPositions[node.id] ?? layoutPositions.get(node.id) ?? { x: 0, y: 0 },
        width: NODE_WIDTH,
        height: nodeHeight(node, expanded.has(node.id)),
        data: { ...(existing.get(node.id)?.data as TableNodeData), node },
        style: { width: NODE_WIDTH },
      }))
    })
  }, [graph, layoutPositions, manualPositions, expanded, setNodes])

  // Dimming and the depth filter change appearance only, never positions.
  useEffect(() => {
    if (!graph) return
    const info = new Map(graph.nodes.map((node) => [node.id, node]))
    setNodes((previous) =>
      previous.map((node) => {
        const model = info.get(node.id)
        if (!model) return node
        const visible = visibleIds.has(node.id)
        const inFocus = !activeFocus || chain.nodeIds.has(node.id)
        const dimmed = !inFocus || !visible
        const data = node.data as TableNodeData
        if (node.hidden === !visible && data.dimmed === dimmed) return node
        return { ...node, hidden: !visible, data: { ...data, dimmed } }
      }),
    )
  }, [graph, chain, visibleIds, activeFocus, setNodes])

  const columnNames = useMemo(() => {
    const map = new Map<string, Map<string, string>>()
    graph?.nodes.forEach((node) => {
      const lookup = new Map<string, string>()
      node.columns.forEach((column) => lookup.set(column.name.toLowerCase(), column.name))
      map.set(node.id, lookup)
    })
    return map
  }, [graph])

  const flowEdges = useMemo<Edge[]>(() => {
    if (!graph) return []
    const edges: Edge[] = []

    graph.edges.forEach((edge) => {
      if (!visibleIds.has(edge.source) || !visibleIds.has(edge.target)) return
      edges.push({
        id: edge.id,
        source: edge.source,
        target: edge.target,
        sourceHandle: 'table',
        targetHandle: 'table',
        style: { stroke: '#334155', strokeWidth: 1, opacity: activeFocus ? 0.25 : 1 },
      })
    })

    if (activeFocus) {
      graph.column_edges.forEach((edge) => {
        if (!chain.edgeIds.has(edge.id)) return
        if (!edge.source_column || !edge.target_column) return
        const sourceName = columnNames.get(edge.source)?.get(edge.source_column.toLowerCase())
        const targetName = columnNames.get(edge.target)?.get(edge.target_column.toLowerCase())
        if (!sourceName || !targetName) return
        edges.push({
          id: `focus-${edge.id}`,
          source: edge.source,
          target: edge.target,
          sourceHandle: `c:${sourceName}`,
          targetHandle: `c:${targetName}`,
          animated: true,
          style: { stroke: '#38BDF8', strokeWidth: 2.5 },
          zIndex: 10,
        })
      })
    }

    return edges
  }, [graph, chain, visibleIds, activeFocus, columnNames])

  const canvasRef = useRef<HTMLDivElement>(null)
  const [canvasSize, setCanvasSize] = useState({ width: 0, height: 0 })
  const fittedGraphRef = useRef<ParseResponse | null>(null)

  useEffect(() => {
    const element = canvasRef.current
    if (!element) return
    const update = () => setCanvasSize({ width: element.clientWidth, height: element.clientHeight })
    update()
    const observer = new ResizeObserver(update)
    observer.observe(element)
    return () => observer.disconnect()
  }, [])

  /**
   * Opens the graph at a zoom where the cards stay readable. A graph that is too big
   * to fit is anchored to its top left corner instead of being squeezed into the screen.
   */
  const applyReadableViewport = useCallback(() => {
    if (!graph || !canvasSize.width || !canvasSize.height || layoutPositions.size === 0) return
    const bounds = graphBounds(graph.nodes, expanded, layoutPositions)
    if (!bounds.width || !bounds.height) return
    const padding = 32
    const fitZoom = Math.min(
      (canvasSize.width - padding * 2) / bounds.width,
      (canvasSize.height - padding * 2) / bounds.height,
    )
    const zoom = Math.min(1, Math.max(MIN_READABLE_ZOOM, fitZoom))
    const scaledWidth = bounds.width * zoom
    const scaledHeight = bounds.height * zoom
    const x =
      scaledWidth <= canvasSize.width
        ? -bounds.minX * zoom + (canvasSize.width - scaledWidth) / 2
        : -bounds.minX * zoom + padding
    const y =
      scaledHeight <= canvasSize.height
        ? -bounds.minY * zoom + (canvasSize.height - scaledHeight) / 2
        : -bounds.minY * zoom + padding
    setViewport({ x, y, zoom })
  }, [graph, expanded, layoutPositions, canvasSize, setViewport])

  useEffect(() => {
    if (!graph) {
      fittedGraphRef.current = null
      return
    }
    if (fittedGraphRef.current === graph) return
    fittedGraphRef.current = graph
    applyReadableViewport()
  }, [graph, applyReadableViewport])

  const handleNodeDragStop = useCallback((_: MouseEvent | TouchEvent, node: Node) => {
    setManualPositions((previous) => ({ ...previous, [node.id]: { ...node.position } }))
  }, [])

  const handleResetLayout = useCallback(() => {
    setManualPositions({})
    applyReadableViewport()
  }, [applyReadableViewport])

  useEffect(() => {
    const handleKey = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault()
        setSearchOpen(true)
      }
      if (event.key === 'Escape') {
        setPinnedColumn(null)
        setSearchOpen(false)
      }
    }
    window.addEventListener('keydown', handleKey)
    return () => window.removeEventListener('keydown', handleKey)
  }, [])

  const handleLoaded = useCallback(
    (response: ParseResponse, recent: RecentProject, reload: () => Promise<void>) => {
      setGraph(response)
      setPickerOpen(false)
      setHoveredColumn(null)
      setPinnedColumn(null)
      setExpanded(new Set())
      setManualPositions({})
      reloadRef.current = reload
      localStorage.setItem(LAST_KEY, JSON.stringify(recent))
      setRecents((previous) => {
        const filtered = previous.filter(
          (item) =>
            !(item.label === recent.label && item.source === recent.source && item.path === recent.path),
        )
        const next = [recent, ...filtered].slice(0, 6)
        localStorage.setItem(RECENTS_KEY, JSON.stringify(next))
        return next
      })
    },
    [],
  )

  const handleRefresh = useCallback(() => {
    if (!reloadRef.current) {
      setPickerOpen(true)
      return
    }
    setLoading(true)
    reloadRef
      .current()
      .catch(() => setPickerOpen(true))
      .finally(() => setLoading(false))
  }, [])

  const focusNode = useCallback(
    (nodeId: string) => {
      setSelectedNodeId(nodeId)
      window.setTimeout(() => {
        fitView({ nodes: [{ id: nodeId }], padding: 0.6, duration: 500, maxZoom: 1.3 })
      }, 80)
    },
    [fitView],
  )

  const focusColumn = useCallback(
    (nodeId: string, column: string) => {
      setPinnedColumn({ nodeId, column })
      setSelectedNodeId(nodeId)
      window.setTimeout(() => {
        fitView({ nodes: [{ id: nodeId }], padding: 0.6, duration: 500, maxZoom: 1.3 })
      }, 80)
    },
    [fitView],
  )

  const contextValue = useMemo(
    () => ({
      hoveredColumn,
      pinnedColumn,
      expanded,
      toggleExpanded: (nodeId: string) =>
        setExpanded((previous) => {
          const next = new Set(previous)
          if (next.has(nodeId)) next.delete(nodeId)
          else next.add(nodeId)
          return next
        }),
      setHoveredColumn,
      setPinnedColumn,
      onNodeSelect: (nodeId: string) => {
        setSelectedNodeId(nodeId)
        setPinnedColumn(null)
      },
      selectedNodeId,
    }),
    [hoveredColumn, pinnedColumn, expanded, selectedNodeId],
  )

  const zoomPercent = Math.round(viewport.zoom * 100)

  return (
    <LineageContext.Provider value={contextValue}>
      <div className="relative h-full w-full bg-canvas">
        <TopNav
          projectName={graph?.project.name ?? 'Belum ada proyek'}
          stats={graph?.stats ?? null}
          depth={depth}
          zoomPercent={zoomPercent}
          onDepthChange={setDepth}
          onOpenSwitcher={() => setPickerOpen(true)}
          onRefresh={handleRefresh}
          onOpenSearch={() => setSearchOpen(true)}
          loading={loading}
        />

        <div className="h-full pt-14">
          <div ref={canvasRef} className="h-full">
            <ReactFlow
              nodes={nodes}
              edges={flowEdges}
              nodeTypes={nodeTypes}
              onNodesChange={onNodesChange}
              onNodeDragStop={handleNodeDragStop}
              minZoom={0.05}
              maxZoom={2}
              proOptions={{ hideAttribution: true }}
              onPaneClick={() => {
                setPinnedColumn(null)
                setSelectedNodeId(null)
              }}
            >
              <Background variant={BackgroundVariant.Dots} gap={18} size={1} color="#1E293B" />
              <MiniMap
                pannable
                zoomable
                nodeColor={(node) =>
                  RESOURCE_COLOR[(node.data as TableNodeData).node.resource_type] ?? '#64748B'
                }
                nodeStrokeColor="#2A354D"
                nodeBorderRadius={6}
                maskColor="rgba(11, 15, 25, 0.75)"
                style={{ width: 240, height: 160 }}
              />
            </ReactFlow>
          </div>

          <div className="absolute bottom-5 right-[260px] z-20 flex flex-col overflow-hidden rounded-lg border border-[#2A354D] bg-[#151B2B] shadow-xl shadow-black/50">
            <button
              type="button"
              onClick={() => zoomIn({ duration: 200 })}
              className="flex h-9 w-9 items-center justify-center text-[#94A3B8] hover:bg-[#1E293B] hover:text-[#38BDF8]"
              title="Perbesar"
            >
              <Plus size={15} />
            </button>
            <button
              type="button"
              onClick={() => zoomOut({ duration: 200 })}
              className="flex h-9 w-9 items-center justify-center border-y border-[#2A354D] text-[#94A3B8] hover:bg-[#1E293B] hover:text-[#38BDF8]"
              title="Perkecil"
            >
              <Minus size={15} />
            </button>
            <button
              type="button"
              onClick={() => fitView({ padding: 0.2, duration: 400 })}
              className="flex h-9 w-9 items-center justify-center border-y border-[#2A354D] text-[#94A3B8] hover:bg-[#1E293B] hover:text-[#38BDF8]"
              title="Pas ke layar (lihat seluruh grafik)"
            >
              <Maximize2 size={15} />
            </button>
            <button
              type="button"
              onClick={handleResetLayout}
              className="flex h-9 w-9 items-center justify-center text-[#94A3B8] hover:bg-[#1E293B] hover:text-[#38BDF8]"
              title="Tata ulang posisi kartu"
            >
              <LayoutGrid size={15} />
            </button>
          </div>
        </div>

        <ProjectPickerModal
          open={pickerOpen}
          onClose={() => setPickerOpen(false)}
          onLoaded={handleLoaded}
          dialects={dialects}
          recents={recents}
        />

        <SearchPalette
          open={searchOpen}
          nodes={graph?.nodes ?? []}
          onClose={() => setSearchOpen(false)}
          onSelectNode={focusNode}
          onSelectColumn={focusColumn}
        />
      </div>
    </LineageContext.Provider>
  )
}

export default function App() {
  return (
    <ReactFlowProvider>
      <Explorer />
    </ReactFlowProvider>
  )
}
