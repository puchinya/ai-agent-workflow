from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit
from unittest.mock import patch

ROOT = __import__("pathlib").Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runtime"))

from p_ases import github_snapshot
from p_ases.github import GitHub, GitHubError, ReadOnlyGitHub
from p_ases.github_snapshot import MappedRow, Unit, bound, combined_read, unit_of
from p_ases.phases import PhaseError, resolve_issue_kind
from p_ases.verification_reads import same_evidence


class FakeGitHub(GitHub):
    def __init__(self, responses):
        super().__init__("owner/repo")
        self.responses = list(responses)
        self.calls = []

    def request(self, method, endpoint, payload=None):
        self.calls.append((method, endpoint, payload))
        return self.responses.pop(0)


def sha(number):
    return f"{number:040x}"


class GitHubServer:
    """Synthetic GitHub state behind the ``gh`` process boundary.

    REST and GraphQL answers are rendered separately from one state, as GitHub
    does. Tests replace ``p_ases.github.subprocess.run`` with ``run``.
    """

    REPO = "owner/repo"
    API = "https://api.github.com/repos/owner/repo"
    WEB = "https://github.com/owner/repo"
    TIME = "2026-12-01T00:00:{:02d}Z"

    def __init__(self):
        self.owner = {"login": "owner", "id": 1, "type": "User"}
        self.bot = {"login": "helper[bot]", "id": 2, "type": "Bot"}
        self.issues = {7: self.issue(7, labels=["kind:single", "phase:design"]), 8: self.issue(8, state="closed")}
        self.comments = {7: [self.comment(101, "one"), self.comment(102, "two\n\r\nthree", user=self.bot)],
                         8: [], 9: [self.comment(301, "conversation")]}
        self.pulls = {9: self.pull(9), 10: self.pull(10, merged=True, head="old")}
        self.branches = {"main": sha(1), "feature/work": sha(9)}
        self.jobs = {run["id"]: {**{key: run[key] for key in (
            "id", "name", "head_sha", "status", "conclusion", "started_at", "completed_at")},
            "run_id": 5, "run_attempt": 1, "created_at": self.TIME.format(1),
            "check_run_url": f"{self.API}/check-runs/{run['id']}"} for run in self.pulls[9]["runs"]}
        self.calls, self.before, self.graphql_result, self.direct_change = [], None, None, {}
        self.unchanged, self.protection, self.rules = 0, None, []

    def issue(self, number, *, state="open", labels=(), parent=None, children=0):
        return {"number": number, "state": state, "title": f"Issue {number}", "body": f"body {number}\r\n",
                "labels": list(labels), "user": self.owner, "updated": 1, "parent": parent, "children": children}

    @staticmethod
    def label_order(names):
        """REST lists labels in the order of their creation, which is not the order of their names."""
        created = ("enhancement", "phase:requirements", "phase:design", "phase:ready", "kind:single")
        return sorted(names, key=lambda name: (created.index(name) if name in created else len(created), name))

    def comment(self, identifier, body, *, user=None):
        return {"id": identifier, "body": body, "user": user or self.owner, "updated": 2}

    def run_row(self, identifier, head, *, status="completed", conclusion="success"):
        done = status == "completed"
        return {"id": identifier, "name": f"check {identifier}", "head_sha": head, "status": status,
                "conclusion": conclusion if done else None, "started_at": self.TIME.format(3),
                "completed_at": self.TIME.format(4) if done else None}

    def pull(self, number, *, merged=False, head="feature/work"):
        tip = sha(number)
        return {"number": number, "merged": merged, "state": "closed" if merged else "open", "draft": False,
                "title": f"Pull {number}", "body": "Closes #7", "user": self.owner, "head": head, "head_sha": tip,
                "base": "main", "base_sha": sha(1), "mergeable": None if merged else True,
                "mergeable_state": "unknown" if merged else "clean", "merge_commit_sha": sha(number + 100),
                "files": [("a.py", "modified", None), ("new.py", "renamed", "old.py"), ("gone.py", "removed", None)],
                "commits": [(sha(number + 50), [sha(1)], "first"), (tip, [sha(number + 50)], "second\n\nbody")],
                "reviews": [{"id": 70 + number, "state": "COMMENTED", "body": "looks fine", "user": self.owner,
                             "commit": tip}],
                "runs": [self.run_row(500 + number, tip), self.run_row(520 + number, tip)], "updated": 5}

    # REST

    def rest_repository(self):
        return {"id": 77, "name": "repo", "full_name": self.REPO, "private": False, "default_branch": "main",
                "owner": dict(self.owner), "html_url": self.WEB, "url": self.API, "node_id": "R",
                "permissions": {"admin": True}, "open_issues_count": 3}

    def rest_issue(self, number):
        row = self.issues[number]
        return {"id": 1000 + number, "number": number, "state": row["state"], "title": row["title"],
                "body": row["body"] or None, "html_url": f"{self.WEB}/issues/{number}",
                "url": f"{self.API}/issues/{number}", "repository_url": self.API,
                "created_at": self.TIME.format(0), "updated_at": self.TIME.format(row["updated"]),
                "closed_at": self.TIME.format(9) if row["state"] == "closed" else None, "user": row["user"],
                "comments": len(self.comments[number]), "labels": [{"name": name, "color": "fff"}
                                                                   for name in self.label_order(row["labels"])],
                "state_reason": "completed" if row["state"] == "closed" else None,
                "sub_issues_summary": {"total": row["children"], "completed": 0, "percent_completed": 0},
                **({"parent_issue_url": f"https://api.github.com/repos/{row['parent'][0]}/issues/{row['parent'][1]}"}
                   if row["parent"] else {})}

    def rest_comment(self, number, row):
        return {"id": row["id"], "body": row["body"], "html_url": f"{self.WEB}/issues/{number}#issuecomment-{row['id']}",
                "url": f"{self.API}/issues/comments/{row['id']}", "issue_url": f"{self.API}/issues/{number}",
                "created_at": self.TIME.format(2), "updated_at": self.TIME.format(row["updated"]),
                "author_association": "OWNER", "user": row["user"], "node_id": f"C{row['id']}"}

    def rest_pull(self, number, *, listed=False):
        row = self.pulls[number]
        side = lambda name: {"ref": row[name], "sha": row[f"{name}_sha"], "label": f"owner:{row[name]}",
                             "repo": self.rest_repository()}
        value = {"id": 2000 + number, "number": number, "state": row["state"], "draft": row["draft"],
                 "title": row["title"], "body": row["body"] or None, "html_url": f"{self.WEB}/pull/{number}",
                 "url": f"{self.API}/pulls/{number}", "created_at": self.TIME.format(0),
                 "updated_at": self.TIME.format(row["updated"]),
                 "closed_at": self.TIME.format(9) if row["state"] == "closed" else None,
                 "merged_at": self.TIME.format(9) if row["merged"] else None, "user": row["user"],
                 "head": side("head"), "base": side("base"), "merge_commit_sha": row["merge_commit_sha"]}
        return value if listed else {
            **value, "merged": row["merged"], "merged_by": self.owner if row["merged"] else None,
            "mergeable": row["mergeable"], "mergeable_state": row["mergeable_state"], "changed_files": 3}

    def rest_run(self, row):
        return {**row, "app": {"id": 15368, "slug": "github-actions", "name": "GitHub Actions"},
                "details_url": f"{self.WEB}/runs/{row['id']}", "html_url": f"{self.WEB}/runs/{row['id']}",
                "pull_requests": []}

    def commits(self):
        rows = [row for pull in self.pulls.values() for row in pull["commits"]]
        return {row[0]: row for row in [*rows, *((pull["merge_commit_sha"], [sha(1)], "merge")
                                                 for pull in self.pulls.values() if pull["merged"])]}

    def rest(self, endpoint):
        """Return a REST response, or None for 404."""
        path, _mark, query = endpoint.removeprefix("repos/owner/repo").partition("?")
        options = {key: values[0] for key, values in parse_qs(query).items()}
        page = lambda rows: rows[(int(options["page"]) - 1) * 100:int(options["page"]) * 100]
        parts = path.strip("/").split("/") if path else []
        if endpoint == "user":
            return dict(self.owner)
        if not parts:
            return self.rest_repository()
        try:
            if parts[0] == "branches" and len(parts) == 3:
                return self.protection
            if parts[:2] == ["rules", "branches"]:
                return page(self.rules)
            if parts[0] == "branches":
                name = parts[1].replace("%2F", "/")
                return {"name": name, "commit": {"sha": self.branches[name]}, "protected": name == "main"}
            if parts[:2] == ["issues", "comments"]:
                for number, rows in self.comments.items():
                    for row in rows:
                        if row["id"] == int(parts[2]):
                            return {**self.rest_comment(number, row), **self.direct_change}
                return None
            if parts[0] == "issues" and len(parts) == 2:
                return self.rest_issue(int(parts[1]))
            if parts[0] == "issues":
                return page([self.rest_comment(int(parts[1]), row) for row in self.comments[int(parts[1])]])
            if parts == ["pulls"]:
                head = options["head"].split(":", 1)[1]
                return page([self.rest_pull(number, listed=True) for number in sorted(self.pulls, reverse=True)
                             if self.pulls[number]["head"] == head and self.pulls[number]["base"] == options["base"]])
            if parts[0] == "pulls" and len(parts) == 2:
                return self.rest_pull(int(parts[1]))
            if parts[0] == "pulls":
                row = self.pulls[int(parts[1])]
                return page({
                    "files": [{"filename": name, "status": status, "additions": 1, "deletions": 0, "patch": "@@",
                               **({"previous_filename": old} if old else {})} for name, status, old in row["files"]],
                    "commits": [{"sha": oid, "commit": {"message": text, "author": {"name": "x"}},
                                 "parents": [{"sha": parent} for parent in parents]}
                                for oid, parents, text in row["commits"]],
                    "reviews": [{"id": item["id"], "state": item["state"], "body": item["body"],
                                 "html_url": f"{self.WEB}/r{item['id']}", "submitted_at": self.TIME.format(6),
                                 "author_association": "OWNER", "commit_id": item["commit"], "user": item["user"]}
                                for item in row["reviews"]]}[parts[2]])
            runs = [run for pull in self.pulls.values() for run in pull["runs"]]
            if parts[0] == "check-runs":
                return next((self.rest_run(run) for run in runs if run["id"] == int(parts[1])), None)
            if parts[0] == "commits":
                rows = [self.rest_run(run) for run in reversed(runs) if run["head_sha"] == parts[1]]
                return {"total_count": len(rows), "check_runs": page(rows)}
            if parts[:2] == ["git", "commits"]:
                oid, parents, text = self.commits()[parts[2]]
                return {"sha": oid, "message": text, "tree": {"sha": sha(4242)}, "verification": {},
                        "parents": [{"sha": parent} for parent in parents]}
            if parts[:2] == ["actions", "jobs"]:
                return self.jobs[int(parts[2])]
        except KeyError:
            return None
        raise AssertionError(endpoint)

    # GraphQL

    @staticmethod
    def actor(user):
        if user is None:
            return None
        login = {"Copilot": "copilot-swe-agent"}.get(user["login"], user["login"].removesuffix("[bot]"))
        return {"__typename": user["type"], "login": login, "databaseId": user["id"]}

    @staticmethod
    def connection(rows, cursor=None, size=100):
        start = int(cursor or 0)
        return {"totalCount": len(rows), "nodes": rows[start:start + size],
                "pageInfo": {"hasNextPage": start + size < len(rows), "endCursor": str(start + size)}}

    def graph_repository(self):
        return {"databaseId": 77, "name": "repo", "nameWithOwner": self.REPO, "isPrivate": False, "url": self.WEB,
                "defaultBranchRef": {"name": "main"}, "owner": self.actor(self.owner)}

    def graph_comments(self, number, cursor=None):
        return self.connection([{
            "databaseId": row["id"], "body": row["body"], "url": f"{self.WEB}/issues/{number}#issuecomment-{row['id']}",
            "createdAt": self.TIME.format(2), "updatedAt": self.TIME.format(row["updated"]),
            "authorAssociation": "OWNER", "author": self.actor(row["user"])} for row in self.comments[number]], cursor)

    def graph_issue(self, number, cursor=None):
        if number in self.pulls:
            return {"__typename": "PullRequest", "number": number, "comments": self.graph_comments(number, cursor)}
        row = self.issues[number]
        return {"__typename": "Issue", "databaseId": 1000 + number, "number": number, "state": row["state"].upper(),
                "title": row["title"], "body": row["body"], "url": f"{self.WEB}/issues/{number}",
                "createdAt": self.TIME.format(0), "updatedAt": self.TIME.format(row["updated"]),
                "closedAt": self.TIME.format(9) if row["state"] == "closed" else None,
                "author": self.actor(row["user"]),
                "parent": {"number": row["parent"][1], "repository": {"nameWithOwner": row["parent"][0]}}
                if row["parent"] else None, "subIssuesSummary": {"total": row["children"]},
                "labels": self.connection([{"name": name} for name in (
                    self.label_order(row["labels"]) if self.ordered else reversed(self.label_order(row["labels"])))]),
                "comments": self.graph_comments(number, cursor)}

    def graph_commit(self, oid, runs=()):
        _oid, parents, text = self.commits()[oid]
        return {"__typename": "Commit", "oid": oid, "message": text, "tree": {"oid": sha(4242)},
                "parents": self.connection([{"oid": parent} for parent in parents]),
                "checkSuites": self.connection([{
                    "app": {"databaseId": 15368, "slug": "github-actions"}, "checkRuns": self.connection([{
                        "databaseId": run["id"], "name": run["name"], "status": run["status"].upper(),
                        "conclusion": run["conclusion"] and run["conclusion"].upper(),
                        "startedAt": run["started_at"], "completedAt": run["completed_at"],
                        "detailsUrl": f"{self.WEB}/runs/{run['id']}"} for run in runs])}])}

    def graph_pull(self, number):
        row = self.pulls[number]
        merge = row["merge_commit_sha"]
        changes = {"modified": "MODIFIED", "renamed": "RENAMED", "removed": "DELETED"}
        return {"databaseId": 2000 + number, "number": number,
                "state": "MERGED" if row["merged"] else row["state"].upper(), "isDraft": row["draft"],
                "merged": row["merged"], "title": row["title"], "body": row["body"],
                "url": f"{self.WEB}/pull/{number}", "createdAt": self.TIME.format(0),
                "updatedAt": self.TIME.format(row["updated"]),
                "closedAt": self.TIME.format(9) if row["state"] == "closed" else None,
                "mergedAt": self.TIME.format(9) if row["merged"] else None, "author": self.actor(row["user"]),
                "mergedBy": self.actor(self.owner) if row["merged"] else None,
                "mergeable": {True: "MERGEABLE", False: "CONFLICTING", None: "UNKNOWN"}[row["mergeable"]],
                "mergeStateStatus": row["mergeable_state"].upper(),
                "mergeCommit": self.graph_commit(merge) if row["merged"] else None,
                "potentialMergeCommit": {"oid": merge} if merge and not row["merged"] else None,
                "headRefName": row["head"], "headRefOid": row["head_sha"], "headRepository": self.graph_repository(),
                "baseRefName": row["base"], "baseRefOid": row["base_sha"], "baseRepository": self.graph_repository(),
                "files": self.connection([{"path": name, "changeType": changes[status], "additions": 1,
                                           "deletions": 0} for name, status, _old in row["files"]]),
                "reviews": self.connection([{
                    "databaseId": item["id"], "state": item["state"], "body": item["body"],
                    "url": f"{self.WEB}/r{item['id']}", "submittedAt": self.TIME.format(6),
                    "authorAssociation": "OWNER", "commit": {"oid": item["commit"]},
                    "author": self.actor(item["user"])} for item in row["reviews"]]),
                "commits": self.connection([{"commit": self.graph_commit(item[0])} for item in row["commits"]]),
                "last": {"nodes": [{"commit": self.graph_commit(row["head_sha"], row["runs"])}]}}

    def graphql(self, query, variables):
        found = {**self.graph_repository()}
        self.ordered = "labels(first:100,orderBy:{field:CREATED_AT,direction:ASC})" in query
        for alias, field in re.findall(r"(\w+):(ref|issueOrPullRequest|pullRequests|pullRequest|object)\(", query):
            key = variables.get(alias, variables.get("number"))
            try:
                if field == "ref":
                    name = key.removeprefix("refs/heads/")
                    value = {"name": name, "target": {"__typename": "Commit", "oid": self.branches[name]}}
                elif field == "issueOrPullRequest":
                    value = self.graph_issue(key, variables.get("cursor"))
                elif field == "pullRequest":
                    value = self.graph_pull(key)
                elif field == "object":
                    value = self.graph_commit(key, [run for pull in self.pulls.values() for run in pull["runs"]
                                                    if run["head_sha"] == key])
                else:
                    value = self.connection([
                        self.graph_pull(number) for number in sorted(self.pulls, reverse=True)
                        if (self.pulls[number]["base"], self.pulls[number]["head"]) == (key, variables[f"{alias}h"])])
            except KeyError:
                value = None
            found[alias] = value
        return {"rateLimit": {"cost": 1}, "repository": found}

    # Process boundary

    def count(self, kind):
        return sum(call[0] == kind for call in self.calls)

    def run(self, argv, *, input=None, **_options):
        sys.audit("subprocess.Popen", argv[0], list(argv), None, None)
        payload = json.loads(input) if input else None
        kind = "QUERY" if argv[2] == "graphql" else argv[3]
        name = payload["query"] if kind == "QUERY" else argv[4]
        self.calls.append((kind, name))
        if self.before is not None:
            self.before(kind, name)
        if kind == "QUERY":
            result = {"data": self.graphql(name, payload["variables"])}
            if self.graphql_result is not None:
                result = self.graphql_result(copy.deepcopy(result))
            if isinstance(result, subprocess.CompletedProcess):
                return result
        elif kind == "GET":
            result = self.rest(name)
            if result is None:
                return subprocess.CompletedProcess(argv, 1, "", "gh: Not Found (HTTP 404)")
        else:
            number = int(name.split("/")[4])
            if kind == "PUT":
                self.issues[number]["labels"] = payload["labels"]
                result = [{"name": label} for label in payload["labels"]]
            else:
                rows = self.comments[number]
                rows.append(self.comment(max([row["id"] for row in rows] or [100]) + 1, payload["body"]))
                result = self.rest_comment(number, rows[-1])
        body = json.dumps(result)
        if "--include" in argv:
            tag = f'"{hashlib.sha256(body.encode()).hexdigest()}"'
            if f"If-None-Match: {tag}" in argv:
                self.unchanged += 1
                return subprocess.CompletedProcess(argv, 1, f"HTTP/2.0 304 Not Modified\nEtag: {tag}\n\n",
                                                   "gh: HTTP 304")
            body = f"HTTP/2.0 200 OK\nEtag: {tag}\n\n{body}"
        return subprocess.CompletedProcess(argv, 0, body, "")


