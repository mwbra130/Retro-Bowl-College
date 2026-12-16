#!/usr/bin/env python3
"""Conservative issue title normalizer.

This bot never comments on issues, requests information, changes labels, or
closes reports. Reporters are not required to edit existing reports.
"""
import json
import os
import re
import urllib.request

API = os.environ.get("GITHUB_API_URL", "https://api.github.com")
REPO = os.environ["GITHUB_REPOSITORY"]
TOKEN = os.environ["GITHUB_TOKEN"]
EVENT_PATH = os.environ.get("GITHUB_EVENT_PATH", "")


def api(path, method="GET", data=None):
    raw = json.dumps(data).encode() if data is not None else None
    req = urllib.request.Request(
        API.rstrip("/") + "/repos/" + REPO + path,
        data=raw,
        method=method,
        headers={
            "Authorization": "Bearer " + TOKEN,
            "Accept": "application/vnd.github+json",
            "Content-Type": "application/json",
            "User-Agent": "morphe-issue-bot",
        },
    )
    with urllib.request.urlopen(req, timeout=25) as response:
        payload = response.read()
        return json.loads(payload) if payload else {}


def app_name(body):
    match = re.search(
        r"(?ims)^###\s+App name\s*\n(.*?)(?=^###\s+|\Z)",
        body or "",
    )
    if not match:
        return ""
    value = match.group(1).strip()
    return "" if value.lower() in {"_no response_", "n/a", "none"} else value


def main():
    if not EVENT_PATH or not os.path.isfile(EVENT_PATH):
        return
    with open(EVENT_PATH, encoding="utf-8") as event_file:
        event = json.load(event_file)

    issue = event.get("issue")
    if not issue or "pull_request" in issue:
        return

    name = app_name(issue.get("body", ""))
    if not name:
        return

    title = issue.get("title", "")
    if not re.match(r"^(bug|feat):\s+", title, re.I):
        return

    replacement = re.sub(r"Unknown app", name, title, count=1, flags=re.I)
    if replacement != title:
        api(f"/issues/{issue['number']}", "PATCH", {"title": replacement})


if __name__ == "__main__":
    main()
