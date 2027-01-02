"""Write the text of an approval request for the owner (REQ-APR-001, REQ-APR-002, REQ-APR-005).

The text comes from the approved subject and the saved records. It shows no SHA, comment ID, or
operation name. This module reads no file and no GitHub data, so each fact is an argument.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Iterable

from .adc import _outside_h2
from .approval_order import APPROVE_LABEL, REJECT_LABEL

REPLY = (f"「{APPROVE_LABEL}」または「{REJECT_LABEL}」のボタンを選んでください。"
         "ボタンが出ないときは、どちらかの文だけを送ってください。")
NONE = "なし"
# The question dialog of Claude Code refuses a text above "about 2,000 characters". It gives no exact value.
REQUEST_LIMIT = 1_900
# The longest form of each value that an early check cannot know.
_NUMBER, _COMMENT, _FINDINGS = 99_999, 999_999_999_999, 999
_TITLE = {"approval summary", "承認の要約"}
_PARTS = {
    "changes": ("何が変わるか", {"what changes", "何が変わるか"}),
    "unchanged": ("変わらないこと", {"what stays the same", "変わらないこと"}),
    "notes": ("知っておくこと", {"what to know", "知っておくこと"}),
}
EFFECTS = {
    "ADC_APPROVE": "この内容を作業の契約として Issue に公開し、実装を始めます。",
    "ADC_SUPERSEDE": "作業の契約を、この内容に差し替えます。",
    "ADC_POINTER_REPAIR": "Issue にある契約の参照の誤りを直します。契約の内容は変えません。",
    "USER_REVIEW": "承認を Issue に記録します。main への取り込みは含みません。",
    "USER_REVIEW_REWORK": "差し戻しを Issue に記録し、修正の作業に戻ります。",
    "USER_REVIEW_REWORK_RECOVERY": "途中で止まった差し戻しの記録を直し、修正の作業に戻ります。",
    "PR_MERGE": "この PR を取り込みます。",
    "ISSUE_CLOSE": "Issue を閉じます。",
    "RULESET_PLAN_APPLY": "repository の保護の設定を、計画のとおりに変えます。",
    "OWNER_RECOVERY": "止まった作業を、計画のとおりに復旧します。",
    "OWNER_EXCEPTION_CONTINUE": "通っていない検査があるまま、例外として作業を続けます。",
    "OWNER_EXCEPTION_COMPLETE": "通っていない検査があるまま、例外として完了の扱いにします。",
    "EXECUTION_ADOPTION": "すでに始まっている作業を、この手順の対象にします。",
}
QUESTIONS = {
    "ADC_APPROVE": "の作業内容を承認しますか？", "ADC_SUPERSEDE": "の作業内容の変更を承認しますか？",
    "USER_REVIEW": "の結果を承認しますか？", "USER_REVIEW_REWORK": "の差し戻しを記録しますか？",
    "PR_MERGE": "の PR を取り込みますか？", "ISSUE_CLOSE": "の Issue を閉じますか？",
}


# A SHA, a short SHA with a digit and a letter, a comment ID, and an operation name. None helps an owner to decide.
_IDENTIFIER = re.compile(
    r"(?<![0-9A-Za-z])(?:[0-9a-fA-F]{64}|[0-9a-fA-F]{40}|(?=[a-fA-F]*[0-9])(?=[0-9]*[a-fA-F])[0-9a-fA-F]{7,64}"
    r"|[0-9]{9,})(?![0-9A-Za-z])|(?<![0-9A-Z_])(?:" + "|".join(sorted(EFFECTS, key=len, reverse=True))
    + r")(?![0-9A-Z_])")


class ApprovalRequestError(ValueError):
    pass


@dataclass(frozen=True)
class Summary:
    changes: tuple[str, ...]
    unchanged: tuple[str, ...]
    notes: tuple[str, ...]


def read_summary(text: Any, source: str) -> Summary:
    """Read the section that the author wrote for the owner. Each of its three parts is a list."""
    help_text = ("write `## Approval summary` with `### What changes`, `### What stays the same`, and "
                 f"`### What to know`, each with a list; write `- {NONE}` when a part has no content")
    if not isinstance(text, str):
        raise ApprovalRequestError(f"{source} has no text; {help_text}")
    text = text.replace("\r\n", "\n")
    headings = _outside_h2(text)
    found = [index for index, (_start, title) in enumerate(headings) if title.strip().casefold() in _TITLE]
    if len(found) != 1:
        raise ApprovalRequestError(f"{source} needs exactly one approval summary; {help_text}")
    start = headings[found[0]][0]
    end = headings[found[0] + 1][0] if found[0] + 1 < len(headings) else len(text)
    parts: dict[str, list[str]] = {}
    current: list[str] | None = None
    for line in text[start:end].splitlines()[1:]:
        heading = re.match(r"^###[ \t]+(.+?)[ \t]*$", line)
        if heading:
            name = next((key for key, (_label, titles) in _PARTS.items()
                         if heading.group(1).casefold() in titles), None)
            if name is None or name in parts:
                raise ApprovalRequestError(f"the approval summary of {source} has an unknown or repeated part: "
                                           f"{heading.group(1)}; {help_text}")
            current = parts.setdefault(name, [])
        elif not line.strip():
            continue
        elif current is not None and re.match(r"^[-*] +\S", line):
            current.append(line[2:].strip())
        elif current and re.match(r"^ {2,}[^\s\-*]", line):
            # Japanese lines join without a space. Words of other languages need one.
            space = " " if current[-1][-1].isascii() and line.strip()[0].isascii() else ""
            current[-1] += space + line.strip()
        else:
            raise ApprovalRequestError(f"the approval summary of {source} may contain only lists: {line.strip()[:60]}")
    if set(parts) != set(_PARTS) or any(not rows for rows in parts.values()):
        raise ApprovalRequestError(f"the approval summary of {source} is not complete; {help_text}")
    if parts["changes"] == [NONE]:
        raise ApprovalRequestError(f"the approval summary of {source} names no change")
    identifier = _IDENTIFIER.search(text[start:end])
    if identifier:
        raise ApprovalRequestError(f"the approval summary of {source} contains {identifier.group(0)}; "
                                   "describe a SHA, a comment, or an operation in words")
    return Summary(**{name: tuple(parts[name]) for name in _PARTS})


def request_length(text: str) -> int:
    """Count UTF-16 units, as the program of the question dialog does."""
    return len(text.encode("utf-16-le", errors="surrogatepass")) // 2


def check_length(text: str, source: str) -> str:
    """Return a request that fits into the question dialog."""
    length = request_length(text)
    if length > REQUEST_LIMIT:
        raise ApprovalRequestError(
            f"the request with the approval summary of {source} has {length:,} characters, but it can have at most "
            f"{REQUEST_LIMIT:,}; shorten the approval summary")
    return text


def _title(value: Any) -> str:
    """Return the Issue title in one line without its leading tags."""
    text = " ".join(value.split()) if isinstance(value, str) else ""
    return plain_fact(re.sub(r"^(?:\[[^\]]*\]\s*)+", "", text)) or "題名のない作業"


def plain_fact(text: str, limit: int = 300) -> str:
    """Return one line of a record without the identifiers, which an owner cannot read."""
    text = _IDENTIFIER.sub("（識別子）", " ".join(text.split()))
    return text if len(text) <= limit else text[:limit] + "…"


def _part(name: str, rows: Iterable[str]) -> list[str]:
    return [f"**{name}**", *(f"- {row}" for row in rows), ""]


def _request(question: str, body: list[str], effect: str, number: int) -> str:
    """The number makes each text belong to one plan, because two plans can have equal facts."""
    return "\n".join([f"## {question}", "", *body, f"**承認すると**：{effect}", "",
                      f"**依頼の番号**：{number}（内容が変わると、新しい番号の依頼になります）", "", REPLY])


def contract_request(operation: str, *, issue: int, title: Any, summary: Summary, link: str | None,
                     file_name: str, number: int) -> str:
    """Ask for one contract. Without a link, the agent attaches the file that the text names."""
    full = f"[契約案を開く]({link})" if link is not None else f"添付の `{file_name}`"
    return _request(f"「{_title(title)}」（#{issue}）{QUESTIONS[operation]}", [
        *_part(_PARTS["changes"][0], summary.changes), *_part(_PARTS["unchanged"][0], summary.unchanged),
        *_part(_PARTS["notes"][0], summary.notes), f"**契約の全文**：{full}", "",
    ], EFFECTS[operation], number)


def contract_link(repository: str, issue: int, comment: int) -> str:
    return f"https://github.com/{repository}/issues/{issue}#issuecomment-{comment}"


def contract_file(issue: int, number: int) -> str:
    """Name the attached file. It has the number of the request, so a file of an earlier request is not the named one."""
    return f"contract-{issue}-request-{number}.md"


def longest_contract_request(*, repository: str, issue: int, title: Any, summary: Summary) -> str:
    """Write the longest request that this summary can get before the operation and the comment are known."""
    return max((contract_request(operation, issue=issue, title=title, summary=summary, link=link,
                                 file_name=contract_file(issue, _NUMBER), number=_NUMBER)
                for operation in ("ADC_APPROVE", "ADC_SUPERSEDE")
                for link in (None, contract_link(repository, issue, _COMMENT))), key=request_length)


def title_space(*, repository: str, issue: int, summary: Summary) -> int:
    """Return how many characters the title of the Issue can have."""
    one = longest_contract_request(repository=repository, issue=issue, title="x", summary=summary)
    return REQUEST_LIMIT - request_length(one) + 1


def longest_review_request(**values: Any) -> str:
    """Write the longest request that this summary can get before the results of the work are known."""
    return _review(**values, checks=_NUMBER, number=_NUMBER, review_limited=True, left=[_left(_FINDINGS)])


def _left(count: int) -> str:
    return f"直せない指摘が{count}件残っています。説明の全文は、この依頼の前に会話で送りました。"


def review_request(*, explained: Iterable[str], **values: Any) -> tuple[str, bool]:
    """Ask for the result and its merge, and tell whether the text has the description of each open finding.

    Descriptions that do not fit are replaced by their number. The agent then sends them before the request.
    """
    rows = [f"直せない指摘が残っています：{row}" for row in explained]
    text = _review(**values, left=rows)
    if not rows or request_length(text) <= REQUEST_LIMIT:
        return text, True
    return _review(**values, left=[_left(len(rows))]), False


def _review(*, issue: int, title: Any, pr: int, pr_url: str, base: str, summary: Summary,
            checks: int, ci: Iterable[str], review_limited: bool, left: list[str], number: int) -> str:
    """Every named check passed, because Readiness requires it."""
    review = "合格。直せる指摘は残っていません"
    if review_limited:
        review += "（レビュー役の識別情報の一部は、確認できていません）"
    results = [f"計画した確認：{checks}件すべて合格", f"CI：{'、'.join(ci)} がすべて合格", f"独立レビュー：{review}"]
    notes = [row for row in summary.notes if row != NONE] + left
    return _request(f"「{_title(title)}」（[PR #{pr}]({pr_url})）を {base} に取り込みますか？", [
        *_part("できあがったもの", summary.changes), *_part(_PARTS["unchanged"][0], summary.unchanged),
        *_part("確認の結果", results), *_part(_PARTS["notes"][0], notes or [NONE]),
    ], f"PR #{pr} を {base} に取り込み、Issue #{issue} を閉じます。取り込みの承認は、改めて求めません。"
       "承認の後に内容や検査の結果が変わった場合は、取り込まずに止まります。", number)


def other_request(operation: str, *, issue: int, title: Any, pr: int | None, number: int,
                  facts: Iterable[str] = (), effect: str | None = None) -> str:
    """Ask for an operation that has no summary of an author."""
    target = f"「{_title(title)}」（#{issue}" + (f"、PR #{pr}" if pr is not None else "") + "）"
    question = target + QUESTIONS.get(operation, "について、次の操作を承認しますか？")
    rows = [row for row in facts if row]
    return _request(question, _part(_PARTS["notes"][0], [plain_fact(row) for row in rows])
                    if rows else [], effect or EFFECTS[operation], number)
