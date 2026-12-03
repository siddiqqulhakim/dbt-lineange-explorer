"""Render a dbt manifest's `raw_code` into `compiled_code` without a database.

`dbt compile` normally needs a live adapter connection. This script does a
best-effort offline render so the Lineage Explorer can be pointed at a project
whose manifest was only parsed (dbt parse) and never compiled.

It is an approximation, useful for exploration - the authoritative source is
always the manifest produced by a real `dbt compile`.

    python scripts/offline_compile.py <project_dir> [--out <dir>]
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from jinja2 import Environment, Undefined

KNOWN_CONTEXT_FUNCTIONS = {
    "config",
    "ref",
    "source",
    "var",
    "this",
    "is_incremental",
    "env_var",
    "target",
    "adapter",
    "log",
    "exceptions",
    "modules",
    "run_started_at",
    "flags",
    "store_result",
    "print",
    "return",
    "dbt_utils",
}


class SoftUndefined(Undefined):
    """Renders as an empty string and iterates as an empty list."""

    def __str__(self) -> str:
        return ""

    def __bool__(self) -> bool:
        return False

    def __iter__(self):
        return iter(())

    def __call__(self, *args: Any, **kwargs: Any) -> "SoftUndefined":
        return self


def _split_arguments(text: str) -> list[str]:
    args: list[str] = []
    depth = 0
    current: list[str] = []
    quote: str | None = None
    for char in text:
        if quote:
            current.append(char)
            if char == quote:
                quote = None
            continue
        if char in "'\"":
            quote = char
            current.append(char)
            continue
        if char in "([{":
            depth += 1
        elif char in ")]}":
            depth -= 1
        if char == "," and depth == 0:
            args.append("".join(current).strip())
            current = []
            continue
        current.append(char)
    if current:
        args.append("".join(current).strip())
    return args


def _rewrite_unknown_calls(code: str) -> str:
    """Replace calls to macros we cannot render with their first argument.

    `{{ to_wita(VALID_FROM) }}` becomes `VALID_FROM` so the column still shows
    up in the lineage instead of disappearing behind an empty string.
    """
    out: list[str] = []
    index = 0
    while True:
        start = code.find("{{", index)
        if start == -1:
            out.append(code[index:])
            break
        end = code.find("}}", start)
        if end == -1:
            out.append(code[index:])
            break
        out.append(code[index:start])
        inner = code[start + 2 : end].strip()
        match = re.match(r"^([A-Za-z_][\w.]*)\s*\((.*)\)$", inner, re.S)
        if match:
            name = match.group(1)
            if name not in KNOWN_CONTEXT_FUNCTIONS:
                args = _split_arguments(match.group(2))
                inner = args[0] if args else "NULL"
        out.append("{{ " + inner + " }}")
        index = end + 2
    return "".join(out)


class Compiler:
    def __init__(self, manifest: dict, project_yml: dict) -> None:
        self.manifest = manifest
        self.vars: dict[str, Any] = dict(project_yml.get("vars") or {})
        self._models: dict[str, dict] = {}
        self._sources: dict[tuple[str, str], dict] = {}
        for unique_id, node in (manifest.get("nodes") or {}).items():
            if node.get("resource_type") in {"model", "seed", "snapshot"}:
                self._models[node.get("name", "")] = node
        for unique_id, node in (manifest.get("sources") or {}).items():
            self._sources[(node.get("source_name", ""), node.get("name", ""))] = node

        env = Environment(undefined=SoftUndefined, keep_trailing_newline=True, extensions=["jinja2.ext.do"])
        env.globals.update(
            {
                "ref": self._ref,
                "source": self._source,
                "var": self._var,
                "config": self._config,
                "is_incremental": lambda: False,
                "env_var": lambda name, default=None: default,
                "run_started_at": datetime.now,
                "exceptions": type("Exceptions", (), {"raise_compiler_error": staticmethod(lambda *a, **k: "")})(),
                "log": type("Log", (), {"info": staticmethod(lambda *a, **k: ""), "warning": staticmethod(lambda *a, **k: "")})(),
                "adapter": self._adapter(),
                "modules": type("Modules", (), {"datetime": datetime, "re": re, "itertools": __import__("itertools")})(),
                "flags": {},
            }
        )
        self.env = env

    # ------------------------------------------------------------- context
    @staticmethod
    def _relation(node: dict) -> str:
        database = node.get("database") or ""
        schema = node.get("schema") or ""
        alias = node.get("alias") or node.get("identifier") or node.get("name") or ""
        parts = [part for part in (database, schema, alias) if part]
        return '"' + '"."'.join(part.upper() for part in parts) + '"'

    def _ref(self, *args: Any) -> str:
        name = args[-1] if args else ""
        node = self._models.get(str(name))
        return self._relation(node) if node else "NULL"

    def _source(self, *args: Any) -> str:
        if len(args) >= 2:
            node = self._sources.get((str(args[0]), str(args[1])))
        else:
            node = next((v for k, v in self._sources.items() if k[1] == str(args[0])), None)
        return self._relation(node) if node else "NULL"

    def _var(self, name: str, default: Any = None) -> Any:
        return self.vars.get(name, default)

    @staticmethod
    def _config(*args: Any, **kwargs: Any) -> str:
        return ""

    @staticmethod
    def _adapter() -> Any:
        def dispatch(*args: Any, **kwargs: Any):
            return lambda *a, **k: "NULL"

        adapter = type(
            "Adapter",
            (),
            {
                "dispatch": staticmethod(dispatch),
                "quote": staticmethod(lambda value: f'"{value}"'),
                "get_relation": staticmethod(lambda *a, **k: None),
                "get_columns_in_relation": staticmethod(lambda *a, **k: []),
                "type": "snowflake",
            },
        )()
        return adapter

    # -------------------------------------------------------------- render
    def render(self, node: dict) -> str:
        code = node.get("raw_code") or node.get("compiled_code") or ""
        code = _rewrite_unknown_calls(code)
        template = self.env.from_string(code)
        return template.render(
            this=self._relation(node),
            target={
                "name": (self.manifest.get("metadata") or {}).get("target_name", "dev"),
                "schema": node.get("schema"),
                "database": node.get("database"),
            },
        )


def main() -> int:
    parser = argparse.ArgumentParser(description="Offline dbt compile untuk dbt Lineage Explorer")
    parser.add_argument("project_dir", help="folder proyek dbt (berisi target/manifest.json)")
    parser.add_argument("--out", default=None, help="folder output (default: <project_dir>/offline-target)")
    args = parser.parse_args()

    project_dir = Path(args.project_dir).expanduser().resolve()
    manifest_path = project_dir / "target" / "manifest.json"
    if not manifest_path.is_file():
        print(f"manifest.json tidak ditemukan: {manifest_path}", file=sys.stderr)
        return 1

    manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    project_file = project_dir / "dbt_project.yml"
    project_yml: dict = {}
    if project_file.is_file():
        import yaml

        project_yml = yaml.safe_load(project_file.read_text(encoding="utf-8-sig")) or {}

    compiler = Compiler(manifest, project_yml)
    rendered = 0
    failures: list[str] = []
    for unique_id, node in (manifest.get("nodes") or {}).items():
        if node.get("resource_type") != "model":
            continue
        try:
            compiled = compiler.render(node)
        except Exception as exc:  # noqa: BLE001
            failures.append(f"{node.get('name')}: {exc}")
            continue
        node["compiled_code"] = compiled
        node["compiled_path"] = f"target/compiled/{node.get('path', '')}"
        rendered += 1

    out_dir = Path(args.out).resolve() if args.out else project_dir / "offline-target"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    if project_file.is_file():
        shutil.copy2(project_file, out_dir / "dbt_project.yml")

    print(f"Model berhasil di-render: {rendered}")
    for failure in failures:
        print(f"  gagal: {failure}")
    print(f"Output: {out_dir / 'manifest.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
