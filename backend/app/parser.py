"""Turn a dbt manifest (+ catalog, run_results, project file) into a lineage graph."""

from __future__ import annotations

from typing import Any

from .lineage import RelationResolver, analyse_sql, parse_yaml_project
from .schemas import (
    ColumnInfo,
    ColumnTest,
    EdgeInfo,
    NodeInfo,
    ParseResponse,
    ProjectInfo,
    Stats,
    TestSummary,
    UpstreamRef,
)

NODE_RESOURCE_TYPES = {"model", "seed", "snapshot"}
GENERIC_TEST_NAMES = {"not_null", "unique", "accepted_values", "relationships"}


def _norm(value: str | None) -> str:
    return (value or "").strip().lower()


def build_graph(
    manifest: dict,
    catalog: dict | None = None,
    project_yml: dict | None = None,
    run_results: dict | None = None,
    dialect: str = "snowflake",
    source: str = "files",
    root_path: str | None = None,
) -> ParseResponse:
    warnings: list[str] = []

    metadata = manifest.get("metadata", {}) or {}
    project_yml = project_yml or {}
    catalog_nodes = (catalog or {}).get("nodes", {}) or {}
    raw_nodes = manifest.get("nodes", {}) or {}
    raw_sources = manifest.get("sources", {}) or {}

    project_name = project_yml.get("name") or metadata.get("project_name") or "unknown_project"

    # ---------------------------------------------------------------- nodes
    nodes: dict[str, NodeInfo] = {}
    resolver = RelationResolver()

    def register(unique_id: str, raw: dict, resource_type: str) -> None:
        database = raw.get("database")
        schema = raw.get("schema")
        alias = raw.get("alias") or raw.get("name")
        identifier = raw.get("identifier") or raw.get("name")
        resolver.add(unique_id, database, schema, alias, identifier, raw.get("name"))
        config = raw.get("config", {}) or {}
        tags = list(raw.get("tags") or []) or list(config.get("tags") or [])
        columns_meta = raw.get("columns", {}) or {}
        catalog_entry = catalog_nodes.get(unique_id, {}) or {}
        catalog_columns = catalog_entry.get("columns", {}) or {}

        merged_columns = _merge_columns(columns_meta, catalog_columns)
        nodes[unique_id] = NodeInfo(
            id=unique_id,
            name=raw.get("name") or alias or unique_id,
            resource_type=resource_type,  # type: ignore[arg-type]
            database=database,
            schema=schema,
            alias=alias,
            relation=_relation(database, schema, alias),
            description=raw.get("description") or catalog_entry.get("metadata", {}).get("comment"),
            materialized=config.get("materialized"),
            path=(raw.get("original_file_path") or raw.get("path") or "").replace("\\", "/"),
            tags=tags,
            columns=[ColumnInfo(**{**meta, "name": meta.get("name") or name}) for name, meta in merged_columns.items()],
            has_compiled_code=bool(raw.get("compiled_code")),
            column_count=len(merged_columns),
        )

    for unique_id, raw in raw_nodes.items():
        resource_type = raw.get("resource_type")
        if resource_type in NODE_RESOURCE_TYPES:
            register(unique_id, raw, resource_type)

    for unique_id, raw in raw_sources.items():
        register(unique_id, raw, "source")

    # ------------------------------------------------------------- parents
    for unique_id, raw in raw_nodes.items():
        if unique_id not in nodes:
            continue
        parents = [
            parent
            for parent in (raw.get("depends_on", {}) or {}).get("nodes", [])
            if parent in nodes and parent != unique_id
        ]
        nodes[unique_id].parents = parents
        for parent in parents:
            if unique_id not in nodes[parent].children:
                nodes[parent].children.append(unique_id)

    # --------------------------------------------------------------- tests
    test_status = _test_status_map(run_results)
    column_tests: dict[tuple[str, str], list[ColumnTest]] = {}
    table_tests: dict[str, list[ColumnTest]] = {}

    for unique_id, raw in raw_nodes.items():
        if raw.get("resource_type") != "test":
            continue
        attached = raw.get("attached_node")
        if not attached:
            attached = next(
                (
                    dep
                    for dep in (raw.get("depends_on", {}) or {}).get("nodes", [])
                    if dep in nodes
                ),
                None,
            )
        if not attached or attached not in nodes:
            continue
        test_metadata = raw.get("test_metadata", {}) or {}
        test_name = test_metadata.get("name")
        if not test_name:
            # Singular test: the name comes from the test file.
            test_name = (raw.get("name") or "test").split(".")[0]
        column_name = raw.get("column_name")
        kwargs = test_metadata.get("kwargs", {}) or {}
        status = test_status.get(unique_id, "unknown")
        test = ColumnTest(
            name=test_name,
            type=test_name if test_name in GENERIC_TEST_NAMES else "custom",
            status=status,
            args={k: v for k, v in kwargs.items() if k in {"values", "field", "to", "other"}},
        )
        if column_name:
            column_tests.setdefault((attached, _norm(column_name)), []).append(test)
        else:
            table_tests.setdefault(attached, []).append(test)

    for unique_id, node in nodes.items():
        summary = TestSummary()
        for test in table_tests.get(unique_id, []):
            summary.total += 1
            _count_status(summary, test.status)
        for (attached, _column), tests in column_tests.items():
            if attached != unique_id:
                continue
            for test in tests:
                summary.total += 1
                _count_status(summary, test.status)
        node.tests = summary

    # ------------------------------------------------------- column lineage
    column_edges: list[EdgeInfo] = []
    for unique_id, raw in raw_nodes.items():
        if raw.get("resource_type") != "model" or unique_id not in nodes:
            continue
        compiled = raw.get("compiled_code")
        if not compiled:
            continue
        analysis = analyse_sql(compiled, dialect)
        if analysis.error:
            warnings.append(f"{nodes[unique_id].name}: {analysis.error}")
            continue

        node = nodes[unique_id]
        _apply_sql_columns(node, analysis)

        produced_for_column = {_norm(edge.target_column) for edge in analysis.edges}
        for raw_edge in analysis.edges:
            upstream_node = resolver.resolve(raw_edge.source_db, raw_edge.source_schema, raw_edge.source_table)
            if upstream_node is None or upstream_node == unique_id:
                continue
            upstream = nodes[upstream_node]
            source_column = _canonical_column(upstream, raw_edge.source_column)
            target_column = _canonical_column(node, raw_edge.target_column)
            _ensure_column(upstream, source_column)
            column_edges.append(
                EdgeInfo(
                    id=f"col::{upstream_node}::{source_column}->{unique_id}::{target_column}",
                    source=upstream_node,
                    target=unique_id,
                    kind="column",
                    source_column=source_column,
                    target_column=target_column,
                )
            )

        # Fallback for columns the AST could not resolve (SELECT *, complex macros):
        # match identical column names coming from the upstream models.
        for column in node.columns:
            if _norm(column.name) in produced_for_column:
                continue
            for parent in node.parents:
                parent_node = nodes[parent]
                match = next(
                    (c for c in parent_node.columns if _norm(c.name) == _norm(column.name)),
                    None,
                )
                if match is None:
                    continue
                column_edges.append(
                    EdgeInfo(
                        id=f"col::{parent}::{match.name}->{unique_id}::{column.name}",
                        source=parent,
                        target=unique_id,
                        kind="column",
                        source_column=match.name,
                        target_column=column.name,
                    )
                )
                break

    if not any(node.has_compiled_code for node in nodes.values()):
        raise MissingCompiledCode(
            "manifest.json tidak memiliki compiled_code. Jalankan `dbt compile` (atau `dbt run`) "
            "terlebih dahulu, lalu muat ulang proyek."
        )

    skipped = [node.name for node in nodes.values() if node.resource_type == "model" and not node.has_compiled_code]
    if skipped:
        warnings.append(
            "Model tanpa compiled_code (lineage kolom dilewati): " + ", ".join(sorted(skipped)[:12])
        )

    # --------------------------------------------------- attach test/upstream
    edge_index: dict[tuple[str, str], list[EdgeInfo]] = {}
    for edge in column_edges:
        edge_index.setdefault((edge.target, _norm(edge.target_column or "")), []).append(edge)

    for node in nodes.values():
        for column in node.columns:
            key = (node.id, _norm(column.name))
            column.tests = list(column_tests.get(key, []))
            column.upstream = [
                UpstreamRef(node_id=edge.source, node_name=nodes[edge.source].name, column=edge.source_column or "")
                for edge in edge_index.get(key, [])
                if edge.source in nodes
            ]

    # --------------------------------------------------------------- edges
    edges: list[EdgeInfo] = []
    for node in nodes.values():
        for parent in node.parents:
            edges.append(EdgeInfo(id=f"tbl::{parent}->{node.id}", source=parent, target=node.id, kind="table"))

    stats = Stats(
        nodes=len(nodes),
        models=sum(1 for n in nodes.values() if n.resource_type == "model"),
        sources=sum(1 for n in nodes.values() if n.resource_type == "source"),
        seeds=sum(1 for n in nodes.values() if n.resource_type == "seed"),
        snapshots=sum(1 for n in nodes.values() if n.resource_type == "snapshot"),
        columns=sum(len(n.columns) for n in nodes.values()),
        table_edges=len(edges),
        column_edges=len(column_edges),
        tests=sum(n.tests.total for n in nodes.values()),
    )

    return ParseResponse(
        project=ProjectInfo(
            name=project_name,
            dialect=dialect,
            dbt_version=metadata.get("dbt_version"),
            source=source,  # type: ignore[arg-type]
            root_path=root_path,
            has_catalog=bool(catalog_nodes),
            has_run_results=bool(run_results),
            has_project_yml=bool(project_yml),
        ),
        nodes=sorted(nodes.values(), key=lambda n: (n.resource_type != "source", n.name)),
        edges=edges,
        column_edges=column_edges,
        stats=stats,
        warnings=warnings,
    )


