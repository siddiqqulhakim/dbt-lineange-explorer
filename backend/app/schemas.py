"""Pydantic response models shared by the API and the web client."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

TestStatus = Literal["passed", "failed", "unknown"]
EdgeKind = Literal["table", "column"]


class ColumnTest(BaseModel):
    name: str
    type: str = "generic"
    status: TestStatus = "unknown"
    args: dict[str, Any] = Field(default_factory=dict)


class UpstreamRef(BaseModel):
    node_id: str
    node_name: str
    column: str


class ColumnInfo(BaseModel):
    name: str
    data_type: str | None = None
    description: str | None = None
    tags: list[str] = Field(default_factory=list)
    tests: list[ColumnTest] = Field(default_factory=list)
    upstream: list[UpstreamRef] = Field(default_factory=list)
    # True when the column was only observed through SQL (no schema.yml/catalog entry).
    inferred: bool = False


class TestSummary(BaseModel):
    total: int = 0
    passed: int = 0
    failed: int = 0
    unknown: int = 0


class NodeInfo(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    name: str
    resource_type: Literal["model", "source", "seed", "snapshot"]
    database: str | None = None
    db_schema: str | None = Field(default=None, alias="schema")
    alias: str | None = None
    relation: str | None = None
    description: str | None = None
    materialized: str | None = None
    path: str | None = None
    tags: list[str] = Field(default_factory=list)
    columns: list[ColumnInfo] = Field(default_factory=list)
    tests: TestSummary = Field(default_factory=TestSummary)
    parents: list[str] = Field(default_factory=list)
    children: list[str] = Field(default_factory=list)
    has_compiled_code: bool = False
    column_count: int = 0


class EdgeInfo(BaseModel):
    id: str
    source: str
    target: str
    kind: EdgeKind = "table"
    source_column: str | None = None
    target_column: str | None = None


class ProjectInfo(BaseModel):
    name: str
    dialect: str
    dbt_version: str | None = None
    source: Literal["files", "path", "sample"] = "files"
    root_path: str | None = None
    has_catalog: bool = False
    has_run_results: bool = False
    has_project_yml: bool = False


class Stats(BaseModel):
    nodes: int = 0
    models: int = 0
    sources: int = 0
    seeds: int = 0
    snapshots: int = 0
    columns: int = 0
    table_edges: int = 0
    column_edges: int = 0
    tests: int = 0


class ParseResponse(BaseModel):
    project: ProjectInfo
    nodes: list[NodeInfo] = Field(default_factory=list)
    edges: list[EdgeInfo] = Field(default_factory=list)
    column_edges: list[EdgeInfo] = Field(default_factory=list)
    stats: Stats = Field(default_factory=Stats)
    warnings: list[str] = Field(default_factory=list)
    cached: bool = False


class ParsePathRequest(BaseModel):
    path: str
    dialect: str = "snowflake"


class ParseFilesResponse(ParseResponse):
    pass
