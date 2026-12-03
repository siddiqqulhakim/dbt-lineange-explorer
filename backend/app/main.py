"""FastAPI application for the dbt Lineage Explorer."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import cache
from .parser import MissingCompiledCode, build_graph, parse_project_file
from .sample_project import build_sample_project
from .schemas import ParsePathRequest, ParseResponse

DIALECTS = [
    {"id": "snowflake", "label": "Snowflake"},
    {"id": "bigquery", "label": "BigQuery"},
    {"id": "postgres", "label": "Postgres"},
    {"id": "duckdb", "label": "DuckDB"},
]

app = FastAPI(title="dbt Lineage Explorer API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {"status": "ok"}


@app.get("/api/dialects")
def dialects() -> list[dict[str, str]]:
    return DIALECTS


def _validate_dialect(dialect: str) -> str:
    known = {item["id"] for item in DIALECTS}
    if dialect not in known:
        raise HTTPException(status_code=400, detail=f"Dialect tidak dikenal: {dialect}")
    return dialect


def _parse_or_400(
    manifest: dict,
    catalog: dict | None,
    project_yml: dict | None,
    run_results: dict | None,
    dialect: str,
    source: str,
    root_path: str | None,
) -> ParseResponse:
    try:
        return build_graph(
            manifest=manifest,
            catalog=catalog,
            project_yml=project_yml,
            run_results=run_results,
            dialect=dialect,
            source=source,
            root_path=root_path,
        )
    except MissingCompiledCode as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except (json.JSONDecodeError, yaml.YAMLError) as exc:
        raise HTTPException(status_code=400, detail=f"File tidak bisa dibaca: {exc}") from exc
    except Exception as exc:  # noqa: BLE001 - surface the reason instead of a blank 500
        raise HTTPException(status_code=500, detail=f"Gagal mem-parsing proyek: {exc}") from exc


async def _read_json_upload(upload: UploadFile | None) -> tuple[dict | None, bytes]:
    if upload is None:
        return None, b""
    raw = await upload.read()
    if not raw.strip():
        return None, b""
    return json.loads(raw.decode("utf-8-sig")), raw


@app.post("/api/parse-files", response_model=ParseResponse)
async def parse_files(
    manifest: UploadFile = File(..., description="target/manifest.json"),
    catalog: UploadFile | None = File(None, description="target/catalog.json (opsional)"),
    run_results: UploadFile | None = File(None, description="target/run_results.json (opsional)"),
    dbt_project: UploadFile | None = File(None, description="dbt_project.yml (opsional)"),
    dialect: str = Form("snowflake"),
) -> ParseResponse:
    dialect = _validate_dialect(dialect)
    try:
        manifest_json, manifest_raw = await _read_json_upload(manifest)
        catalog_json, catalog_raw = await _read_json_upload(catalog)
        results_json, results_raw = await _read_json_upload(run_results)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise HTTPException(status_code=400, detail=f"JSON tidak valid: {exc}") from exc

    if not manifest_json:
        raise HTTPException(status_code=400, detail="manifest.json wajib diunggah.")

    project_yml = None
    project_raw = b""
    if dbt_project is not None:
        project_raw = await dbt_project.read()
        if project_raw.strip():
            project_yml = parse_project_file(project_raw.decode("utf-8-sig"))

    cache_key = [manifest_raw, catalog_raw, results_raw, project_raw, dialect.encode()]
    cached = cache.get(cache_key)
    if cached is not None:
        response = ParseResponse(**cached)
        response.cached = True
        return response

    response = _parse_or_400(manifest_json, catalog_json, project_yml, results_json, dialect, "files", None)
    cache.put(cache_key, response.model_dump())
    return response


@app.post("/api/parse-path", response_model=ParseResponse)
async def parse_path(request: ParsePathRequest) -> ParseResponse:
    dialect = _validate_dialect(request.dialect)
    raw_path = request.path.strip().strip('"')
    if not raw_path:
        raise HTTPException(status_code=400, detail="Path folder proyek tidak boleh kosong.")

    root = Path(raw_path).expanduser()
    if not root.exists():
        raise HTTPException(status_code=404, detail=f"Path tidak ditemukan: {root}")
    if not root.is_dir():
        raise HTTPException(status_code=400, detail=f"Path bukan folder: {root}")

    project_root = root
    if not (project_root / "target").is_dir() and (root / "manifest.json").is_file():
        project_root = root.parent.parent if root.name == "target" else root

    target_dir = project_root / "target"
    manifest_path = target_dir / "manifest.json"
    if not manifest_path.is_file() and (project_root / "manifest.json").is_file():
        manifest_path = project_root / "manifest.json"
    if not manifest_path.is_file():
        raise HTTPException(
            status_code=404,
            detail=f"manifest.json tidak ditemukan di {target_dir}. Jalankan `dbt compile` lebih dahulu.",
        )

    manifest_raw = manifest_path.read_bytes()
    catalog_path = target_dir / "catalog.json"
    catalog_raw = catalog_path.read_bytes() if catalog_path.is_file() else b""
    results_path = target_dir / "run_results.json"
    results_raw = results_path.read_bytes() if results_path.is_file() else b""
    project_path = project_root / "dbt_project.yml"
    project_raw = project_path.read_bytes() if project_path.is_file() else b""

    cache_key = [manifest_raw, catalog_raw, results_raw, project_raw, dialect.encode()]
    cached = cache.get(cache_key)
    if cached is not None:
        response = ParseResponse(**cached)
        response.cached = True
        return response

    try:
        manifest_json = json.loads(manifest_raw.decode("utf-8-sig"))
        catalog_json = json.loads(catalog_raw.decode("utf-8-sig")) if catalog_raw.strip() else None
        results_json = json.loads(results_raw.decode("utf-8-sig")) if results_raw.strip() else None
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise HTTPException(status_code=400, detail=f"JSON tidak valid: {exc}") from exc

    project_yml = parse_project_file(project_raw.decode("utf-8-sig")) if project_raw.strip() else None

    response = _parse_or_400(
        manifest_json,
        catalog_json,
        project_yml,
        results_json,
        dialect,
        "path",
        str(project_root),
    )
    cache.put(cache_key, response.model_dump())
    return response


@app.get("/api/sample-project", response_model=ParseResponse)
def sample_project(dialect: str = "snowflake") -> ParseResponse:
    dialect = _validate_dialect(dialect)
    sample = build_sample_project()
    return _parse_or_400(
        sample["manifest"],
        sample["catalog"],
        sample["project_yml"],
        sample["run_results"],
        dialect,
        "sample",
        None,
    )


WEB_DIST = Path(__file__).resolve().parent.parent.parent / "web" / "dist"

if (WEB_DIST / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=WEB_DIST / "assets"), name="assets")


@app.get("/{full_path:path}")
def spa(full_path: str) -> Any:
    if full_path.startswith("api"):
        raise HTTPException(status_code=404, detail="Endpoint tidak ditemukan.")
    candidate = (WEB_DIST / full_path).resolve()
    if full_path and candidate.is_file() and str(candidate).startswith(str(WEB_DIST.resolve())):
        return FileResponse(candidate)
    if (WEB_DIST / "index.html").is_file():
        return FileResponse(WEB_DIST / "index.html")
    return JSONResponse(
        {
            "message": "Frontend belum di-build. Jalankan `npm install && npm run build` di folder web/, "
            "lalu buka http://localhost:5173 untuk mode pengembangan.",
            "docs": "/docs",
        }
    )