class MissingCompiledCode(Exception):
    """Raised when the manifest has no compiled SQL to analyse."""


def _count_status(summary: TestSummary, status: str) -> None:
    if status == "passed":
        summary.passed += 1
    elif status == "failed":
        summary.failed += 1
    else:
        summary.unknown += 1


def _test_status_map(run_results: dict | None) -> dict[str, str]:
    status_map: dict[str, str] = {}
    for result in (run_results or {}).get("results", []) or []:
        unique_id = result.get("unique_id")
        if not unique_id:
            continue
        status = result.get("status")
        status_map[unique_id] = "passed" if status == "pass" else "failed"
    return status_map


def _relation(database: str | None, schema: str | None, alias: str | None) -> str | None:
    parts = [part for part in (database, schema, alias) if part]
    return ".".join(parts) if parts else None


def _merge_columns(columns_meta: dict, catalog_columns: dict) -> dict[str, dict[str, Any]]:
    """Merge schema.yml columns with catalog.json columns, keyed case-insensitively."""
    merged: dict[str, dict[str, Any]] = {}

    def key_of(name: str) -> str:
        return _norm(name)

    for name, meta in (columns_meta or {}).items():
        column_name = (meta or {}).get("name") or name
        merged[key_of(column_name)] = {
            "name": column_name,
            "data_type": (meta or {}).get("data_type"),
            "description": (meta or {}).get("description"),
            "tags": list((meta or {}).get("tags") or []),
        }

    for name, meta in (catalog_columns or {}).items():
        column_name = (meta or {}).get("name") or name
        key = key_of(column_name)
        entry = merged.setdefault(
            key,
            {"name": column_name, "data_type": None, "description": None, "tags": []},
        )
        if not entry.get("data_type"):
            entry["data_type"] = (meta or {}).get("type")
        if not entry.get("description"):
            entry["description"] = (meta or {}).get("comment")
        entry.setdefault("inferred", False)

    return merged


