"""Combined reads of live GitHub state, converted to the REST shape.

This module owns the query, its complete validation, and the conversion. It
sends nothing itself and stores nothing. An object that it cannot represent
exactly as REST would is left out, so that the caller reads it through REST.
"""

from __future__ import annotations

import re
from typing import Any, Callable, Iterable, NamedTuple
from urllib.parse import parse_qsl, quote, unquote

from .github import GitHubError

API = "https://api.github.com/repos/"
PAGE = 100
_UNITS_PER_QUERY = 12
_MAX_COMMENT_PAGES = 100
_SHA = re.compile(r"[0-9a-f]{40}")
_TIME = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ")

_RUN_STATUS = {name: name.lower() for name in (
    "QUEUED", "IN_PROGRESS", "COMPLETED", "WAITING", "PENDING", "REQUESTED")}
_RUN_CONCLUSION = {name: name.lower() for name in (
    "SUCCESS", "FAILURE", "NEUTRAL", "CANCELLED", "TIMED_OUT", "ACTION_REQUIRED", "SKIPPED",
    "STALE", "STARTUP_FAILURE")}
_FILE_STATUS = {"ADDED": "added", "DELETED": "removed", "MODIFIED": "modified",
                "RENAMED": "renamed", "COPIED": "copied", "CHANGED": "changed"}
_MERGE_STATE = {name: name.lower() for name in (
    "BEHIND", "BLOCKED", "CLEAN", "DIRTY", "DRAFT", "HAS_HOOKS", "UNSTABLE")}
_REVIEW_STATE = frozenset({"APPROVED", "CHANGES_REQUESTED", "COMMENTED", "DISMISSED"})
# REST reports neither for a comment or a review; the feedback check asks for both.
_FEEDBACK_ABSENT = ("deleted", "is_resolved")
_LISTED_PULL_ABSENT = frozenset({
    "merged", "merged_by", "mergeable", "mergeable_state", "comments", "review_comments", "commits",
    "additions", "deletions", "changed_files"})

_FRAGMENTS = {
    "A": "fragment A on Actor{__typename login ...on User{databaseId} ...on Bot{databaseId} "
         "...on Organization{databaseId}}",
    "R": "fragment R on Repository{databaseId name nameWithOwner isPrivate url defaultBranchRef{name} "
         "owner{__typename login ...on User{databaseId} ...on Organization{databaseId}}}",
    "K": "fragment K on Commit{oid message tree{oid} parents(first:20){totalCount nodes{oid}}}",
    "M": "fragment M on IssueCommentConnection{totalCount pageInfo{hasNextPage endCursor} nodes{databaseId "
         "body url createdAt updatedAt authorAssociation author{...A}}}",
    "I": "fragment I on Issue{databaseId number state title body url createdAt updatedAt closedAt "
         "parent{number repository{nameWithOwner}} subIssuesSummary{total} "
         "author{...A} labels(first:100,orderBy:{field:CREATED_AT,direction:ASC}){totalCount nodes{name}} comments(first:100){...M}}",
    "S": "fragment S on Commit{checkSuites(first:50){totalCount nodes{app{databaseId slug} "
         "checkRuns(first:100,filterBy:{checkType:ALL}){totalCount nodes{databaseId name status conclusion "
         "startedAt completedAt detailsUrl}}}}}",
    "L": "fragment L on PullRequest{databaseId number state isDraft merged title body url createdAt updatedAt "
         "closedAt mergedAt author{...A} mergeCommit{oid} headRefName headRefOid headRepository{...R} "
         "baseRefName baseRefOid baseRepository{...R}}",
    "P": "fragment P on PullRequest{...L mergedBy{...A} mergeable mergeStateStatus potentialMergeCommit{oid} "
         "mergeCommit{...K} files(first:100){totalCount nodes{path changeType additions deletions}} "
         "reviews(first:100){totalCount nodes{databaseId state body url submittedAt authorAssociation "
         "commit{oid} author{...A}}} commits(first:100){totalCount nodes{commit{...K}}} "
         "last:commits(last:1){nodes{commit{oid ...S}}}}",
}


class Unit(NamedTuple):
    """One object that a combined read asks for together with its related state."""

    kind: str
    key: tuple[Any, ...] = ()


class _Unusable(Exception):
    """This object cannot be represented exactly as its REST resource."""


