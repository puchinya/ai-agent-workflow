# P-ASES repository guidance

- The latest approved ADC of an Issue governs the work for that Issue.
- Preserve the GitHub repository slug `puchinya/ai-agent-workflow`.
- Canonical authored inputs are `workflow/skills/`, `workflow/standards/`, `workflow/templates/`, `runtime/p_ases/`, `adapters/`, and `docs/`.
- The only public Python package is `p_ases`; use `python -m p_ases <namespace> <verb> [args]`. Do not add legacy `agent_workflow` APIs or command aliases.
- Keep GitHub API access in `runtime/p_ases/github.py` and Git subprocess access in `runtime/p_ases/git.py`.
- Treat every slow operation as an improvement target, not only the one being worked on. When a runtime command, gate, or check is slow, measure its wall time and GitHub request count, record both, and propose a reduction. Never save time by dropping a check, weakening fail-closed behavior, or reusing live results across a write.
- Generate `dist/**` and root marketplace JSON only with `python tools/build_dist.py`. Never hand-edit generated outputs.
- Keep the three host packages independent and preserve exact-subject ADC, work-binding, Verification, Acceptance, and delivery checks.
- Implementation and review alone do not authorize PR merges, releases, tag pushes, parent activation, or closing a parent Issue.
- An authorized agent may merge a PR only after the repository owner authorizes the merge of that specific PR at its current HEAD and all applicable GitHub merge requirements are satisfied. For an ordinary Issue, the owner's approval of a User Review whose request named this merge is that authorization ([REQ-APR-003](docs/specs/runtime-spec.md#req-apr-003)); do not ask again. Any other merge needs its own explicit authorization.
- Releases, tag pushes, parent activation, and closing a parent Issue each require separate explicit authorization.
- Passing CI or receiving a code-review PASS is not merge authorization.
