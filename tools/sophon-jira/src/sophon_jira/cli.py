"""Sophon Jira Server 7.10 client."""
import argparse
import getpass
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit, quote
from urllib.request import build_opener, HTTPRedirectHandler, Request

HOST = "https://jira.transwarp.io"
API = "/rest/api/2/"
AGILE = "/rest/agile/1.0/"
SECRET = ["application", "sophon-jira", "host", HOST]
FIELDS = "summary,description,status,priority,issuetype,components,fixVersions,assignee,reporter,attachment,issuelinks,updated"


class Error(Exception):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def keyring(action, value=None):
    if not shutil.which("secret-tool"):
        raise Error("Install libsecret-tools and unlock your Linux keyring.")
    cmd = ["secret-tool", action]
    if action == "store":
        cmd += ["--label=Sophon Jira session"]
    result = subprocess.run(cmd + SECRET, input=value, capture_output=True, text=True, timeout=30)
    if result.returncode:
        raise Error("Check the Linux keyring and run jira login in your own terminal.")
    return result.stdout.strip()


def session(value):
    if not re.fullmatch(r"[a-zA-Z0-9._~-]{8,512}", value):
        raise Error("Expected only the Jira JSESSIONID value.")
    return value


def login(browser):
    if not sys.stdin.isatty():
        raise Error("Run login in your own interactive terminal.")
    if not browser:
        return session(getpass.getpass("Jira JSESSIONID value (hidden): ").strip())
    try:
        from playwright.sync_api import sync_playwright, Error as BrowserError
    except ImportError:
        raise Error("Reinstall the Jira CLI with uv as described in README.md.")
    try:
        with sync_playwright() as p:
            chromium = p.chromium.launch(channel="chrome", headless=False, chromium_sandbox=True)
            context = chromium.new_context()
            context.new_page().goto(HOST, wait_until="commit")
            input("Complete SSO in the new window, then press Enter here. ")
            cookies = context.cookies(HOST + API + "myself")
            return session(next((c["value"] for c in cookies if c["name"] == "JSESSIONID"), ""))
    except BrowserError:
        raise Error("Chrome login failed. Check your graphical session or use jira login.") from None


class Jira:
    def __init__(self, token=None):
        self.token = token
        self.opener = build_opener(NoRedirect())

    def request(self, path, method="GET", data=None, *, query=None, output=None, upload=None):
        url = HOST + path
        if query:
            url += "?" + urlencode(query)
        headers = {"Accept": "*/*" if output else "application/json"}
        if self.token:
            headers["Cookie"] = "JSESSIONID=" + session(self.token)
        if upload:
            boundary = secrets.token_hex(24)
            name = re.sub(r'[\x00-\x1f"\\]', "_", upload.name)
            headers["Content-Type"] = "multipart/form-data; boundary=" + boundary
            headers["X-Atlassian-Token"] = "no-check"
            data = (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{name}"\r\n'
                    'Content-Type: application/octet-stream\r\n\r\n').encode() + upload.read_bytes() + f'\r\n--{boundary}--\r\n'.encode()
        elif data is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(data).encode()
        req = Request(url, data=data, headers=headers, method=method)
        try:
            response = self.opener.open(req, timeout=30)
        except HTTPError as e:
            with e:
                if e.code == 401 or 300 <= e.code < 400:
                    raise Error("Jira requested login or redirected. Run jira login again.")
                detail = {}
                if e.headers.get_content_type() == "application/json":
                    try:
                        body = json.load(e)
                        detail = {k: body[k] for k in ("errors", "errorMessages") if k in body}
                    except ValueError:
                        pass
                raise Error(f"Jira HTTP {e.code} {json.dumps(detail)}")
        with response as r:
            if r.status == 204:
                return {"status": 204}
            if r.headers.get_content_type() == "text/html":
                raise Error("Unexpected HTML. Check Jira SSO and sign in again.")
            if output:
                with tempfile.NamedTemporaryFile(dir=output.parent) as f:
                    shutil.copyfileobj(r, f)
                    f.flush()
                    os.link(f.name, output)
                return {"saved": str(output)}
            raw = r.read()
            return json.loads(raw) if raw else {"status": r.status}


def issue_key(value):
    if not re.fullmatch(r"[A-Z][A-Z0-9_]*-[1-9][0-9]*", value.upper()):
        raise argparse.ArgumentTypeError("Expected an issue key such as AIP-123")
    return value.upper()


def number(value):
    if not re.fullmatch(r"[1-9][0-9]*", value):
        raise argparse.ArgumentTypeError("Expected a positive ID")
    return int(value)