class MappedRow(dict):
    """A REST-shaped object that knows which REST fields were not converted.

    Reading a field that was not converted reads the REST resource. It is never
    reported as absent, except for fields that REST omits for this object. Using
    the row as a whole, such as for a digest or a copy into a plain ``dict``, reads
    the REST resource too. Equality compares the converted fields.
    """

    __hash__ = None

    def __init__(self, values: dict[str, Any], absent: Iterable[str] = (),
                 load: Callable[[], Any] | None = None, path: tuple[Any, ...] = ()) -> None:
        super().__init__(values)
        self.absent = frozenset(absent)
        self._load, self._path = load, path

    def _rest(self) -> dict[str, Any]:
        if self._load is None:
            raise GitHubError("a combined GitHub read does not contain a required field")
        row = self._load()
        for part in self._path:
            if isinstance(part, tuple):
                found = [item for item in row if item.get(part[0]) == part[1]] if isinstance(row, list) else []
                row = found[0] if len(found) == 1 else None
            else:
                row = row.get(part) if isinstance(row, dict) else None
        if not isinstance(row, dict):
            raise GitHubError("a GitHub resource does not match its combined read")
        return row

    def _known(self, key: Any) -> bool:
        return dict.__contains__(self, key) or key in self.absent

    def get(self, key: Any, default: Any = None) -> Any:
        return dict.get(self, key, default) if self._known(key) else self._rest().get(key, default)

    def __setitem__(self, key: Any, value: Any) -> None:
        """A field that receives a value later is no longer absent."""
        super().__setitem__(key, value)
        self.absent -= {key}

    def __missing__(self, key: Any) -> Any:
        if key in self.absent:
            raise KeyError(key)
        return self._rest()[key]

    def __contains__(self, key: Any) -> bool:
        return dict.__contains__(self, key) if self._known(key) else key in self._rest()

    def __iter__(self) -> Any:
        return iter(self._rest())

    def __len__(self) -> int:
        return len(self._rest())

    def __bool__(self) -> bool:
        return dict.__len__(self) > 0

    def keys(self) -> Any:
        return self._rest().keys()

    def values(self) -> Any:
        return self._rest().values()

    def items(self) -> Any:
        return self._rest().items()

    def __or__(self, other: Any) -> dict[str, Any]:
        return self._rest() | other

    def __ror__(self, other: Any) -> dict[str, Any]:
        return other | self._rest()

    def __eq__(self, other: Any) -> bool:
        if not isinstance(other, dict):
            return NotImplemented
        fields = dict.keys(self)
        if isinstance(other, MappedRow):
            if fields != dict.keys(other) or self.absent != other.absent:
                return False
        elif not fields <= other.keys() or self.absent & other.keys():
            return False
        return all(dict.__getitem__(self, key) == dict.__getitem__(other, key) for key in fields)

    def __ne__(self, other: Any) -> bool:
        equal = self.__eq__(other)
        return equal if equal is NotImplemented else not equal

    def __copy__(self) -> MappedRow:
        return MappedRow(dict(dict.items(self)), self.absent, self._load, self._path)

    def copy(self) -> MappedRow:
        return self.__copy__()

    def __deepcopy__(self, memo: Any) -> MappedRow:
        return bound(self, self._load, self._path)


def bound(value: Any, load: Callable[[], Any] | None, path: tuple[Any, ...] = ()) -> Any:
    """Copy a converted value and connect its rows to the REST resource they come from."""
    if isinstance(value, dict):
        rows = {key: bound(row, load, (*path, key)) for key, row in dict.items(value)}
        return MappedRow(rows, value.absent, load, path) if isinstance(value, MappedRow) else rows
    if isinstance(value, list):
        return [bound(row, load, (*path, _marker(row))) for row in value]
    return value


def _marker(row: Any) -> Any:
    for key in ("id", "sha", "filename", "name"):
        if isinstance(row, dict) and dict.__contains__(row, key):
            return key, dict.__getitem__(row, key)
    return None


def is_mapped(value: Any) -> bool:
    if isinstance(value, list):
        return any(is_mapped(row) for row in value)
    return isinstance(value, MappedRow)


def is_comment(repository: str, name: Any) -> bool:
    return isinstance(name, str) and name.startswith(f"repos/{repository}/issues/comments/")


