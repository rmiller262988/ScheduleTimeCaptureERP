#!/usr/bin/env python3
from __future__ import annotations

import argparse
import base64
import csv
import json
import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

DEFAULT_CREATE_CSV = "wf_401_507_bulk_create.csv"
DEFAULT_LINKS_CSV = "wf_401_507_links.csv"
DEFAULT_STATE_JSON = "jira_issue_key_map.json"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Create and link Jira issues from the generated WF-401..WF-507 CSV files."
    )
    parser.add_argument("command", choices=["create", "link"], help="Operation to run")
    parser.add_argument(
        "--base-url",
        default=os.environ.get("JIRA_BASE_URL", "").rstrip("/"),
        help="Jira base URL, e.g. https://your-org.atlassian.net",
    )
    parser.add_argument(
        "--email",
        default=os.environ.get("JIRA_EMAIL", ""),
        help="Jira account email for API auth",
    )
    parser.add_argument(
        "--api-token",
        default=os.environ.get("JIRA_API_TOKEN", ""),
        help="Jira API token",
    )
    parser.add_argument(
        "--project-key",
        default=os.environ.get("JIRA_PROJECT_KEY", ""),
        help="Jira project key, e.g. WF",
    )
    parser.add_argument(
        "--create-csv",
        default=str(Path(__file__).with_name(DEFAULT_CREATE_CSV)),
        help="Path to issue-create CSV file",
    )
    parser.add_argument(
        "--links-csv",
        default=str(Path(__file__).with_name(DEFAULT_LINKS_CSV)),
        help="Path to issue-link CSV file",
    )
    parser.add_argument(
        "--state-json",
        default=str(Path(__file__).with_name(DEFAULT_STATE_JSON)),
        help="Path to generated issue-key mapping JSON",
    )
    parser.add_argument(
        "--story-points-field",
        default=os.environ.get("JIRA_STORY_POINTS_FIELD", ""),
        help="Custom field id for story points, e.g. customfield_10016",
    )
    parser.add_argument(
        "--external-id-field",
        default=os.environ.get("JIRA_EXTERNAL_ID_FIELD", ""),
        help="Optional custom field id for external IDs",
    )
    parser.add_argument(
        "--sprint-plan-field",
        default=os.environ.get("JIRA_SPRINT_PLAN_FIELD", ""),
        help="Optional custom field id or supported text field for Sprint Plan",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print payloads without calling Jira",
    )
    return parser.parse_args()


def require(value: str, label: str) -> str:
    if not value:
        raise SystemExit(f"Missing required value: {label}")
    return value


def build_headers(email: str, api_token: str) -> dict[str, str]:
    auth = base64.b64encode(f"{email}:{api_token}".encode("utf-8")).decode("ascii")
    return {
        "Authorization": f"Basic {auth}",
        "Accept": "application/json",
        "Content-Type": "application/json",
    }


def adf_paragraph(text: str) -> dict[str, Any]:
    return {
        "type": "paragraph",
        "content": [{"type": "text", "text": text}],
    }


def text_to_adf(text: str) -> dict[str, Any]:
    blocks: list[dict[str, Any]] = []
    for raw_block in text.replace("\r\n", "\n").split("\n\n"):
        lines = [line.rstrip() for line in raw_block.split("\n") if line.strip()]
        if not lines:
            continue
        if all(line.startswith("- ") for line in lines):
            blocks.append(
                {
                    "type": "bulletList",
                    "content": [
                        {
                            "type": "listItem",
                            "content": [adf_paragraph(line[2:])],
                        }
                        for line in lines
                    ],
                }
            )
            continue
        blocks.extend(adf_paragraph(line) for line in lines)
    if not blocks:
        blocks.append(adf_paragraph(text))
    return {"type": "doc", "version": 1, "content": blocks}