def parser():
    root = argparse.ArgumentParser(description=__doc__)
    commands = root.add_subparsers(dest="cmd", required=True)

    def add(name, help_text, *args, write=False, paged=False):
        p = commands.add_parser(name, help=help_text)
        for arg in args:
            p.add_argument(arg, type=issue_key if arg in ("key", "other") else number if arg.endswith("_id") else str)
        if write:
            p.add_argument("--apply", action="store_true", help="send this change (default previews JSON)")
        if paged:
            p.add_argument("--start", type=int, default=0)
            p.add_argument("--limit", type=number, default=25)
        return p

    add("login", "verify a Jira session and save to Linux keyring").add_argument("--browser", action="store_true")
    add("logout", "forget the local session")
    add("whoami", "verify the current account")
    add("project", "list Sophon types, components and versions")
    add("fields", "show create fields and choices", "type")
    add("edit-fields", "show issue edit metadata", "key")
    add("users", "search assignable AIP users", "username")
    add("search", "run JQL (defaults to AIP)", paged=True).add_argument("jql", nargs="?", default="project = AIP ORDER BY updated DESC")
    add("view", "read issue details", "key").add_argument("--all", action="store_true")
    for name in ("comments", "worklogs", "sprints"):
        add(name, "list " + name, "board_id" if name == "sprints" else "key", paged=True)
    for name in ("create", "update"):
        create = name == "create"
        p = add(name, name + " an issue", *([] if create else ["key"]), write=True)
        if create:
            p.add_argument("--type", required=True)
            p.add_argument("--parent", type=issue_key)
        p.add_argument("--summary", required=create)
        for flag in ("priority", "assignee", "reporter", "description"):
            p.add_argument("--" + flag)
        for flag in ("component", "fix-version"):
            p.add_argument("--" + flag, action="append", help="repeat to set the full list")
        p.add_argument("--extra", help="additional Jira fields as JSON, e.g. customfield_12345")
    add("comment", "add a comment", "key", "body", write=True)
    add("assign", "assign by username, me or - for unassigned", "key", "username", write=True)
    add("transitions", "list available transitions", "key")
    add("transition", "change status", "key", "transition_id", write=True).add_argument("--fields", help="JSON fields")
    add("worklog", "log time such as 1h 30m", "key", "duration", write=True).add_argument("--comment")
    add("link-types", "list available link types")
    add("link", "link two issues using the outward relation", "key", "type", "other", write=True)
    add("mr", "link a GitLab MR URL or local glab MR number", "key", "merge_request", write=True)
    add("links", "show remote links", "key")
    add("upload", "attach a file", "key", "file", write=True)
    add("download", "download by attachment ID to a new path", "attachment_id", "output")
    add("boards", "list AIP boards", paged=True)
    add("sprint", "read sprint details", "sprint_id")
    add("sprint-issues", "list issues in sprint", "sprint_id", paged=True)
    for name in ("sprint-create", "sprint-update"):
        create = name == "sprint-create"
        p = add(name, name.replace("-", " "), "board_id" if create else "sprint_id", write=True)
        p.add_argument("--name", required=create)
        p.add_argument("--start-date")
        p.add_argument("--end-date")
        if not create:
            p.add_argument("--state", choices=("active", "closed"))
    for name in ("sprint-move", "backlog"):
        p = add(name, "move issues to " + ("backlog" if name == "backlog" else "sprint"),
                *(["sprint_id"] if name == "sprint-move" else []), write=True)
        p.add_argument("issues", nargs="+", type=issue_key)
    return root


def obj(value):
    data = json.loads(value or "{}")
    if not isinstance(data, dict):
        raise Error("Expected a JSON object.")
    return data


def content(value):
    return sys.stdin.read() if value == "-" else value


def fields(a, me):
    out = obj(a.extra)
    if {"project", "issuetype", "parent"} & out.keys():
        raise Error("Use dedicated project/type/parent settings.")
    if a.cmd == "create":
        out.update(project={"key": "AIP"}, issuetype={"name": a.type})
        if a.parent:
            out["parent"] = {"key": a.parent}
    for k in ("summary", "description"):
        if getattr(a, k) is not None:
            out[k] = content(getattr(a, k)) if k == "description" else a.summary
    for k in ("priority", "assignee", "reporter"):
        v = getattr(a, k)
        if v:
            out[k] = {"name": me if k != "priority" and v == "me" else v}
    for k, values in (("components", a.component), ("fixVersions", a.fix_version)):
        if values:
            out[k] = [{"name": x} for x in values]
    if not out:
        raise Error("Specify at least one field to update.")
    return out


def mr_url(value):
    if value.isdecimal():
        cmd = ["glab", "mr", "view", value, "--output", "json"]
        value = json.loads(subprocess.check_output(cmd, timeout=30))["web_url"]
    u = urlsplit(value)
    if (u.scheme != "https" or not u.hostname or u.username is not None or u.query or u.fragment
            or not re.fullmatch(r"/[^\s]+/merge_requests/\d+/?", u.path)):
        raise Error("Use an HTTPS GitLab merge request URL without credentials or query parameters.")
    return value.rstrip("/")