class GitHubPRAdapterTests(unittest.TestCase):
    def test_api_transport_uses_a_finite_timeout_and_sanitizes_timeout_errors(self):
        github = GitHub("owner/repo")
        with patch("p_ases.github.subprocess.run",
                   side_effect=subprocess.TimeoutExpired(["gh", "api"], 30)) as run:
            with self.assertRaisesRegex(GitHubError, "POST repos/owner/repo/issues timed out after 30 seconds") as raised:
                github.request("POST", "repos/owner/repo/issues", {"body": "private payload marker"})
        self.assertEqual(run.call_args.kwargs["timeout"], 30)
        self.assertNotIn("private payload marker", str(raised.exception))
        self.assertNotIn("TimeoutExpired", str(raised.exception))

    def test_graphql_uses_the_finite_timeout_and_sanitizes_timeout_diagnostics(self):
        github = GitHub("owner/repo")
        query = "query PRIVATE_GRAPHQL_QUERY_MARKER { viewer { login } }"
        variables = {"token": "private-variable-secret", "marker": "private-payload-marker"}
        timeout = subprocess.TimeoutExpired(
            ["gh", "api", "graphql"], 30, output="private-stdout-marker",
            stderr="private-stderr-marker",
        )
        with patch("p_ases.github.subprocess.run", side_effect=timeout) as run:
            with self.assertRaisesRegex(GitHubError, "GraphQL operation timed out after 30 seconds") as raised:
                github._graphql(query, variables)
        self.assertEqual(run.call_count, 1)
        self.assertEqual(run.call_args.kwargs["timeout"], 30)
        message = str(raised.exception)
        for private in (
                "PRIVATE_GRAPHQL_QUERY_MARKER", "private-variable-secret", "private-payload-marker",
                "private-stdout-marker", "private-stderr-marker", "TimeoutExpired"):
            self.assertNotIn(private, message)
        self.assertIsNone(raised.exception.__cause__)

    def test_subprocess_run_terminates_and_reaps_a_timed_out_child(self):
        started = []

        class RecordingPopen(subprocess.Popen):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                started.append(self)

        # The parent knows the child, so the result does not depend on how fast the child starts.
        with patch("subprocess.Popen", RecordingPopen), self.assertRaises(subprocess.TimeoutExpired):
            subprocess.run([sys.executable, "-c", "import time; time.sleep(30)"],
                           check=False, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=0.5)
        self.assertEqual(1, len(started))
        # A child that ends by itself has the return code 0.
        self.assertNotIn(started[0].returncode, (None, 0))
        if os.name == "posix":
            with self.assertRaises(ProcessLookupError):
                os.kill(started[0].pid, 0)

    def test_current_adc_reader_fetches_newest_comment_pages_without_full_pagination(self):
        newest = [{"id": 101, "body": "recent"}]
        oldest = [{"id": identifier, "body": "old"} for identifier in range(1, 101)]
        github = FakeGitHub((newest, oldest))
        pages = github.issue_comment_pages_newest(7, 101)
        self.assertEqual(list(pages), [newest, oldest])
        self.assertEqual(
            [call[1] for call in github.calls],
            ["repos/owner/repo/issues/7/comments?per_page=100&page=2",
             "repos/owner/repo/issues/7/comments?per_page=100&page=1"],
        )
        with self.assertRaisesRegex(GitHubError, "comment count"):
            list(github.issue_comment_pages_newest(7, -1))

    def test_current_adc_reader_rejects_short_comment_page(self):
        github = FakeGitHub(([{"id": 101, "body": "recent"}], [{"id": 1, "body": "old"}]))
        with self.assertRaisesRegex(GitHubError, "incomplete"):
            list(github.issue_comment_pages_newest(7, 101))

    def test_current_adc_reader_rejects_nonascending_page_ids(self):
        rows = [{"id": 101 - offset, "body": "comment"} for offset in range(100)]
        github = FakeGitHub(([{"id": 201, "body": "recent"}], rows))
        with self.assertRaisesRegex(GitHubError, "order or IDs"):
            list(github.issue_comment_pages_newest(7, 101))

    def test_pr_search_paginates_exact_refs_and_closed_state(self):
        row = {"number": 42}
        github = FakeGitHub(([row],))
        self.assertEqual(github.pull_requests_for_refs(base_ref="pases/base", head_ref="pases/work"), [row])
        query = parse_qs(urlsplit(github.calls[0][1].replace("?page=1&per_page=100", "")).query)
        self.assertEqual(query["state"], ["all"])
        self.assertEqual(query["base"], ["pases/base"])
        self.assertEqual(query["head"], ["owner:pases/work"])

    def test_create_and_readback_use_structured_pr_api(self):
        created = {"number": 43}
        readback = {"number": 43, "state": "open"}
        github = FakeGitHub((created, readback))
        self.assertEqual(github.create_pull_request(
            title="Issue work", body="Summary\n\nCloses #30", head_ref="pases/work", base_ref="pases/base",
        ), created)
        self.assertEqual(github.pull_request(43), readback)
        self.assertEqual(github.calls[0][0], "POST")
        self.assertEqual(github.calls[0][2]["head"], "owner:pases/work")
        self.assertEqual(github.calls[0][2]["base"], "pases/base")
        self.assertFalse(github.calls[0][2]["draft"])

    def test_api_shape_and_invalid_refs_fail_closed(self):
        with self.assertRaises(GitHubError):
            FakeGitHub(({},)).pull_request(43)
        with self.assertRaises(GitHubError):
            FakeGitHub(([],)).pull_requests_for_refs(base_ref="", head_ref="branch")

    def test_merge_uses_exact_head_precondition_and_validates_response(self):
        response = {"merged": True, "sha": "a" * 40}
        github = FakeGitHub((response,))
        self.assertEqual(github.merge_pull_request(64, "b" * 40), response)
        self.assertEqual(github.calls, [("PUT", "repos/owner/repo/pulls/64/merge",
                                        {"sha": "b" * 40, "merge_method": "merge"})])
        with self.assertRaisesRegex(GitHubError, "expected HEAD SHA"):
            FakeGitHub(()).merge_pull_request(64, "invalid")
        with self.assertRaisesRegex(GitHubError, "does not confirm a merge"):
            FakeGitHub(({"merged": False},)).merge_pull_request(64, "b" * 40)

    def test_merge_can_bind_explicit_deferred_close_message(self):
        github = FakeGitHub(({"merged": True, "sha": "a" * 40},))
        github.merge_pull_request(64, "b" * 40, commit_title="Merge PR #64 at bbbbbbbbbbbb",
                                  commit_message="Implementation delivered; Issue #63 remains open.")
        self.assertEqual(github.calls[0][2], {
            "sha": "b" * 40, "merge_method": "merge",
            "commit_title": "Merge PR #64 at bbbbbbbbbbbb",
            "commit_message": "Implementation delivered; Issue #63 remains open.",
        })

    def test_issue_list_and_close_use_shared_api_transport(self):
        issue = {"number": 63}
        closed = {"number": 63, "state": "closed"}
        github = FakeGitHub(([issue], closed))
        self.assertEqual(github.issues_all(), [issue])
        self.assertEqual(github.close_issue(63), closed)
        self.assertEqual([call[0:2] for call in github.calls], [
            ("GET", "repos/owner/repo/issues?state=all&page=1&per_page=100"),
            ("PATCH", "repos/owner/repo/issues/63"),
        ])
        self.assertEqual(github.calls[1][2], {"state": "closed"})

    def test_closing_issues_and_issue_cross_references_are_completely_paginated(self):
        class GraphQLFake(GitHub):
            def __init__(self):
                super().__init__("owner/repo")
                self.cursors = []
                self.missing_source = False

            def _graphql(self, query, variables):
                self.cursors.append(variables["cursor"])
                if "closingIssuesReferences" in query:
                    nodes = ([{"number": 63, "repository": {"nameWithOwner": "owner/repo"}}]
                             if variables["cursor"] is None else [])
                    return {"repository": {"pullRequest": {
                        "number": 64, "closingIssuesReferences": {
                            "nodes": nodes,
                            "pageInfo": {"hasNextPage": variables["cursor"] is None,
                                         "endCursor": "next" if variables["cursor"] is None else None},
                        },
                    }}}
                timeline_nodes = ([{"willCloseTarget": False, "source": None}]
                                  if self.missing_source else
                                  ([{"willCloseTarget": False,
                                     "source": {"__typename": "PullRequest", "number": 64,
                                                "repository": {"nameWithOwner": "owner/repo"}}}]
                                   if variables["cursor"] is None else []))
                return {"repository": {"issue": {
                    "number": 63, "timelineItems": {
                        "nodes": timeline_nodes,
                        "pageInfo": {"hasNextPage": variables["cursor"] is None,
                                     "endCursor": "next" if variables["cursor"] is None else None},
                    },
                }}}

        github = GraphQLFake()
        self.assertEqual(github.pull_request_closing_issues(64), [
            {"number": 63, "repository": "owner/repo"},
        ])
        self.assertEqual(github.issue_pull_request_cross_references(63), [
            {"pr_number": 64, "repository": "owner/repo", "will_close_target": False},
        ])
        self.assertEqual(github.cursors, [None, "next", None, "next"])

        github = GraphQLFake()
        github.missing_source = True
        with self.assertRaisesRegex(GitHubError, "source is missing"):
            github.issue_pull_request_cross_references(63)