def request_json(
    method: str,
    url: str,
    headers: dict[str, str],
    payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request) as response:
            raw = response.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        details = exc.read().decode("utf-8", errors="replace")
        raise SystemExit(f"Jira API error {exc.code} for {url}: {details}") from exc


def build_issue_payload(
    row: dict[str, str],
    project_key: str,
    story_points_field: str,
    external_id_field: str,
    sprint_plan_field: str,
) -> dict[str, Any]:
    fields: dict[str, Any] = {
        "project": {"key": project_key},
        "summary": row["Summary"],
        "issuetype": {"name": row["Issue Type"]},
        "description": text_to_adf(row["Description"]),
        "labels": [label.strip() for label in row["Labels"].split(",") if label.strip()],
        "priority": {"name": row["Priority"]},
    }
    if story_points_field:
        fields[story_points_field] = int(row["Story Points"])
    if external_id_field:
        fields[external_id_field] = row["External ID"]
    if sprint_plan_field:
        fields[sprint_plan_field] = row["Sprint Plan"]
    else:
        dependency = row.get("Dependency Notes", "").strip()
        if dependency:
            fields["description"] = text_to_adf(
                f"{row['Description']}\n\nPlanning Notes:\n"
                f"- External ID: {row['External ID']}\n"
                f"- Sprint Plan: {row['Sprint Plan']}\n"
                f"- Dependency Notes: {dependency}"
            )
    return {"fields": fields}


def load_csv(path: str) -> list[dict[str, str]]:
    with open(path, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def save_state(path: str, payload: dict[str, str]) -> None:
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, sort_keys=True)
        handle.write("\n")


def load_state(path: str) -> dict[str, str]:
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def run_create(args: argparse.Namespace) -> None:
    base_url = require(args.base_url, "--base-url or JIRA_BASE_URL")
    email = require(args.email, "--email or JIRA_EMAIL")
    api_token = require(args.api_token, "--api-token or JIRA_API_TOKEN")
    project_key = require(args.project_key, "--project-key or JIRA_PROJECT_KEY")
    rows = load_csv(args.create_csv)
    headers = build_headers(email, api_token)
    issue_map: dict[str, str] = {}

    for row in rows:
        payload = build_issue_payload(
            row,
            project_key,
            args.story_points_field,
            args.external_id_field,
            args.sprint_plan_field,
        )
        if args.dry_run:
            print(json.dumps(payload, indent=2))
            issue_map[row["External ID"]] = f"DRYRUN-{row['External ID']}"
            continue
        response = request_json("POST", f"{base_url}/rest/api/3/issue", headers, payload)
        issue_key = str(response["key"])
        issue_map[row["External ID"]] = issue_key
        print(f"Created {row['External ID']} -> {issue_key}")

    save_state(args.state_json, issue_map)
    print(f"Saved issue key map to {args.state_json}")


def run_link(args: argparse.Namespace) -> None:
    base_url = require(args.base_url, "--base-url or JIRA_BASE_URL")
    email = require(args.email, "--email or JIRA_EMAIL")
    api_token = require(args.api_token, "--api-token or JIRA_API_TOKEN")
    issue_map = load_state(args.state_json)
    rows = load_csv(args.links_csv)
    headers = build_headers(email, api_token)

    for row in rows:
        inward = issue_map[row["Source External ID"]]
        outward = issue_map[row["Destination External ID"]]
        payload = {
            "type": {"name": row["Link Type"]},
            "inwardIssue": {"key": inward},
            "outwardIssue": {"key": outward},
            "comment": text_to_adf(row.get("Notes", "")),
        }
        if args.dry_run:
            print(json.dumps(payload, indent=2))
            continue
        request_json("POST", f"{base_url}/rest/api/3/issueLink", headers, payload)
        print(f"Linked {inward} {row['Link Type']} {outward}")


def main() -> None:
    args = parse_args()
    if args.command == "create":
        run_create(args)
    else:
        run_link(args)


if __name__ == "__main__":
    main()