def unit_of(repository: str, name: Any) -> Unit | None:
    """Return the unit that contains one REST resource, or None for a REST-only resource."""
    prefix = f"repos/{repository}"
    if name == prefix:
        return Unit("repository")
    if not isinstance(name, str) or not name.startswith(prefix + "/"):
        return None
    path, _separator, query = name[len(prefix) + 1:].partition("?")
    parts = path.split("/")
    try:
        arguments = parse_qsl(query, keep_blank_values=True, strict_parsing=True) if query else []
    except ValueError:
        return None
    options = dict(arguments)
    if len(options) != len(arguments):
        return None
    paged = (set(options) == {"page", "per_page"} and options["per_page"] == str(PAGE)
             and re.fullmatch(r"[1-9]\d{0,3}", options["page"]) is not None)
    if len(parts) == 2 and parts[0] == "branches" and not options:
        return Unit("branch", (unquote(parts[1]),))
    if len(parts) in {2, 3} and parts[0] in {"issues", "pulls"} and re.fullmatch(r"[1-9]\d{0,8}", parts[1]):
        kind = "issue" if parts[0] == "issues" else "pull"
        lists = {"comments"} if kind == "issue" else {"files", "commits", "reviews"}
        if (len(parts) == 2 and not options) or (len(parts) == 3 and parts[2] in lists and paged):
            return Unit(kind, (int(parts[1]),))
    if (len(parts) == 3 and parts[0] == "commits" and _SHA.fullmatch(parts[1]) and parts[2] == "check-runs"
            and options == {"filter": "all", "page": "1", "per_page": str(PAGE)}):
        return Unit("commit", (parts[1],))
    if (path == "pulls" and set(options) == {"state", "base", "head", "page", "per_page"}
            and (options["state"], options["page"], options["per_page"]) == ("all", "1", str(PAGE))):
        owner, separator, head = options["head"].partition(":")
        if separator and owner == repository.split("/")[0] and head and options["base"]:
            return Unit("pulls", (options["base"], head, query))
    return None


def _text(value: Any, *, empty: bool = False) -> str:
    if not isinstance(value, str) or not (value or empty):
        raise _Unusable
    return value


def _number(value: Any) -> int:
    if type(value) is not int or value < 1:
        raise _Unusable
    return value


def _flag(value: Any) -> bool:
    if type(value) is not bool:
        raise _Unusable
    return value


def _sha(value: Any) -> str:
    if not isinstance(value, str) or not _SHA.fullmatch(value):
        raise _Unusable
    return value


def _time(value: Any, *, missing: bool = False) -> str | None:
    if value is None and missing:
        return None
    if not isinstance(value, str) or not _TIME.fullmatch(value):
        raise _Unusable
    return value


def _nodes(connection: Any, limit: int = PAGE) -> list[dict[str, Any]]:
    """Return the rows of a connection only when it is complete."""
    rows, count = connection["nodes"], connection["totalCount"]
    if (type(count) is not int or not isinstance(rows, list) or len(rows) != count or count > limit
            or any(not isinstance(row, dict) for row in rows)):
        raise _Unusable
    return rows


def _user(actor: Any) -> MappedRow:
    kind = actor["__typename"] if isinstance(actor, dict) else None
    login = _text(actor["login"]) if kind in {"User", "Bot", "Organization"} else ""
    if not login:
        raise _Unusable
    values = {"id": _number(actor["databaseId"]), "type": kind}
    # REST names a bot "<login>[bot]" or, for some bots, differently. Only REST can tell which.
    return MappedRow(values if kind == "Bot" else {"login": login, **values})


def _repository(row: Any) -> MappedRow:
    name = _text(row["nameWithOwner"])
    return MappedRow({
        "id": _number(row["databaseId"]), "name": _text(row["name"]), "full_name": name,
        "private": _flag(row["isPrivate"]), "owner": _user(row["owner"]), "html_url": _text(row["url"]),
        "url": API + name, "default_branch": _text(row["defaultBranchRef"]["name"])})


def _parents(row: Any) -> list[MappedRow]:
    return [MappedRow({"sha": _sha(parent["oid"])}) for parent in _nodes(row["parents"], 20)]