class CombinedReadTests(unittest.TestCase):
    """The converted values equal the REST values of the same synthetic state."""

    PREFIX = "repos/owner/repo"
    LIST = (f"{PREFIX}/pulls?state=all&base=main&head=owner%3Afeature%2Fwork&page=1&per_page=100")

    def setUp(self):
        self.server = GitHubServer()
        patcher = patch("p_ases.github.subprocess.run", side_effect=self.server.run)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.github = ReadOnlyGitHub("owner/repo")

    def read(self, *units):
        return combined_read(self.github._graphql, "owner/repo", units)

    def everything(self):
        return self.read(Unit("repository"), Unit("branch", ("main",)), Unit("branch", ("feature/work",)),
                         Unit("issue", (7,)), Unit("issue", (8,)), Unit("issue", (9,)), Unit("pull", (9,)),
                         Unit("pull", (10,)), Unit("commit", (sha(9),)), unit_of("owner/repo", self.LIST))

    def exact(self, first, second, path=""):
        """Compare in both directions of order, unlike the check that a pass uses."""
        if isinstance(first, dict):
            self.assertIsInstance(second, dict, path)
            for key, value in dict.items(first):
                self.assertIn(key, second, path)
                self.exact(value, second[key], f"{path}.{key}")
            if isinstance(first, MappedRow):
                self.assertFalse(first.absent & set(second), path)
        elif isinstance(first, list):
            self.assertEqual(len(first), len(second), path)
            for index, (left, right) in enumerate(zip(first, second)):
                self.exact(left, right, f"{path}[{index}]")
        else:
            self.assertEqual((type(second), second), (type(first), first), path)

    def test_every_converted_value_equals_its_rest_value(self):
        pull = self.server.pulls[9]
        pull["runs"] += [self.server.run_row(540, sha(9), status="in_progress"),
                         self.server.run_row(541, sha(9), status="queued"),
                         self.server.run_row(542, sha(9), conclusion="timed_out")]
        pull["draft"], pull["mergeable_state"] = True, "draft"
        self.server.comments[8] = [self.server.comment(1000 + index, f"text {index}") for index in range(205)]
        found = self.everything()
        self.assertEqual(3, found.queries)
        for name, value in found.values.items():
            with self.subTest(name):
                self.exact(value, self.server.rest(name))
        expected = {self.PREFIX, self.LIST, f"{self.PREFIX}/branches/feature%2Fwork", f"{self.PREFIX}/check-runs/540",
                    f"{self.PREFIX}/issues/comments/1204", f"{self.PREFIX}/git/commits/{sha(110)}",
                    f"{self.PREFIX}/commits/{sha(9)}/check-runs?filter=all&page=1&per_page=100",
                    *(f"{self.PREFIX}/issues/{number}" for number in (7, 8)),
                    *(f"{self.PREFIX}/issues/8/comments?page={page}&per_page=100" for page in (1, 2, 3)),
                    *(f"{self.PREFIX}/issues/8/comments?per_page=100&page={page}" for page in (1, 2, 3)),
                    *(f"{self.PREFIX}/pulls/{number}{part}" for number in (9, 10)
                      for part in ("", *(f"/{kind}?page=1&per_page=100" for kind in ("files", "commits", "reviews"))))}
        self.assertLessEqual(expected, set(found.values))
        # A pull request number is not converted as an Issue.
        self.assertNotIn(f"{self.PREFIX}/issues/9", found.values)
        self.assertIn(f"{self.PREFIX}/issues/9/comments?page=1&per_page=100", found.values)

    def test_the_parent_and_the_sub_issue_count_equal_their_rest_values(self):
        name = f"{self.PREFIX}/issues/7"
        for parent, children in ((None, 0), (None, 6), (("owner/repo", 3), 0), (("other/repo", 3), 0),
                                 (("owner/repo", 3), 2)):
            with self.subTest(parent=parent, children=children):
                self.server.issues[7] = self.server.issue(7, labels=["phase:design"], parent=parent, children=children)
                found, rest = self.read(Unit("issue", (7,))).values[name], self.server.rest(name)
                self.exact(found, rest)
                self.assertEqual(children, found["sub_issues_summary"]["total"])
                self.assertEqual(rest.get("parent_issue_url"), found.get("parent_issue_url"))
                self.assertEqual("parent_issue_url" in rest, "parent_issue_url" in found)
                kinds = []
                for row in (found, rest):
                    try:
                        kinds.append(resolve_issue_kind(row))
                    except PhaseError as exc:
                        kinds.append(str(exc))
                self.assertEqual(kinds[0], kinds[1])
        # A detail that the query does not carry is never read as a value.
        with self.assertRaises(GitHubError):
            found["sub_issues_summary"].get("completed")

    def test_an_invalid_sub_issue_count_or_parent_is_left_to_rest(self):
        name = f"{self.PREFIX}/issues/7"
        for change in ({"subIssuesSummary": {"total": None}}, {"subIssuesSummary": {"total": -1}},
                       {"subIssuesSummary": {"total": "0"}}, {"subIssuesSummary": {"total": True}},
                       {"subIssuesSummary": None}, {"parent": {"number": 0, "repository": {"nameWithOwner": "owner/repo"}}},
                       {"parent": {"number": 3, "repository": None}}, {"parent": {"number": 3}}, {"parent": []}):
            def answer(result, change=change):
                for row in result["data"]["repository"].values():
                    if isinstance(row, dict) and row.get("__typename") == "Issue":
                        row.update(change)
                return result

            self.server.graphql_result = answer
            with self.subTest(change=change):
                self.assertNotIn(name, self.read(Unit("issue", (7,))).values)
        self.server.graphql_result = None
        self.assertIn(name, self.read(Unit("issue", (7,))).values)

    def test_labels_keep_the_rest_order_of_their_creation(self):
        self.server.issues[7]["labels"] = ["kind:single", "enhancement", "phase:requirements"]
        found = self.read(Unit("issue", (7,))).values[f"{self.PREFIX}/issues/7"]
        self.assertEqual(["enhancement", "phase:requirements", "kind:single"],
                         [label["name"] for label in found["labels"]])
        self.exact(found, self.server.rest(f"{self.PREFIX}/issues/7"))

    def test_a_bot_login_is_left_to_rest(self):
        page = f"{self.PREFIX}/issues/7/comments?page=1&per_page=100"
        for login in ("helper[bot]", "Copilot"):
            with self.subTest(login):
                self.server.comments[7][1]["user"] = {**self.server.bot, "login": login}
                rows = self.read(Unit("issue", (7,))).values[page]
                self.exact(rows, self.server.rest(page))
                self.assertEqual({"id": 2, "type": "Bot"}, dict(dict.items(rows[1]["user"])))
                with self.assertRaises(GitHubError):
                    rows[1]["user"].get("login")

    def test_a_full_last_page_is_followed_by_an_empty_page_as_in_rest(self):
        self.server.comments[8] = [self.server.comment(1000 + index, "text") for index in range(200)]
        found = self.read(Unit("issue", (8,))).values
        for page, size in ((1, 100), (2, 100), (3, 0)):
            self.assertEqual(size, len(found[f"{self.PREFIX}/issues/8/comments?page={page}&per_page=100"]))
        self.assertNotIn(f"{self.PREFIX}/issues/8/comments?page=4&per_page=100", found)

    def test_an_object_that_is_not_exactly_representable_is_left_to_rest(self):
        pull, issue = f"{self.PREFIX}/pulls/9", f"{self.PREFIX}/issues/7"
        comments = f"{issue}/comments?page=1&per_page=100"
        files = f"{pull}/files?page=1&per_page=100"
        runs = f"{self.PREFIX}/commits/{sha(9)}/check-runs?filter=all&page=1&per_page=100"
        reviews = f"{pull}/reviews?page=1&per_page=100"
        server = self.server
        cases = {
            "deleted comment author": (lambda: server.comments[7][0].update(user=None), {comments}),
            "deleted Issue author": (lambda: server.issues[7].update(user=None), {issue}),
            "empty Issue body": (lambda: server.issues[7].update(body=""), {issue}),
            "empty comment body": (lambda: server.comments[7][0].update(body=""), {comments}),
            "empty pull request body": (lambda: server.pulls[9].update(body=""), {pull}),
            "empty review body": (lambda: server.pulls[9]["reviews"][0].update(body=""), {reviews}),
            "unknown actor type": (lambda: server.comments[7][0].update(
                user={**server.owner, "type": "Mannequin"}), {comments}),
            "conflict without a merge commit": (lambda: server.pulls[9].update(
                mergeable=False, mergeable_state="dirty", merge_commit_sha=None), {pull}),
            "mergeability not computed": (lambda: server.pulls[9].update(
                mergeable=None, mergeable_state="unknown"), {pull}),
            "unknown merge state": (lambda: server.pulls[9].update(mergeable_state="novel"), {pull}),
            "more than 100 files": (lambda: server.pulls[9].update(
                files=[(f"{index}.py", "modified", None) for index in range(101)]), {files}),
            "unknown check status": (lambda: server.pulls[9]["runs"][0].update(status="novel"), {runs}),
            "pending review": (lambda: server.pulls[9]["reviews"][0].update(state="PENDING"), {reviews}),
            "repeated comment": (lambda: server.comments[7].append(dict(server.comments[7][0])), {comments}),
        }
        units = (Unit("issue", (7,)), Unit("pull", (9,)))
        complete = set(self.read(*units).values)
        self.assertLessEqual({pull, issue, comments, files, runs, reviews}, complete)
        for name, (change, omitted) in cases.items():
            with self.subTest(name):
                saved = copy.deepcopy((server.issues, server.comments, server.pulls))
                change()
                found = set(self.read(*units).values)
                self.assertFalse(omitted & found)
                self.assertLessEqual({pull, issue, comments, files, runs, reviews} - omitted, found)
                server.issues, server.comments, server.pulls = saved

    def test_a_conflicting_pull_request_with_a_merge_commit_is_converted(self):
        self.server.pulls[9].update(mergeable=False, mergeable_state="dirty")
        name = f"{self.PREFIX}/pulls/9"
        self.exact(self.read(Unit("pull", (9,))).values[name], self.server.rest(name))

    def test_incomplete_or_inconsistent_answers_are_not_used(self):
        def altered(change):
            def result(value):
                change(value["data"]["repository"])
                return value
            return result

        def add_suites(suites, total):
            """Add complete suites without a run, so only the number of suites differs."""
            suites["nodes"] += [{**suites["nodes"][0], "checkRuns": self.server.connection([])}
                                for _index in range(total - len(suites["nodes"]))]
            suites["totalCount"] = total

        pull_reviews = self.server.pulls[9]["reviews"]
        pull_reviews.append({**pull_reviews[0], "id": pull_reviews[0]["id"] + 1})
        issue, pull = Unit("issue", (7,)), Unit("pull", (9,))
        comments = f"{self.PREFIX}/issues/7/comments?page=1&per_page=100"
        self.server.graphql_result = altered(lambda data: add_suites(
            data["u0"]["last"]["nodes"][0]["commit"]["checkSuites"], 50))
        self.assertIn(f"{self.PREFIX}/check-runs/509", self.read(pull).values)
        cases = {
            "comment count": (issue, comments, lambda data: data["u0"]["comments"].update(totalCount=3)),
            "missing comment": (issue, comments, lambda data: data["u0"]["comments"]["nodes"].pop()),
            "null comment": (issue, comments, lambda data: data["u0"]["comments"]["nodes"].append(None)),
            "comment order": (issue, comments, lambda data: data["u0"]["comments"]["nodes"].reverse()),
            "label count": (issue, f"{self.PREFIX}/issues/7", lambda data: data["u0"]["labels"].update(totalCount=5)),
            "other number": (issue, f"{self.PREFIX}/issues/7", lambda data: data["u0"].update(number=8)),
            "missing field": (issue, f"{self.PREFIX}/issues/7", lambda data: data["u0"].pop("title")),
            "null object": (issue, f"{self.PREFIX}/issues/7", lambda data: data.update(u0=None)),
            "file count": (pull, f"{self.PREFIX}/pulls/9/files?page=1&per_page=100",
                           lambda data: data["u0"]["files"].update(totalCount=9)),
            "other head": (pull, f"{self.PREFIX}/commits/{sha(9)}/check-runs?filter=all&page=1&per_page=100",
                           lambda data: data["u0"]["last"]["nodes"][0]["commit"].update(oid=sha(5))),
            "check count": (pull, f"{self.PREFIX}/check-runs/509", lambda data: data["u0"]["last"]["nodes"][0][
                "commit"]["checkSuites"]["nodes"][0]["checkRuns"].update(totalCount=1)),
            "suite count": (pull, f"{self.PREFIX}/check-runs/509", lambda data: data["u0"]["last"]["nodes"][0][
                "commit"]["checkSuites"].update(totalCount=2)),
            "suite limit": (pull, f"{self.PREFIX}/check-runs/509", lambda data: add_suites(
                data["u0"]["last"]["nodes"][0]["commit"]["checkSuites"], 51)),
            "review order": (pull, f"{self.PREFIX}/pulls/9/reviews?page=1&per_page=100",
                             lambda data: data["u0"]["reviews"]["nodes"].reverse()),
        }
        for name, (unit, resource, change) in cases.items():
            with self.subTest(name):
                self.server.graphql_result = None
                self.assertIn(resource, self.read(unit).values)
                self.server.graphql_result = altered(change)
                self.assertNotIn(resource, self.read(unit).values)

    def test_a_list_of_pull_requests_has_none_of_a_fork_with_the_same_branch_name(self):
        pull = self.server.pulls[9]
        name = (f"{self.PREFIX}/pulls?state=all&base={pull['base']}&head=owner%3A{quote(pull['head'], safe='')}"
                "&page=1&per_page=100")
        unit = unit_of("owner/repo", name)
        self.assertEqual([9], [row["number"] for row in self.read(unit).values[name]])

        def fork(value):
            row = value["data"]["repository"]["u0"]["nodes"][0]
            row["headRepository"] = {**row["headRepository"], "nameWithOwner": "someone/repo",
                                     "owner": {**row["headRepository"]["owner"], "login": "someone"}}
            return value

        self.server.graphql_result = fork
        self.assertEqual([], self.read(unit).values[name])

    def test_a_field_that_was_filled_later_is_compared_and_no_longer_absent(self):
        name = f"{self.PREFIX}/check-runs/509"
        row, full = self.read(Unit("pull", (9,))).values[name], self.server.rest(name)
        filled = row.copy()
        filled["created_at"] = "2026-10-11T00:00:00Z"
        same = {**full, "created_at": "2026-10-11T00:00:00Z"}
        self.assertTrue(filled == same and same == filled and same_evidence(filled, same))
        for other in (full, {**same, "created_at": "2026-10-12T00:00:00Z"}):
            self.assertFalse(filled == other or other == filled or same_evidence(filled, other))
        # The first row does not change, and a field that REST omits stays absent.
        self.assertTrue(row == full and "created_at" not in row)

    def test_comment_pages_must_agree(self):
        self.server.comments[8] = [self.server.comment(1000 + index, "text") for index in range(150)]
        page = f"{self.PREFIX}/issues/8/comments?page=1&per_page=100"
        self.assertIn(page, self.read(Unit("issue", (8,))).values)
        for name, change in {
                "count changed": lambda rows: rows.append(self.server.comment(2000, "new")),
                "row removed": lambda rows: rows.pop(3)}.items():
            with self.subTest(name):
                saved = list(self.server.comments[8])
                self.server.calls.clear()
                self.server.before = lambda *_call, change=change: (
                    change(self.server.comments[8]) if len(self.server.calls) == 2 else None)
                found = self.read(Unit("issue", (8,))).values
                self.assertNotIn(page, found)
                self.assertIn(f"{self.PREFIX}/issues/8", found)
                self.server.before, self.server.comments[8] = None, saved

    def test_a_failed_query_raises_and_is_never_an_absent_resource(self):
        process = subprocess.CompletedProcess
        results = {
            "GraphQL error": lambda value: {**value, "errors": [{"type": "NOT_FOUND"}]},
            "no repository": lambda _value: {"data": {"repository": None}},
            "other repository": lambda value: {"data": {"repository": {
                **value["data"]["repository"], "nameWithOwner": "owner/other"}}},
            "rate limit": lambda _value: process([], 1, "", "gh: API rate limit exceeded (HTTP 403)"),
            "invalid JSON": lambda _value: process([], 0, "{", ""),
        }
        for name, result in results.items():
            with self.subTest(name), self.assertRaises(GitHubError):
                self.server.graphql_result = result
                self.everything()
        with patch("p_ases.github.subprocess.run", side_effect=subprocess.TimeoutExpired(["gh"], 30)), \
                self.assertRaisesRegex(GitHubError, "timed out"):
            self.everything()

    def test_an_unconverted_field_is_read_from_rest_or_fails(self):
        name = f"{self.PREFIX}/pulls/9"
        value = self.read(Unit("pull", (9,))).values[name]
        self.server.calls.clear()
        row = bound(value, lambda: self.server.rest(name))
        self.assertEqual("owner:feature/work", row["head"]["label"])
        self.assertEqual({"admin": True}, copy.deepcopy(row)["base"]["repo"].get("permissions"))
        self.assertIn("changed_files", row)
        self.assertNotIn("novel", row)
        self.assertEqual("none", row.get("novel", "none"))
        with self.assertRaises(KeyError):
            row["novel"]
        with self.assertRaisesRegex(GitHubError, "required field"):
            value.get("changed_files")
        files = bound(self.read(Unit("pull", (9,))).values[f"{name}/files?page=1&per_page=100"],
                      lambda: self.server.rest(f"{name}/files?page=1&per_page=100"))
        self.assertEqual("old.py", files[1]["previous_filename"])
        gone = bound(value, lambda: {"number": 9})
        with self.assertRaisesRegex(GitHubError, "does not match"):
            gone["head"].get("label")

    def test_a_row_that_is_used_as_a_whole_is_the_complete_rest_row(self):
        name = f"{self.PREFIX}/commits/{sha(9)}/check-runs?filter=all&page=1&per_page=100"
        full = self.server.rest(name)
        reads = []

        def load():
            reads.append(name)
            return self.server.rest(name)

        row = bound(self.read(Unit("commit", (sha(9),))).values[name], load)
        self.assertTrue(row and row["check_runs"][0])
        self.assertEqual([], reads)
        for value, expected in ((row, full), (row["check_runs"][0], full["check_runs"][0])):
            for use in (lambda item: json.dumps(item, sort_keys=True), lambda item: json.dumps(item, indent=2),
                        lambda item: json.dumps([item]), dict, lambda item: {**item}, lambda item: item | {"x": 1},
                        lambda item: {"x": 1} | item, len, list, set, lambda item: list(item.values()),
                        lambda item: list(item.items())):
                reads.clear()
                self.assertEqual(use(expected), use(value))
                self.assertTrue(reads)
        gone = self.read(Unit("commit", (sha(9),))).values[name]
        with self.assertRaises(GitHubError):
            json.dumps(gone)

    def test_equality_uses_the_converted_fields_in_both_directions(self):
        value = self.read(Unit("issue", (7,))).values[f"{self.PREFIX}/issues/7"]
        full = self.server.rest(f"{self.PREFIX}/issues/7")
        again = self.read(Unit("issue", (7,))).values[f"{self.PREFIX}/issues/7"]
        for first, second in ((value, full), (value["labels"], full["labels"]), (value, again)):
            self.assertTrue(first == second and second == first)
            self.assertFalse(first != second or second != first)
        self.server.issues[7]["labels"] = ["kind:single"]
        changed = self.read(Unit("issue", (7,))).values[f"{self.PREFIX}/issues/7"]
        for other in (changed, self.server.rest(f"{self.PREFIX}/issues/7"), {**full, "pull_request": {}},
                      {key: row for key, row in full.items() if key != "title"}, None, 1):
            with self.subTest(type(other)):
                self.assertTrue(value != other and other != value)
                self.assertFalse(value == other or other == value)

    def test_a_field_that_rest_omits_needs_no_read(self):
        found = self.read(Unit("issue", (7,)), Unit("pull", (9,))).values
        self.assertIsNone(found[f"{self.PREFIX}/issues/7"].get("pull_request"))
        self.assertNotIn("created_at", found[f"{self.PREFIX}/check-runs/509"])

    def test_queries_are_read_only_and_keep_every_name_in_variables(self):
        ref = 'x"){id} mutation subscription'
        self.server.branches[ref] = sha(3)
        found = self.read(Unit("branch", (ref,)), Unit("branch", ("main",)))
        self.assertEqual(sha(3), found.values[github_snapshot.branch_name("owner/repo", ref)]["commit"]["sha"])
        (kind, query), = self.server.calls
        self.assertEqual("QUERY", kind)
        self.assertNotIn("mutation", query)
        self.assertNotIn("main", query)

    def test_only_exact_resource_names_are_converted(self):
        for name in ("user", f"{self.PREFIX}/issues/7/comments", f"{self.PREFIX}/issues/7/comments?page=0&per_page=100",
                     f"{self.PREFIX}/issues/7/comments?page=1&per_page=50", f"{self.PREFIX}/issues?state=all",
                     f"{self.PREFIX}/issues/7?x=1", f"{self.PREFIX}/pulls/9/comments?page=1&per_page=100",
                     f"{self.PREFIX}/branches/main/protection", f"{self.PREFIX}/rules/branches/main",
                     f"{self.PREFIX}/actions/jobs/1", "repos/owner/repository", "repos/other/repo/issues/7",
                     f"{self.PREFIX}/pulls?state=open&base=main&head=owner%3Aa&page=1&per_page=100",
                     f"{self.PREFIX}/pulls?state=all&base=main&head=fork%3Aa&page=1&per_page=100",
                     f"{self.PREFIX}/commits/{sha(1)}/check-runs?filter=latest&page=1&per_page=100", None):
            with self.subTest(name):
                self.assertIsNone(unit_of("owner/repo", name))

    def test_comparison_ignores_only_label_order_and_unconverted_fields(self):
        value = self.read(Unit("issue", (7,))).values[f"{self.PREFIX}/issues/7"]
        full = self.server.rest(f"{self.PREFIX}/issues/7")
        self.assertTrue(same_evidence(value, full))
        self.assertTrue(same_evidence(value, {**full, "labels": full["labels"][::-1], "state_reason": "novel"}))
        for change in ({"body": "x"}, {"labels": full["labels"][:1]}, {"comments": True}, {"pull_request": {}},
                       {"user": {**full["user"], "id": 5}}):
            with self.subTest(change):
                self.assertFalse(same_evidence(value, {**full, **change}))
                self.assertFalse(same_evidence({**full, **change}, value))


if __name__ == "__main__":
    unittest.main()
