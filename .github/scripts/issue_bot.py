#!/usr/bin/env python3
import hashlib
import json
import os
import re
import urllib.request
from datetime import datetime, timezone

API = os.environ.get("GITHUB_API_URL", "https://api.github.com")
REPO = os.environ["GITHUB_REPOSITORY"]
TOKEN = os.environ["GITHUB_TOKEN"]
EVENT_NAME = os.environ.get("EVENT_NAME", "")
EVENT_PATH = os.environ.get("GITHUB_EVENT_PATH", "")
EVENT = (
    json.load(open(EVENT_PATH))
    if EVENT_PATH and os.path.getsize(EVENT_PATH) > 0
    else {}
)

BUG_FIELDS = [
    "App name",
    "Android package name",
    "Morphe patch name",
    "App version installed",
    "Morphe patcher version",
    "Morphe patch bundle version",
    "APK download source and direct link",
    "Android version",
    "Device make and model",
    "What happened?",
    "What should have happened?",
    "Steps to reproduce",
    "Screenshot or screen recording (required)",
]

FEATURE_FIELDS = [
    "App name",
    "Android package name",
    "Feature requested",
    "Why is this useful?",
]

MEDIA = re.compile(
    r"https?://(?:github\.com/user-attachments/assets/|user-images\.githubusercontent\.com/|private-user-images\.githubusercontent\.com/|media\.githubusercontent\.com/)[^\s)]+",
    re.I,
)


def paginated(path):
  """Fetch every page from a GitHub list endpoint (up to GitHub's 100/page limit)."""
  results = []
  page = 1
  while True:
    separator = "&" if "?" in path else "?"
    batch = api(f"{path}{separator}per_page=100&page={page}")
    if not isinstance(batch, list):
      raise TypeError(f"Expected a paginated list from {path}")
    results.extend(batch)
    if len(batch) < 100:
      return results
    page += 1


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
  with urllib.request.urlopen(req, timeout=25) as r:
    raw = r.read()
    return json.loads(raw) if raw else {}


def section(body, name):
  m = re.search(
      r"(?ims)^###\s+" + re.escape(name) + r"\s*\n(.*?)(?=^###\s+|\Z)",
      body or "",
  )
  if not m:
    return ""
  v = m.group(1).strip()
  return "" if v.lower() in {"_no response_", "n/a", "none"} else v


def clean_line(text, max_len=None):
  text = re.sub(r"\s+", " ", text or "").strip()
  if max_len and len(text) > max_len:
    text = text[:max_len].rstrip(" .,;:-")
  return text


def short_desc(text, max_words=5):
  # Build a compact title fragment from the first meaningful sentence.
  text = re.sub(r"https?://\S+", "", text or "")
  text = re.sub(r"[\x60*_#>\[\]()]"," ",text)
  first_sentence = re.split(r"[\r\n.!?]+", text)[0]
  words = [w.strip(".,;:-—'\\\"") for w in first_sentence.split()]
  words = [w for w in words if w]
  return " ".join(words[:max_words])


def pkg(body):
  return clean_line(section(body, "Android package name")).lower()


def patch(body):
  return clean_line(section(body, "Morphe patch name")).lower()


def format_title(issue, issue_kind):
  body = issue.get("body", "")
  raw_title = re.sub(
      r"^(?:bug|feat|feature)\s*:\s*", "", issue.get("title", ""), flags=re.I
  )
  app = clean_line(section(body, "App name"), max_len=40) or "Unknown app"

  if issue_kind == "bug":
    desc = (
        short_desc(section(body, "What happened?"))
        or short_desc(section(body, "Morphe patch name"))
        or short_desc(raw_title)
        or "issue reported"
    )
    return f"bug: {app} - {desc}"

  if issue_kind == "feature":
    desc = (
        short_desc(section(body, "Feature requested"))
        or short_desc(raw_title)
        or "new feature request"
    )
    return f"feat: {app} - {desc}"

  return issue.get("title", "")


def missing(body, fields=BUG_FIELDS):
  out = [x for x in fields if not section(body, x)]
  if fields == BUG_FIELDS:
    source = section(body, "APK download source and direct link")
    if source and not re.search(r"https?://\S+", source):
      out.append("A direct URL to the APK source")
    if not MEDIA.search(body or ""):
      out.append("A GitHub screenshot/video attachment URL")
  return list(dict.fromkeys(out))


def labels(issue, add=(), remove=()):
  old = [x["name"] for x in issue.get("labels", [])]
  new = list(dict.fromkeys([x for x in old if x not in remove] + list(add)))
  if old != new:
    api(f"/issues/{issue['number']}", "PATCH", {"labels": new})


def comment(n, text):
  api(f"/issues/{n}/comments", "POST", {"body": text})


def kind(issue):
  names = {x["name"].lower() for x in issue.get("labels", [])}
  title = issue.get("title", "").lower()
  if "bug" in names or title.startswith("bug:"):
    return "bug"
  if "enhancement" in names or title.startswith("feat:"):
    return "feature"
  if "app-update" in names:
    return "app-update"
  return "other"


