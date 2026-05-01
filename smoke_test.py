"""Quick smoke tests for syntax, imports, and key API routes.

Run:
    ./.venv/bin/python smoke_test.py
"""

from __future__ import annotations

import ast
import importlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

SYNTAX_FILES = [
    "main.py",
    "auth.py",
    "schedules.py",
    "time_entries.py",
    "Payroll_preview.py",
    "db_models.py",
    "security.py",
]

IMPORT_MODULES = [
    "main",
    "db_models",
    "security",
    "tasks_exports",
    "forecast_service",
]

API_TESTS = [
    ("GET", "/healthz", None, 200),
]


def run_syntax_checks() -> None:
    print("[1/3] Syntax checks")
    for rel_path in SYNTAX_FILES:
        path = ROOT / rel_path
        source = path.read_text(encoding="utf-8")
        ast.parse(source, filename=rel_path)
        print(f"  OK  {rel_path}")


def run_import_checks() -> None:
    print("[2/3] Import checks")
    for module_name in IMPORT_MODULES:
        importlib.import_module(module_name)
        print(f"  OK  import {module_name}")


def run_api_checks() -> None:
    print("[3/3] API checks")
    from fastapi.testclient import TestClient

    import main

    client = TestClient(main.app)

    for method, path, payload, expected_status in API_TESTS:
        if method == "GET":
            response = client.get(path, params=payload)
        else:
            response = client.post(path, json=payload)

        if response.status_code != expected_status:
            raise RuntimeError(
                f"{method} {path} expected {expected_status}, got {response.status_code}: {response.text}"
            )

        print(f"  OK  {method} {path} -> {response.status_code}")


def main_entry() -> int:
    try:
        run_syntax_checks()
        run_import_checks()
        run_api_checks()
        print("Smoke tests passed.")
        return 0
    except Exception as exc:
        print(f"Smoke tests failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main_entry())