def _commit(row: Any) -> MappedRow:
    return MappedRow({"sha": _sha(row["oid"]), "message": _text(row["message"], empty=True),
                      "tree": MappedRow({"sha": _sha(row["tree"]["oid"])}), "parents": _parents(row)})


def _issue(row: Any, repository: str) -> MappedRow:
    state = {"OPEN": "open", "CLOSED": "closed"}.get(row["state"])
    labels = [_text(label["name"]) for label in _nodes(row["labels"])]
    if state is None or len(labels) != len(set(labels)):
        raise _Unusable
    parent, total = row["parent"], row["subIssuesSummary"]["total"]
    if type(total) is not int or total < 0:
        raise _Unusable
    # REST omits the parent of an Issue that has none.
    linked = {} if parent is None else {
        "parent_issue_url": f"{API}{_text(parent['repository']['nameWithOwner'])}/issues/{_number(parent['number'])}"}
    # REST reports an empty body as null or as text; only REST can tell which.
    return MappedRow({
        "id": _number(row["databaseId"]), "number": _number(row["number"]), "state": state,
        "title": _text(row["title"]), "body": _text(row["body"]), "html_url": _text(row["url"]),
        "url": f"{API}{repository}/issues/{row['number']}", "repository_url": API + repository,
        "created_at": _time(row["createdAt"]), "updated_at": _time(row["updatedAt"]),
        "closed_at": _time(row["closedAt"], missing=True), "user": _user(row["author"]),
        "comments": row["comments"]["totalCount"],
        "labels": [MappedRow({"name": name}) for name in labels],
        "sub_issues_summary": MappedRow({"total": total}), **linked,
    }, absent=("pull_request",) if linked else ("pull_request", "parent_issue_url"))


def _comment(row: Any, repository: str, number: int) -> MappedRow:
    identifier = _number(row["databaseId"])
    return MappedRow({
        "id": identifier, "body": _text(row["body"]), "html_url": _text(row["url"]),
        "url": f"{API}{repository}/issues/comments/{identifier}",
        "issue_url": f"{API}{repository}/issues/{number}", "created_at": _time(row["createdAt"]),
        "updated_at": _time(row["updatedAt"]), "author_association": _text(row["authorAssociation"]),
        "user": _user(row["author"])}, absent=_FEEDBACK_ABSENT)


def _side(row: Any, side: str) -> MappedRow:
    return MappedRow({"ref": _text(row[f"{side}RefName"]), "sha": _sha(row[f"{side}RefOid"]),
                      "repo": _repository(row[f"{side}Repository"])})


def _listed_pull(row: Any, repository: str) -> MappedRow:
    state = {"OPEN": "open", "CLOSED": "closed", "MERGED": "closed"}.get(row["state"])
    merged = _flag(row["merged"])
    if state is None or merged != (row["state"] == "MERGED") or merged != (row["mergedAt"] is not None):
        raise _Unusable
    values = {
        "id": _number(row["databaseId"]), "number": _number(row["number"]), "state": state,
        "draft": _flag(row["isDraft"]), "title": _text(row["title"]), "body": _text(row["body"]),
        "html_url": _text(row["url"]), "url": f"{API}{repository}/pulls/{row['number']}",
        "created_at": _time(row["createdAt"]), "updated_at": _time(row["updatedAt"]),
        "closed_at": _time(row["closedAt"], missing=True), "merged_at": _time(row["mergedAt"], missing=True),
        "user": _user(row["author"]), "head": _side(row, "head"), "base": _side(row, "base")}
    if merged:
        values["merge_commit_sha"] = _sha(row["mergeCommit"]["oid"])
    return MappedRow(values, absent=_LISTED_PULL_ABSENT)


def _pull(row: Any, repository: str) -> MappedRow:
    values = dict(dict.items(_listed_pull(row, repository)))
    merged = values["merged"] = _flag(row["merged"])
    values["merged_by"] = _user(row["mergedBy"]) if merged else None
    if values["state"] == "open":
        # GitHub may still compute these. Then only REST decides what it reports.
        values["mergeable"] = {"MERGEABLE": True, "CONFLICTING": False}[row["mergeable"]]
        values["mergeable_state"] = _MERGE_STATE[row["mergeStateStatus"]]
        values["merge_commit_sha"] = _sha(row["potentialMergeCommit"]["oid"])
    return MappedRow(values)


