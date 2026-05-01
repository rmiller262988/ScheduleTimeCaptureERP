#!/usr/bin/env python3
from __future__ import annotations

import argparse
import getpass
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PYTHON_IMPORTER = ROOT / "jira_import.py"
POWERSHELL_IMPORTER = ROOT / "jira_import.ps1"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Interactive launcher for Jira issue create/link workflows."
    )
    parser.add_argument(
        "--engine",
        choices=["auto", "python", "powershell"],
        default="auto",
        help="Importer engine to use.",
    )
    parser.add_argument(
        "--mode",
        choices=["create", "link", "both"],
        default="both",
        help="Whether to create issues, create links, or do both.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Pass dry-run through to the selected importer.",
    )
    parser.add_argument(
        "--no-prompt",
        action="store_true",
        help="Do not prompt; require values to be provided by args or environment.",
    )
    parser.add_argument("--base-url", default=os.environ.get("JIRA_BASE_URL", ""))
    parser.add_argument("--email", default=os.environ.get("JIRA_EMAIL", ""))
    parser.add_argument("--api-token", default=os.environ.get("JIRA_API_TOKEN", ""))
    parser.add_argument("--project-key", default=os.environ.get("JIRA_PROJECT_KEY", ""))
    parser.add_argument(
        "--story-points-field",
        default=os.environ.get("JIRA_STORY_POINTS_FIELD", ""),
    )
    parser.add_argument(
        "--external-id-field",
        default=os.environ.get("JIRA_EXTERNAL_ID_FIELD", ""),
    )
    parser.add_argument(
        "--sprint-plan-field",
        default=os.environ.get("JIRA_SPRINT_PLAN_FIELD", ""),
    )
    return parser.parse_args()


def prompt(
    label: str,
    current: str,
    secret: bool = False,
    required: bool = True,
    no_prompt: bool = False,
) -> str:
    if current:
        return current
    if no_prompt or not sys.stdin.isatty():
        if required:
            raise SystemExit(f"Missing required value in non-interactive mode: {label}")
        return ""
    suffix = f" [{current}]" if current else ""
    while True:
        if secret:
            value = getpass.getpass(f"{label}{suffix}: ")
        else:
            value = input(f"{label}{suffix}: ").strip()
        if value:
            return value
        if current:
            return current
        if not required:
            return ""
        print(f"{label} is required.")


def choose_engine(requested: str) -> str:
    if requested != "auto":
        return requested

    if shutil.which("pwsh"):
        print("Detected PowerShell and Python importers. Defaulting to python for portability.")
        return "python"
    return "python"


def build_env(args: argparse.Namespace) -> dict[str, str]:
    env = os.environ.copy()
    env["JIRA_BASE_URL"] = args.base_url
    env["JIRA_EMAIL"] = args.email
    env["JIRA_API_TOKEN"] = args.api_token
    env["JIRA_PROJECT_KEY"] = args.project_key
    if args.story_points_field:
        env["JIRA_STORY_POINTS_FIELD"] = args.story_points_field
    if args.external_id_field:
        env["JIRA_EXTERNAL_ID_FIELD"] = args.external_id_field
    if args.sprint_plan_field:
        env["JIRA_SPRINT_PLAN_FIELD"] = args.sprint_plan_field
    return env


def run_python(mode: str, dry_run: bool, env: dict[str, str]) -> int:
    command = [sys.executable, str(PYTHON_IMPORTER), mode]
    if dry_run:
        command.append("--dry-run")
    return subprocess.run(command, env=env, cwd=str(ROOT.parent.parent)).returncode


def run_powershell(mode: str, dry_run: bool, env: dict[str, str]) -> int:
    if not shutil.which("pwsh"):
        print("PowerShell was requested but pwsh is not installed.", file=sys.stderr)
        return 1
    command = ["pwsh", "-NoProfile", "-File", str(POWERSHELL_IMPORTER), mode]
    if dry_run:
        command.append("-DryRun")
    return subprocess.run(command, env=env, cwd=str(ROOT.parent.parent)).returncode


def main() -> int:
    args = parse_args()
    args.base_url = prompt("Jira Base URL", args.base_url, no_prompt=args.no_prompt)
    args.email = prompt("Jira Email", args.email, no_prompt=args.no_prompt)
    args.api_token = prompt(
        "Jira API Token",
        args.api_token,
        secret=True,
        no_prompt=args.no_prompt,
    )
    args.project_key = prompt("Jira Project Key", args.project_key, no_prompt=args.no_prompt)
    args.story_points_field = prompt(
        "Story Points Field ID",
        args.story_points_field,
        required=False,
        no_prompt=args.no_prompt,
    )
    args.external_id_field = prompt(
        "External ID Field ID",
        args.external_id_field,
        required=False,
        no_prompt=args.no_prompt,
    )
    args.sprint_plan_field = prompt(
        "Sprint Plan Field ID",
        args.sprint_plan_field,
        required=False,
        no_prompt=args.no_prompt,
    )

    engine = choose_engine(args.engine)
    env = build_env(args)
    runner = run_python if engine == "python" else run_powershell

    print(f"Using importer engine: {engine}")
    if args.mode in {"create", "both"}:
        print("Running create step...")
        create_code = runner("create", args.dry_run, env)
        if create_code != 0:
            return create_code

    if args.mode in {"link", "both"}:
        print("Running link step...")
        link_code = runner("link", args.dry_run, env)
        if link_code != 0:
            return link_code

    print("Jira import workflow completed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())