def handle(issue):
  t = kind(issue)
  if t in {"other", "app-update"}:
    return

  body = issue.get("body", "")
  title = format_title(issue, t)
  if title and issue.get("title") != title:
    api(f"/issues/{issue['number']}", "PATCH", {"title": title})

  if t == "feature":
    absent = missing(body, FEATURE_FIELDS)
    if absent:
      labels(issue, ["question"], [])
      key = hashlib.sha256("\n".join(absent).encode()).hexdigest()[:12]
      marker = "<!-- morphe-issue-bot:missing:" + key + " -->"
      comments = api(f"/issues/{issue['number']}/comments?per_page=100")
      if not any(marker in x.get("body", "") for x in comments):
        comment(
            issue["number"],
            "Please edit this feature request and add the missing information:\n\n"
            + "\n".join("- " + x for x in absent)
            + "\n\n"
            + marker,
        )
    else:
      labels(issue, [], ["question"])
    return

  absent = missing(body, BUG_FIELDS)
  if absent:
    labels(issue, ["question"], [])
    key = hashlib.sha256("\n".join(absent).encode()).hexdigest()[:12]
    marker = f"<!-- morphe-issue-bot:missing:{key} -->"
    comments = api(f"/issues/{issue['number']}/comments?per_page=100")
    if not any(marker in x.get("body", "") for x in comments):
      comment(
          issue["number"],
          "Please edit this report and add the missing required information:\n\n"
          + "\n".join("- " + x for x in absent)
          + "\n\nIf still incomplete after 7 days, it will be closed automatically.\n\n"
          + marker,
      )
  else:
    labels(issue, [], ["question"])

  p, pt = pkg(body), patch(body)
  if p and pt:
    all_issues = paginated("/issues?state=all&sort=updated&direction=desc")
    dup = [
        x
        for x in all_issues
        if x["number"] != issue["number"]
        and "pull_request" not in x
        and pkg(x.get("body", "")) == p
        and patch(x.get("body", "")) == pt
    ][:3]
    comments = api(f"/issues/{issue['number']}/comments?per_page=100")
    if dup and not any(
        "morphe-issue-bot:duplicate-suggestion" in x.get("body", "")
        for x in comments
    ):
      links = "\n".join(
          f"- #{x['number']}: {x['title']} — {x['html_url']}" for x in dup
      )
      comment(
          issue["number"],
          "Possible duplicates for the same app and patch:\n\n"
          + links
          + "\n\nIf one is the same problem, reply /duplicate #NUMBER. Similarity alone never closes an issue.\n\n<!-- morphe-issue-bot:duplicate-suggestion -->",
      )


def confirm(issue, c):
  m = re.fullmatch(r"/duplicate\s+#?(\d+)", c.get("body", "").strip(), re.I)
  if not m or c.get("user", {}).get("login") != issue.get("user", {}).get(
      "login"
  ):
    return
  n = int(m.group(1))
  if n == issue["number"]:
    return
  target = api(f"/issues/{n}")
  if pkg(issue.get("body", "")) != pkg(target.get("body", "")) or patch(
      issue.get("body", "")
  ) != patch(target.get("body", "")):
    return
  comment(
      issue["number"], f"Duplicate confirmed. Continue in #{n}: {target['html_url']}"
  )
  api(
      f"/issues/{issue['number']}",
      "PATCH",
      {"state": "closed", "state_reason": "duplicate"},
  )
  latest = api(f"/issues/{issue['number']}")
  labels(latest, ["duplicate"], ["question"])


def confirm_reactions():
  for issue in paginated("/issues?state=open"):
    if "pull_request" in issue or kind(issue) != "bug":
      continue
    for item in api(f"/issues/{issue['number']}/comments?per_page=100"):
      if "morphe-issue-bot:duplicate-suggestion" not in item.get("body", ""):
        continue
      reactions = api(f"/issues/comments/{item['id']}/reactions")
      reporter = issue.get("user", {}).get("login")
      if any(
          r.get("content") == "+1" and r.get("user", {}).get("login") == reporter
          for r in reactions
      ):
        matches = re.findall(r"(?m)^- #([0-9]+):", item.get("body", ""))
        if matches:
          confirm(
              issue,
              {"body": "/duplicate #" + matches[0], "user": {"login": reporter}},
          )
        break


def reconcile_existing():
  for issue in api("/issues?state=open&per_page=100"):
    if "pull_request" not in issue and kind(issue) in {"bug", "feature"}:
      handle(issue)


def stale():
  reconcile_existing()
  confirm_reactions()
  for issue in paginated("/issues?state=open&labels=question"):
    if (
        "pull_request" in issue
        or kind(issue) != "bug"
        or not missing(issue.get("body", ""))
    ):
      continue
    updated = datetime.fromisoformat(issue["updated_at"].replace("Z", "+00:00"))
    if (datetime.now(timezone.utc) - updated).total_seconds() < 604800:
      continue
    comment(
        issue["number"],
        "Closing because the required information was not added within 7 days. Submit a complete report if you still need help.",
    )
    api(
        f"/issues/{issue['number']}",
        "PATCH",
        {"state": "closed", "state_reason": "not_planned"},
    )
    latest = api(f"/issues/{issue['number']}")
    labels(latest, [], ["question"])


def main():
  if EVENT_NAME in {"schedule", "workflow_dispatch"}:
    stale()
    return
  if EVENT_NAME == "issues":

    action = EVENT.get("action", "")
    issue = EVENT.get("issue")
    if not issue or action == "closed":
      return
    handle(issue)
    return
  if EVENT_NAME == "issue_comment":
    issue = EVENT.get("issue")
    comment_data = EVENT.get("comment")
    if issue and comment_data:
      confirm(issue, comment_data)
    return


if __name__ == "__main__":
  main()
