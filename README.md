# P-ASES — Puchinya Agentic Software Engineering System

**[日本語](README.ja.md) | English**

P-ASES is an Issue-centered development workflow for coding agents. It connects **requirements, product specifications, technical designs, implementation, tests, reviews, and delivery** through an Agent Development Contract (ADC) and verifiable GitHub evidence.

It includes 17 portable Skills, Markdown standards and templates, and a Python CLI. Packages are generated for **Codex (OpenAI), Claude Code, and Google Antigravity** from one canonical source tree.

## How the workflow works

An Issue and its approved **ADC** define the scope, decisions, verification obligations, and completion conditions. Product specifications describe *what* must happen; designs describe *how*; test specifications define independent expected outcomes. Implementation is checked against all three.

```mermaid
flowchart TD
  request[Request] --> issue[Issue and approved ADC]
  issue --> req[requirements]
  subgraph child[Single and child Issues]
    req -->|product behavior changes| spec[specification]
    spec -->|technical decisions needed| design[design]
    req -.->|skip specification with a recorded reason| design
    spec -.->|skip design with a recorded reason| ready[ready]
    req -.->|separate specification and design reasons| ready
    design --> ready
    ready --> exec[execution]
    exec --> verify[verification]
    verify -->|bounded pre-review correction| exec
    verify --> review[user-review]
    review -->|in-scope changes| exec
    review -->|new scope| req
    review -->|final user decision, which also permits the merge| merge[merge]
    merge --> closed[GitHub Issue closed]
  end
```

Dotted arrows show conditional skips: specification is required when product behavior must be decided or changed, and design is required when material technical decisions must be made. Each skipped phase needs its own recorded justification. Test specifications, Oracles, and the Verification Plan are established before declaring readiness; they are artifacts, not an additional Issue phase. Changed requirements return to the relevant decision owner before dependent work proceeds. After a failing exact-HEAD Verification or unresolved category-A independent finding, the dedicated `issue verification-rework` operation permits up to three append-only, approved-ADC-scope corrections before User Review starts. Each new HEAD must pass all technical gates and a review of that HEAD by the same native child; D (optional improvements) does not block by its severity, but every finding that the work can fix is fixed before User Review. Once User Review begins, changes require the authenticated `CHANGES_REQUESTED` lifecycle.

| Phase | Purpose |
| --- | --- |
| `requirements` | Scope, requirements, acceptance outcomes, and approved ADC |
| `specification` | Confirm observable product behavior in `docs/specs/` when applicable |
| `design` | Confirm architecture, ownership, failures, and compatibility in `docs/design/` when applicable |
| `ready` | Decisions and independent test/verification criteria are ready for execution |
| `execution` | Implement and test on an Issue-scoped branch, then commit, push, and open a PR |
| `verification` | Check the exact PR HEAD, acceptance, CI, self/independent review, and Review Readiness |
| `user-review` | Collect the human user's final decision and handle changes on the same Issue/PR |
| `closed` | Actual GitHub Issue closure after an explicitly authorized merge; no `phase:closed` label |

Parent Issues follow a different lifecycle: `requirements → ready → execution → integration → user-review → closed`. Parent Integration validates the native child-Issue set and dependency DAG, merged PRs, main ancestry, and external evidence. It does not substitute for parent review or activation.

**Important boundaries:** an ADC is not a product specification; CI success is not User Review; an agent self-review is not independent review; human feedback does not automatically grant GitHub merge permission. `BLOCKED`, missing evidence, and untested platforms must be reported as such.

## Getting started

**Requirements:** Python 3.10+, Git, and the `gh` CLI with suitable GitHub authentication for operations that access GitHub. An agent host is needed to run Skills, but the Python CLI can be inspected independently.

For development from this repository:

```sh
python -m pip install -e .
python -m p_ases --help
python -m p_ases project status --root .
```

`project status` **reads** an existing `.agent/project.json` (Schema 2); it does not create one. For an existing open Issue with an approved ADC:

```sh
python -m p_ases context show 123 --repo OWNER/REPO --root .
python -m p_ases adc verify 123 --repo OWNER/REPO
```

Replace `123` and `OWNER/REPO` with a real Issue and repository. `context show` is read-only and does not bind an execution or create a worktree. Use the relevant Skill and `python -m p_ases <namespace> <verb> --help` for an operation's complete argument contract; do not treat the example commands as approval to mutate an Issue or PR.

### Install in an agent host

| Host | Package | Installation route |
| --- | --- | --- |
| Codex / OpenAI | `dist/openai` | Add this repository as a plugin marketplace, then install `p-ases`; see [OpenAI package guide](adapters/openai/README.md) |
| Claude Code | `dist/claude` | Add this repository as a plugin marketplace, then install `p-ases`; see [Claude package guide](adapters/claude/README.md) |
| Google Antigravity | `dist/antigravity` | Local/manual installation; third-party marketplace support has not been confirmed; see [Antigravity guide](adapters/antigravity/README.md) |

Marketplace packages refer to directories **inside this repository**, not to GitHub Release assets. Versioned release ZIPs and `SHA256SUMS` are intended for pinned/offline manual installation. Runtime and host-specific behavior should be smoke-tested in the actual environment; publishing a package is not a host test.