def run(a):
    c = a.cmd
    if c == "logout":
        keyring("clear")
        return {"forgotten": True}
    if c == "project":
        project = Jira().request(API + "project/AIP")
        return {k: [x["name"] for x in project[k]] for k in ("issueTypes", "components", "versions")}
    preview = getattr(a, "apply", True) is False
    token = None if preview else login(a.browser) if c == "login" else keyring("lookup")
    jira = Jira(token)
    get = jira.request
    me = "me"
    if not preview:
        me = get(API + "myself").get("name")
        if not me or me == "anonymous":
            raise Error("No authenticated Jira username. Check your SSO login.")
        if c == "login":
            keyring("store", token)
        if c in ("login", "whoami"):
            return {"name": me}

    def send(path, data, method="POST", upload=None):
        if preview:
            return {"preview": True, "method": method, "path": path, "body": data,
                    "file": str(upload) if upload else None}
        return get(path, method, data, upload=upload)

    page = {"startAt": a.start, "maxResults": a.limit} if hasattr(a, "start") else {}
    issue = API + "issue/" + getattr(a, "key", "")
    sprint = AGILE + "sprint/" + str(getattr(a, "sprint_id", ""))
    if c == "fields":
        meta = get(API + "issue/createmeta", query={"projectKeys": "AIP", "issuetypeNames": a.type,
                                                   "expand": "projects.issuetypes.fields"})
        for project in meta["projects"]:
            for kind in project["issuetypes"]:
                if kind["name"] == a.type:
                    return {k: {"name": v["name"], "required": v.get("required"),
                                "default": v.get("hasDefaultValue"),
                                "choices": [x.get("name", x.get("value", x.get("id"))) if isinstance(x, dict) else x
                                            for x in v.get("allowedValues", [])]}
                            for k, v in kind["fields"].items()}
        raise Error("Unknown issue type or missing AIP create permission.")
    if c == "users":
        users = get(API + "user/assignable/search", query={"project": "AIP", "username": a.username})
        return [{k: u.get(k) for k in ("name", "displayName")} for u in users]
    if c == "search":
        return get(API + "search", query=dict(page, jql=a.jql, fields="summary,status,assignee,priority,updated"))
    if c == "view":
        return get(issue, query={"fields": "*all" if a.all else FIELDS})
    if c in ("comments", "worklogs"):
        return get(issue + "/" + c[:-1], query=page)
    if c == "edit-fields":
        return get(issue + "/editmeta")
    if c in ("create", "update"):
        body = {"fields": fields(a, me)}
        if c == "create":
            result = send(API + "issue", body)
            if "key" in result:
                result["url"] = HOST + "/browse/" + result["key"]
            return result
        return send(issue, body, "PUT")
    if c == "comment":
        return send(issue + "/comment", {"body": content(a.body)})
    if c == "assign":
        user = {"me": me, "-": None}.get(a.username, a.username)
        return send(issue + "/assignee", {"name": user}, "PUT")
    if c == "transitions":
        return get(issue + "/transitions", query={"expand": "transitions.fields"})
    if c == "transition":
        return send(issue + "/transitions", {"transition": {"id": str(a.transition_id)}, "fields": obj(a.fields)})
    if c == "worklog":
        return send(issue + "/worklog", {"timeSpent": a.duration, "comment": a.comment or ""})
    if c == "link-types":
        return get(API + "issueLinkType")
    if c == "link":
        return send(API + "issueLink", {"type": {"name": a.type}, "inwardIssue": {"key": a.key},
                                        "outwardIssue": {"key": a.other}})
    if c == "links":
        return get(issue + "/remotelink")
    if c == "mr":
        url = mr_url(a.merge_request)
        return send(issue + "/remotelink", {"globalId": url, "object": {"url": url, "title": "GitLab MR !" + url.split("/")[-1]}})
    if c == "upload":
        file = Path(a.file)
        if not file.is_file():
            raise Error("Select a regular file.")
        return send(issue + "/attachments", None, upload=file)
    if c == "download":
        item = get(API + "attachment/" + str(a.attachment_id))
        name = quote(item["filename"], safe="")
        if name in ("", ".", ".."):
            raise Error("Invalid filename.")
        return get(f"/secure/attachment/{a.attachment_id}/{name}", output=Path(a.output))
    if c == "boards":
        return get(AGILE + "board", query=dict(page, projectKeyOrId="AIP"))
    if c == "sprints":
        return get(AGILE + f"board/{a.board_id}/sprint", query=page)
    if c == "sprint":
        return get(sprint)
    if c == "sprint-issues":
        return get(sprint + "/issue", query=dict(page, fields="summary,status,assignee"))
    if c in ("sprint-create", "sprint-update"):
        data = {k: v for k, v in {"name": a.name, "startDate": a.start_date, "endDate": a.end_date,
                                   "state": getattr(a, "state", None), "originBoardId": getattr(a, "board_id", None)}.items()
                if v is not None}
        if not data:
            raise Error("Specify sprint fields to change.")
        return send(AGILE + "sprint" if c == "sprint-create" else sprint, data)
    if c in ("sprint-move", "backlog"):
        return send(sprint + "/issue" if c == "sprint-move" else AGILE + "backlog/issue", {"issues": a.issues})
    raise Error("Unsupported command.")


def main():
    args = parser().parse_args()
    try:
        print(json.dumps(run(args), indent=2))
    except (Error, OSError, ValueError, KeyError, EOFError, subprocess.SubprocessError) as exc:
        print(f"jira: {exc}", file=sys.stderr)
        if getattr(args, "apply", False):
            print("Verify Jira state before retrying a write.", file=sys.stderr)
        sys.exit(1)
