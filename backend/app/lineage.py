"""Column-level lineage extraction built on top of sqlglot.

The parser hands us one compiled SQL statement per model. From that we need two
things: the list of columns the model exposes, and for each of those columns the
upstream table.column it was derived from.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import sqlglot
from sqlglot import exp
from sqlglot.lineage import lineage
from sqlglot.optimizer import qualify
from sqlglot.optimizer.scope import Scope, build_scope


@dataclass
class RawColumnEdge:
    """A column-to-column dependency that still has to be mapped to a dbt node."""

    source_table: str
    source_column: str
    target_column: str
    source_db: str | None = None
    source_schema: str | None = None


@dataclass
class SqlAnalysis:
    output_columns: list[str] = field(default_factory=list)
    column_types: dict[str, str] = field(default_factory=dict)
    edges: list[RawColumnEdge] = field(default_factory=list)
    uses_star: bool = False
    error: str | None = None


class RelationResolver:
    """Maps a SQL table reference back to a dbt node id."""

    def __init__(self) -> None:
        self._by_full: dict[str, str] = {}
        self._by_schema: dict[str, str] = {}
        self._by_name: dict[str, str] = {}

    def add(self, node_id: str, database: str | None, schema: str | None, *names: str | None) -> None:
        candidates = [n for n in names if n]
        for name in candidates:
            key = name.lower()
            self._by_name.setdefault(key, node_id)
            if schema:
                self._by_schema.setdefault(f"{schema.lower()}.{key}", node_id)
            if database and schema:
                self._by_full.setdefault(f"{database.lower()}.{schema.lower()}.{key}", node_id)

    def resolve(self, database: str | None, schema: str | None, name: str) -> str | None:
        key = name.lower()
        if database and schema:
            hit = self._by_full.get(f"{database.lower()}.{schema.lower()}.{key}")
            if hit:
                return hit
        if schema:
            hit = self._by_schema.get(f"{schema.lower()}.{key}")
            if hit:
                return hit
        return self._by_name.get(key)


def _outer_select(expression: exp.Expression) -> exp.Select | None:
    if isinstance(expression, exp.Select):
        return expression
    for select in expression.find_all(exp.Select):
        if not isinstance(select.parent, exp.CTE):
            return select
    return None


def _output_columns(select: exp.Select) -> tuple[list[str], bool]:
    names: list[str] = []
    uses_star = False
    for projection in select.expressions:
        if isinstance(projection, exp.Star) or (
            isinstance(projection, exp.Column) and isinstance(projection.this, exp.Star)
        ):
            uses_star = True
            continue
        name = projection.alias_or_name
        if not name:
            continue
        if name not in names:
            names.append(name)
    return names, uses_star


def _infer_type(projection: exp.Expression) -> str | None:
    if isinstance(projection, exp.Alias):
        projection = projection.this
    if isinstance(projection, exp.Cast):
        target = projection.to
        if isinstance(target, exp.DataType):
            return target.this.name if isinstance(target.this, exp.DataType.Type) else target.sql()
    if isinstance(projection, exp.DataType):
        return projection.sql()
    return None


def _projection(scope: Scope, name: str) -> exp.Expression | None:
    expression = scope.expression
    if not isinstance(expression, exp.Select):
        return None
    for projection in expression.selects:
        if projection.alias_or_name.lower() == name.lower():
            return projection
    return None


def _referenced_columns(projection: exp.Expression | None, name: str) -> list[str]:
    if projection is None:
        return [name]
    if isinstance(projection, exp.Column):
        return [projection.name]
    referenced: list[str] = []
    for column in projection.find_all(exp.Column):
        if isinstance(column.this, exp.Star):
            continue
        if column.name not in referenced:
            referenced.append(column.name)
    return referenced


def _matching_columns(scope: Scope, name: str) -> list[exp.Column]:
    wanted = name.upper()
    return [column for column in (scope.columns or []) if column.name.upper() == wanted]


def trace_column(scope: Scope, name: str, depth: int = 0) -> list[tuple[exp.Table, str]]:
    """Walk a scope upwards and collect the base tables a column comes from.

    Handles CTEs, subqueries and UNION branches, which is where `sqlglot.lineage`
    stops at an intermediate expression instead of a real table.
    """
    if depth > 15:
        return []

    expression = scope.expression
    if isinstance(expression, exp.SetOperation):
        found: list[tuple[exp.Table, str]] = []
        for branch in scope.set_operation_scopes:
            found.extend(trace_column(branch, name, depth + 1))
        return found
    if isinstance(expression, exp.Subquery):
        found = []
        for inner in scope.subquery_scopes:
            found.extend(trace_column(inner, name, depth + 1))
        return found

    projection = _projection(scope, name)
    references = _referenced_columns(projection, name)
    sources = scope.sources or {}
    results: list[tuple[exp.Table, str]] = []

    for reference in references:
        aliases: list[str] = []
        for column in _matching_columns(scope, reference):
            alias = column.table
            if alias and alias not in aliases:
                aliases.append(alias)
        if not aliases:
            # Unqualified column: only safe when the scope reads a single relation.
            if len(sources) == 1:
                only = next(iter(sources.values()))
                if isinstance(only, exp.Table):
                    results.append((only, reference))
                elif isinstance(only, Scope):
                    results.extend(trace_column(only, reference, depth + 1))
            continue
        for alias in aliases:
            source = sources.get(alias)
            if isinstance(source, exp.Table):
                results.append((source, reference))
            elif isinstance(source, Scope):
                results.extend(trace_column(source, reference, depth + 1))

    return results


def analyse_sql(sql: str, dialect: str) -> SqlAnalysis:
    """Parse one model's compiled SQL and extract its column lineage."""
    result = SqlAnalysis()
    try:
        expression = sqlglot.parse_one(sql, dialect=dialect)
    except Exception as exc:  # noqa: BLE001 - unparseable SQL must not kill the run
        result.error = f"SQL gagal di-parse: {exc}"
        return result

    select = _outer_select(expression)
    if select is None:
        result.error = "Tidak ada statement SELECT yang bisa dianalisis"
        return result

    names, uses_star = _output_columns(select)
    result.output_columns = names
    result.uses_star = uses_star

    for projection in select.expressions:
        name = projection.alias_or_name
        if not name:
            continue
        column_type = _infer_type(projection)
        if column_type:
            result.column_types[name] = column_type

    try:
        qualified = qualify.qualify(
            expression,
            dialect=dialect,
            schema=None,
            validate_qualify_columns=False,
            identify=False,
        )
        scope = build_scope(qualified)
    except Exception as exc:  # noqa: BLE001
        result.error = f"Gagal membangun scope SQL: {exc}"
        return result

    lineage_nodes: dict[str, object] = {}
    try:
        produced = lineage(None, qualified, None, scope=scope, dialect=dialect, copy=False)
        if isinstance(produced, dict):
            lineage_nodes = produced
    except Exception:  # noqa: BLE001 - fall back to the scope based resolver
        lineage_nodes = {}

    for name in names:
        resolved = False
        node = lineage_nodes.get(name)
        if node is not None:
            for leaf in node.walk():
                if leaf is node or not leaf.source:
                    continue
                if not isinstance(leaf.source, tuple) or len(leaf.source) != 2:
                    continue
                table, column = leaf.source
                if not isinstance(table, exp.Table):
                    continue
                result.edges.append(
                    RawColumnEdge(
                        source_table=table.name,
                        source_column=column or leaf.name,
                        target_column=name,
                        source_db=table.catalog,
                        source_schema=table.db,
                    )
                )
                resolved = True
        if resolved:
            continue

        for table, column in trace_column(scope, name):
            result.edges.append(
                RawColumnEdge(
                    source_table=table.name,
                    source_column=column,
                    target_column=name,
                    source_db=table.catalog,
                    source_schema=table.db,
                )
            )

    result.edges = _dedupe_edges(result.edges)
    return result


def _dedupe_edges(edges: list[RawColumnEdge]) -> list[RawColumnEdge]:
    seen: set[tuple] = set()
    unique: list[RawColumnEdge] = []
    for edge in edges:
        key = (
            (edge.source_db or "").upper(),
            (edge.source_schema or "").upper(),
            edge.source_table.upper(),
            edge.source_column.upper(),
            edge.target_column.upper(),
        )
        if key in seen:
            continue
        seen.add(key)
        unique.append(edge)
    return unique


def parse_yaml_project(text: str) -> dict:
    import yaml

    data = yaml.safe_load(text)
    return data if isinstance(data, dict) else {}
