# Google Antigravity plugin package

This generated P-ASES package has an Antigravity-specific root `plugin.json` and the canonical 17 host-neutral Skills under `skills/`. The plugin slug is `p-ases`. Third-party GitHub marketplace support has not been confirmed, so install locally from `dist/antigravity` or use the versioned Antigravity Release ZIP with `SHA256SUMS`. Load the package with an Antigravity 2.0 CLI or IDE installation to run a product smoke test.

To use the CLI from a consumer checkout, install this directory with `python -m pip install /path/to/dist/antigravity`, then run `python -m p_ases --help`. `python -m p_ases project status` reads an existing profile without initializing or changing it. The source of truth is `workflow/`, `runtime/p_ases/`, and this adapter. Run `python tools/build_dist.py` after editing canonical files.

Host-managed worktree support in Antigravity is unverified. With `workspace.isolation=auto`, the `work-execution` Skill uses the current-checkout flow; `required` blocks before source edits when no verified native isolation capability is available.

The host owns the orchestration. The complete rules are in these files of this package:

- `standards/lifecycle.md`: the order of the work, corrections, Readiness, the User Review session, and live Admin commands.
- `skills/delivery-control/SKILL.md`: Review Readiness and Final Delivery.
- `skills/user-review/SKILL.md`: the user's decision, and a change request after User Review starts.

The owner authorization route is specified for standard Codex and Claude Code only. Make ADC approval, User Review, and PR merge decisions from one of those hosts, not from Antigravity.

Main rules for each Issue:

- Fix every Independent Review finding that the work can fix, of any severity, in `execution`; the same child reviews each changed HEAD.
- Do not move `verification` back to `execution` implicitly.
- The contract and User Review each need their own approval. The request for User Review also names the merge, so the merge of the unchanged pull request needs no other reply.

Independent Review needs a dedicated child that the Antigravity host spawned and joined. Follow `skills/independent-review/SKILL.md`. Do not substitute a second prompt in the implementation context, a human fallback, or User Review. Host support for delegation and for reporting the host IDs remains host-specific.

### Approval order and Git hooks

This package has no host hooks, because the Antigravity hook contract is unverified. `delivery owner-authorize-commit` stops for an ordinary Issue unless the approval order is recorded. Use a standard Codex or Claude Code session for it.

The optional commit and push guard is described in `standards/lifecycle.md`. Install it only when the user agreed.

### Live Admin boundary

Antigravity sessions are not admitted for live Admin work. Use an owner-controlled local interactive Codex or Claude Code session, or an owner-controlled local VM. The complete rules are in `standards/lifecycle.md`.
