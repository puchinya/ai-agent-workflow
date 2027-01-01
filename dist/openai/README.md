# OpenAI Agent Plugins package

This generated P-ASES package contains portable Agent Plugins metadata at `plugin.json`, the canonical 17 Skills under `skills/`, shared standards/templates, and the local `p_ases` runtime. Register `https://github.com/puchinya/ai-agent-workflow` as a marketplace in Codex, then install `p-ases`. The generated `.agents/plugins/marketplace.json` entry uses `./dist/openai`, resolved inside the marketplace checkout. Refresh the marketplace in Codex after repository updates.

Marketplace installation reads the GitHub repository snapshot; it does not download a Release asset. Use the versioned OpenAI Release ZIP and `SHA256SUMS` when you need a pinned or offline manual install.

To use the CLI from a consumer checkout, install this directory with `python -m pip install /path/to/dist/openai`, then run `python -m p_ases --help`. `python -m p_ases project status` reads an existing profile; it does not initialize or change one. The source of truth is `workflow/`, `runtime/p_ases/`, and this adapter. Run `python tools/build_dist.py` from the repository root after editing canonical files.

For approved ADC work, the `work-execution` Skill resolves the selected base ref and SHA before requesting isolation. Codex's native managed worktree or task-fork capability is preferred when the current surface exposes it. Select the approved starting branch/ref when supported and verify the resulting HEAD equals the selected SHA. If the current surface cannot guarantee that exact base, `workspace.isolation=auto` falls back to the current checkout and `required` blocks before edits. This plugin does not create sibling worktrees or shell out to another Codex process. Product behavior has not been smoke-tested by this repository workflow.

The host owns the orchestration. The complete rules are in these files of this package:

- `standards/lifecycle.md`: the order of the work, corrections, Readiness, the User Review session, and live Admin commands.
- `skills/delivery-control/SKILL.md`: Owner authorization. Each operation needs one exact plan, its `presentation` shown unchanged, and a direct approval in this conversation.
- `skills/user-review/SKILL.md`: the user's decision, and a change request after User Review starts.

Main rules for each Issue:

- Fix every Independent Review finding that the work can fix, of any severity, in `execution`; the same child reviews each changed HEAD.
- Do not move `verification` back to `execution` implicitly.
- The contract and User Review each need their own approval. The request for User Review also names the merge, so the merge of the unchanged pull request needs no other reply.

Independent Review needs a dedicated subagent that the active Codex host created and joined through its native delegation surface. Follow `skills/independent-review/SKILL.md`. A second prompt in the implementation context, a human fallback, or User Review is not a substitute.

### Approval order and Git hooks

This package contains `hooks/hooks.json` with the `Stop` and `UserPromptSubmit` hooks. Codex runs them only after the user reviewed and trusted them. They need `python3` on the `PATH`. They record only digests and times below `.p_ases/`, read no conversation file, and use no network. `delivery owner-authorize-commit` stops for an ordinary Issue unless the plan was shown first and the user's next message approved it. Without active hooks, the owner runs `python -m p_ases delivery owner-authorize-confirm --plan PLAN_PATH` in their own terminal.

The optional commit and push guard is described in `standards/lifecycle.md`. Install it only when the user agreed.

### Live Admin boundary

Live Admin and Activation commands run only in an owner-controlled local interactive Codex session or local VM. The complete rules are in `standards/lifecycle.md`.