def _apply_sql_columns(node: NodeInfo, analysis) -> None:
    """Add columns discovered in the compiled SQL that metadata did not declare."""
    existing = {_norm(c.name): c for c in node.columns}
    for name in analysis.output_columns:
        key = _norm(name)
        if key in existing:
            column = existing[key]
            if not column.data_type and name in analysis.column_types:
                column.data_type = analysis.column_types[name]
            continue
        column = ColumnInfo(
            name=name,
            data_type=analysis.column_types.get(name),
            inferred=True,
        )
        node.columns.append(column)
        existing[key] = column
    node.column_count = len(node.columns)


def _canonical_column(node: NodeInfo, name: str) -> str:
    """Return the column name exactly as the node declares it.

    SQL uses one casing (`ORDER_ID`), schema.yml often another (`order_id`).
    The frontend matches edges to nodes by the declared name, so both sides
    have to agree.
    """
    for column in node.columns:
        if _norm(column.name) == _norm(name):
            return column.name
    return name


def _ensure_column(node: NodeInfo, name: str) -> None:
    for column in node.columns:
        if _norm(column.name) == _norm(name):
            return
    node.columns.append(ColumnInfo(name=name, inferred=True))
    node.column_count = len(node.columns)


def parse_project_file(text: str) -> dict:
    try:
        return parse_yaml_project(text)
    except Exception:  # noqa: BLE001 - a broken project file must not stop parsing
        return {}