def _file(row: Any) -> MappedRow:
    status = _FILE_STATUS[row["changeType"]]
    return MappedRow({"filename": _text(row["path"]), "status": status, "additions": row["additions"],
                      "deletions": row["deletions"]},
                     absent=() if status in {"renamed", "copied"} else ("previous_filename",))


def _review(row: Any) -> MappedRow:
    if row["state"] not in _REVIEW_STATE:
        raise _Unusable
    return MappedRow({
        "id": _number(row["databaseId"]), "state": row["state"], "body": _text(row["body"]),
        "html_url": _text(row["url"]), "submitted_at": _time(row["submittedAt"]),
        "author_association": _text(row["authorAssociation"]), "commit_id": _sha(row["commit"]["oid"]),
        "user": _user(row["author"])}, absent=_FEEDBACK_ABSENT)


def _reviews(connection: Any) -> list[MappedRow]:
    rows = [_review(row) for row in _nodes(connection)]
    order = [(row["submitted_at"], row["id"]) for row in rows]
    if order != sorted(set(order)):
        raise _Unusable
    return rows


def _listed_commit(row: Any) -> MappedRow:
    commit = row["commit"]
    return MappedRow({"sha": _sha(commit["oid"]), "parents": _parents(commit),
                      "commit": MappedRow({"message": _text(commit["message"], empty=True)})})


def _check_runs(commit: Any) -> list[MappedRow]:
    rows = []
    for suite in _nodes(commit["checkSuites"], 50):
        runs = _nodes(suite["checkRuns"])
        for run in runs:
            slug = _text(suite["app"]["slug"])
            conclusion = run["conclusion"]
            values = {
                "id": _number(run["databaseId"]), "name": _text(run["name"]), "head_sha": _sha(commit["oid"]),
                "status": _RUN_STATUS[run["status"]],
                "conclusion": None if conclusion is None else _RUN_CONCLUSION[conclusion],
                "started_at": _time(run["startedAt"], missing=True),
                "completed_at": _time(run["completedAt"], missing=True),
                "app": MappedRow({"id": _number(suite["app"]["databaseId"]), "slug": slug})}
            if slug == "github-actions":
                values["details_url"] = values["html_url"] = _text(run["detailsUrl"])
            rows.append(MappedRow(values, absent=("created_at",)))
    identifiers = [row["id"] for row in rows]
    if len(rows) > PAGE or len(identifiers) != len(set(identifiers)):
        raise _Unusable
    return sorted(rows, key=lambda row: row["id"], reverse=True)