## Documents and responsibilities

| Artifact | Authoritative location | Owns |
| --- | --- | --- |
| Product specification | [`docs/specs/`](docs/specs/) | Observable behavior, constraints, errors, compatibility, requirements (`REQ`) |
| Technical design | [`docs/design/`](docs/design/) | Architecture, ownership, lifecycle, failure behavior, alternatives (`DES`) |
| Test specification | [`docs/testing/`](docs/testing/) | Independent Oracles, test inputs, expected results, evidence links (`TST` / `ORA`) |
| Implementation authority | Issue's approved ADC | Exact changes, decisions, non-goals, tests, reviewer checklist, handoff obligations |
| Status and evidence | GitHub Issue/PR, CI and typed evidence; `docs/status/` only when needed | Observed results, approvals, outstanding blockers |

A durable change records the specification/design/status impact; `unchanged` and `not applicable` require an explanation rather than unnecessary documents. Traceability is **REQ → DES → TST/ORA → evidence**. Consult the [documentation guide](docs/README.md) and [workflow standards](workflow/standards/).

## CLI and Skills

The public interface is `python -m p_ases <namespace> <verb> [args]`.

| Area | CLI namespaces |
| --- | --- |
| Request/Issue/contract | `project`, `context`, `adc`, `issue` |
| Source and execution | `docs`, `work`, `pr` |
| Quality and review | `verification`, `acceptance`, `audit`, `user-review` |
| Final gates | `delivery` |

The canonical [17 Skills](workflow/skills/) cover request intake, ADC authoring and registry, Issue decomposition, product specification, technical design, test specification, work execution and checkpointing, verification and acceptance, contract audit, independent review, self-review, user review, integration validation, and delivery control. Their source is under `workflow/skills/`, with shared standards/templates under `workflow/`. Generated `dist/**` files are **not** edited by hand.

The CLI is a one-shot, Python-standard-library runtime; it does not provide a background service, automatically create host worktrees, or automatically merge, activate, or release. Host-managed isolated workspace support is conditional on the host's ability to honor the exact approved base SHA.

## Validate and develop

The unit tests need a checkout without uncommitted changes, because their result names one commit.

```sh
python -m compileall runtime tools tests
python tools/run_tests.py --output .p_ases/test-results.json
python -m p_ases docs validate --root .
python -m p_ases docs format --check --root .
python tools/validate_pases_traceability.py specification
python tools/validate_pases_traceability.py design
python tools/validate_pases_traceability.py test-oracle
python tools/build_dist.py --check
python tools/validate_dist.py
python tools/validate_parent_acceptance.py 16-skills-package
git diff --check
```

After editing canonical runtime, Skills, standards, templates, or adapters, regenerate generated packages with `python tools/build_dist.py`, then run the checks above. CI covers Ubuntu (Python 3.10/3.14), Windows (3.14), and macOS (3.14); do not claim an unrun host smoke test or platform is verified. Version is defined in `runtime/p_ases/__init__.py` (currently `0.8.0`). Releases are separately authorized tag-based operations.

## Current limitations

The ordinary phase route records `PASES_PHASE_DECISION_V1` evidence for specification, design, and ready transitions. Each stage checks only artifacts required through that stage, and later receipts revalidate the complete predecessor chain and unchanged artifact hashes. Receipts bind the current approved ADC generation to the Issue's dedicated branch and frozen base/worktree. Ready checks canonical links, committed target files and anchors, ADC artifact paths or skip reasons, and executable test sources. An Issue created in the GitHub web interface needs no `kind:*` or `phase:*` label: the kind comes from the native parent and Sub-issue relations, and a new Issue starts at `requirements`. Every ordinary phase change also checks the actual Issue kind, approved ADC, Activation, and Gate Selection; `ready → execution` rereads the current ready receipt before changing labels. These checks verify identity and bytes. They do not judge document meaning or replace human approval. The parent Issue commands of the current runtime support only the parent Issue that P-ASES used for its own migration, not other parent Issues. End-to-end host behavior still depends on repository CI and host smoke tests.

P-ASES uses **fail-closed** gates for missing or stale evidence.

### GitHub Rulesets are optional

A GitHub Ruleset needs administrator permission, so P-ASES does not require one in `solo_owner` review mode. Without a Ruleset, P-ASES still checks the following for the same PR HEAD before an ordinary merge in this mode:

- the approved ADC scope, Verification, Acceptance, required CI, and Independent Review
- the final User Review decision, whose request names the merge of that PR

The `external_reviewer` mode is the default. It needs readable branch protection on GitHub that requires the configured checks and a pull request review, and it blocks without them.

An exception merge needs its own decision by the owner and does not claim that these checks passed. It also follows the branch rules that GitHub reports. The setup merge of Consumer Activation has its own approval and checks.

P-ASES cannot stop a push or merge that does not go through it, for example a merge in the GitHub web interface or a direct push to `main`. If you must stop these too, ask a repository administrator to set up a GitHub Ruleset or branch protection. Only Consumer Activation sets up Rulesets.

## License

See [LICENSE](LICENSE).