def _pages(name: str, rows: list[Any], *, alias: bool = False) -> dict[str, Any]:
    """Return every page of a complete list, with the empty page that ends an exact multiple."""
    found = {}
    for page in range(1, len(rows) // PAGE + 2):
        selected = rows[(page - 1) * PAGE:page * PAGE]
        found[f"{name}?page={page}&per_page={PAGE}"] = selected
        if alias:
            found[f"{name}?per_page={PAGE}&page={page}"] = selected
    return found


class _Reader:
    def __init__(self, graphql: Callable[[str, dict[str, Any]], dict[str, Any]], repository: str) -> None:
        self._graphql = graphql
        self.repository = repository
        self.prefix = f"repos/{repository}"
        self.queries = self.cost = 0
        self.values: dict[str, Any] = {}
        self.units: dict[str, Unit] = {}

    def _query(self, fields: list[str], types: dict[str, str], variables: dict[str, Any]) -> dict[str, Any]:
        owner, name = self.repository.split("/", 1)
        types = {"owner": "String!", "name": "String!", **types}
        text = " ".join(fields)
        used: list[str] = []
        pending = re.findall(r"\.\.\.([A-Z])\b", text)
        while pending:
            fragment = pending.pop()
            if fragment not in used:
                used.append(fragment)
                pending.extend(re.findall(r"\.\.\.([A-Z])\b", _FRAGMENTS[fragment]))
        query = (f"query({','.join(f'${key}:{kind}' for key, kind in types.items())})"
                 "{rateLimit{cost} repository(owner:$owner,name:$name,followRenames:false)"
                 f"{{nameWithOwner {text}}}}} " + " ".join(_FRAGMENTS[item] for item in sorted(used)))
        data = self._graphql(query, {"owner": owner, "name": name, **variables})
        self.queries += 1
        repository = data.get("repository") if isinstance(data, dict) else None
        full_name = repository.get("nameWithOwner") if isinstance(repository, dict) else None
        if not isinstance(full_name, str) or full_name.casefold() != self.repository.casefold():
            raise GitHubError("a combined GitHub read returned no matching repository")
        limit = data.get("rateLimit")
        cost = limit.get("cost") if isinstance(limit, dict) else None
        self.cost += cost if type(cost) is int else 0
        return repository

    def _put(self, unit: Unit, build: Callable[[], dict[str, Any]]) -> None:
        try:
            found = build()
        except (_Unusable, AttributeError, IndexError, KeyError, TypeError, ValueError):
            return
        self.values.update(found)
        self.units.update((name, unit) for name in found)

    def read(self, units: list[Unit]) -> None:
        fields, types, variables = [], {}, {}
        for index, unit in enumerate(units):
            alias = f"u{index}"
            if unit.kind == "repository":
                fields.append("...R")
                continue
            types[alias] = {"branch": "String!", "issue": "Int!", "pull": "Int!", "commit": "GitObjectID!",
                            "pulls": "String!"}[unit.kind]
            variables[alias] = f"refs/heads/{unit.key[0]}" if unit.kind == "branch" else unit.key[0]
            if unit.kind == "pulls":
                types[f"{alias}h"], variables[f"{alias}h"] = "String!", unit.key[1]
            fields.append(f"{alias}:" + {
                "branch": f"ref(qualifiedName:${alias}){{name target{{__typename oid}}}}",
                "issue": f"issueOrPullRequest(number:${alias}){{__typename ...on Issue{{...I}} "
                         "...on PullRequest{number comments(first:100){...M}}}",
                "pull": f"pullRequest(number:${alias}){{...P}}",
                "commit": f"object(oid:${alias}){{__typename ...on Commit{{...K ...S}}}}",
                "pulls": f"pullRequests(first:100,baseRefName:${alias},headRefName:${alias}h,"
                         "orderBy:{field:CREATED_AT,direction:DESC}){totalCount nodes{...L}}",
            }[unit.kind])
        data = self._query(fields, types, variables)
        name = data["nameWithOwner"]
        for index, unit in enumerate(units):
            row = data if unit.kind == "repository" else data.get(f"u{index}")
            if row is not None:
                getattr(self, f"_{unit.kind}_values")(unit, row, name)

    def _repository_values(self, unit: Unit, row: Any, _name: str) -> None:
        self._put(unit, lambda: {self.prefix: _repository(row)})

    def _branch_values(self, unit: Unit, row: Any, _name: str) -> None:
        def build() -> dict[str, Any]:
            if row["name"] != unit.key[0] or row["target"]["__typename"] != "Commit":
                raise _Unusable
            # REST derives "protected" from more than one policy, so it stays unconverted.
            value = MappedRow({"name": row["name"], "commit": MappedRow({"sha": _sha(row["target"]["oid"])})})
            return {branch_name(self.repository, unit.key[0]): value}
        self._put(unit, build)

    def _comments(self, row: Any, number: int, name: str) -> list[MappedRow]:
        connection = row["comments"]
        total, rows, pages = connection["totalCount"], [], 0
        while True:
            pages += 1
            info = connection["pageInfo"]
            if (type(total) is not int or connection["totalCount"] != total or pages > _MAX_COMMENT_PAGES
                    or not isinstance(connection["nodes"], list)):
                raise _Unusable
            rows.extend(connection["nodes"])
            if not _flag(info["hasNextPage"]):
                break
            variables = {"number": number, "cursor": _text(info["endCursor"])}
            data = self._query(
                ["page:issueOrPullRequest(number:$number){...on Issue{comments(first:100,after:$cursor){...M}} "
                 "...on PullRequest{comments(first:100,after:$cursor){...M}}}"],
                {"number": "Int!", "cursor": "String!"}, variables)
            connection = data["page"]["comments"]
        comments = [_comment(item, name, number) for item in rows]
        identifiers = [item["id"] for item in comments]
        if len(rows) != total or identifiers != sorted(set(identifiers)):
            raise _Unusable
        return comments

    def _issue_values(self, unit: Unit, row: Any, name: str) -> None:
        number = unit.key[0]

        def conversation() -> dict[str, Any]:
            rows = self._comments(row, number, name)
            return {**_pages(f"{self.prefix}/issues/{number}/comments", rows, alias=True),
                    **{f"{self.prefix}/issues/comments/{item['id']}": item for item in rows}}

        if row.get("number") != number:
            return
        if row.get("__typename") == "Issue":
            self._put(unit, lambda: {f"{self.prefix}/issues/{number}": _issue(row, name)})
        self._put(unit, conversation)

    def _pull_values(self, unit: Unit, row: Any, name: str) -> None:
        number = unit.key[0]
        base = f"{self.prefix}/pulls/{number}"
        if row.get("number") != number:
            return
        self._put(unit, lambda: {base: _pull(row, name)})
        self._put(unit, lambda: _pages(f"{base}/files", [_file(item) for item in _nodes(row["files"])]))
        self._put(unit, lambda: _pages(f"{base}/reviews", _reviews(row["reviews"])))

        def commits() -> dict[str, Any]:
            rows = _nodes(row["commits"])
            if not rows or rows[-1]["commit"]["oid"] != row["headRefOid"]:
                raise _Unusable
            return {**_pages(f"{base}/commits", [_listed_commit(item) for item in rows]),
                    **{f"{self.prefix}/git/commits/{item['commit']['oid']}": _commit(item["commit"])
                       for item in rows}}

        def head_runs() -> dict[str, Any]:
            commit = row["last"]["nodes"][0]["commit"]
            if commit["oid"] != row["headRefOid"]:
                raise _Unusable
            return self._runs(commit)

        self._put(unit, commits)
        self._put(unit, head_runs)
        if row.get("mergeCommit") is not None:
            self._put(unit, lambda: {f"{self.prefix}/git/commits/{row['mergeCommit']['oid']}":
                                     _commit(row["mergeCommit"])})

    def _runs(self, commit: Any) -> dict[str, Any]:
        rows = _check_runs(commit)
        name = f"{self.prefix}/commits/{commit['oid']}/check-runs?filter=all&page="
        found: dict[str, Any] = {
            f"{name}1&per_page={PAGE}": MappedRow({"total_count": len(rows), "check_runs": rows})}
        if len(rows) == PAGE:
            found[f"{name}2&per_page={PAGE}"] = MappedRow({"total_count": len(rows), "check_runs": []})
        found.update((f"{self.prefix}/check-runs/{row['id']}", row) for row in rows)
        return found

    def _commit_values(self, unit: Unit, row: Any, _name: str) -> None:
        if row.get("__typename") == "Commit" and row.get("oid") == unit.key[0]:
            self._put(unit, lambda: {f"{self.prefix}/git/commits/{row['oid']}": _commit(row)})
            self._put(unit, lambda: self._runs(row))

    def _pulls_values(self, unit: Unit, row: Any, name: str) -> None:
        base, head, query = unit.key

        def build() -> dict[str, Any]:
            owner = self.repository.split("/")[0].casefold()
            selected = []
            for item in _nodes(row, PAGE - 1):
                pull = _listed_pull(item, name)
                if pull["base"]["ref"] != base or pull["head"]["ref"] != head:
                    raise _Unusable
                if pull["head"]["repo"]["owner"]["login"].casefold() == owner:
                    selected.append(pull)
            return {f"{self.prefix}/pulls?{query}": selected}
        self._put(unit, build)


def branch_name(repository: str, ref: str) -> str:
    return f"repos/{repository}/branches/{quote(ref, safe='')}"


class CombinedRead(NamedTuple):
    values: dict[str, Any]
    units: dict[str, Unit]
    queries: int
    cost: int


def combined_read(graphql: Callable[[str, dict[str, Any]], dict[str, Any]], repository: str,
                  units: Iterable[Unit]) -> CombinedRead:
    """Read units and return the REST-shaped resources that could be converted exactly.

    A failed query raises. A resource that is missing here must be read through
    REST; it is not evidence that the resource does not exist.
    """
    ordered = sorted(set(units), key=lambda unit: (unit.kind, tuple(map(str, unit.key))))
    reader = _Reader(graphql, repository)
    for start in range(0, len(ordered), _UNITS_PER_QUERY):
        reader.read(ordered[start:start + _UNITS_PER_QUERY])
    return CombinedRead(reader.values, reader.units, reader.queries, reader.cost)
