# Public Repo Hygiene Invariant

Read this before any commit/push intended for a public branch.

## Required Gate

Run the current-tree and pending-history guard before push:

```powershell
.\.venv\Scripts\python.exe scripts\review_public_hygiene.py
```

Before commit, inspect the actual index as well. A clean working copy does not
prove that an older staged blob is safe:

```powershell
uv run --isolated --locked python scripts/review_public_hygiene.py --staged --skip-history --redact-samples
```

Install `scripts/install_pre_commit_hook.py` once per clone to enforce that
index check. The public-hygiene GitHub workflow checks the checkout and the new
commit range on pushes and pull requests. GitHub Secret Scanning and Push
Protection complement this local scanner; neither replaces file review.

For an explicit review range, use:

```powershell
.\.venv\Scripts\python.exe scripts\review_public_hygiene.py --base <base> --head HEAD
```

For a session/day audit after commits may already have been pushed, use:

```powershell
.\.venv\Scripts\python.exe scripts\review_public_hygiene.py --today --head HEAD
.\.venv\Scripts\python.exe scripts\review_public_hygiene.py --date 2026-06-23 --head HEAD
.\.venv\Scripts\python.exe scripts\review_public_hygiene.py --since "2026-06-23 00:00" --head HEAD
```

For output that may be copied into a public-safe review note, add
`--redact-samples` so project paths and finding samples are masked while the
scan logic and finding counts stay unchanged.

The current-tree scan includes tracked files plus untracked, non-ignored files
from `git ls-files --others --exclude-standard`; ignored local evidence caches
stay outside the public gate. The default history scan uses the current branch
upstream merge-base through `HEAD`, so local commits that are about to be pushed
are reviewed. `--today` expands to local midnight for the current day and is the
preferred quick command for "all commits pushed or prepared today" reviews.
Use `--date YYYY-MM-DD` when reviewing a named day after local midnight has
already moved on.
History findings are classified against the current upstream or `origin/main`:
`already_public` means the commit is reachable from that public ref, and
`pending_push` means it is still only in the scanned local range.
For `already_public` findings, the guard also reports `public-ref-current`:
`present_on_public_ref` means the current public ref tree still contains the
same class of finding, while `absent_from_public_ref` means the public ref only
retains it in reachable history.
Text and JSON output also include `push-decision` / `push_decision` with
`normal_push_allowed`. Treat `normal_push_allowed=false` as a stop signal for
normal public pushes until the reported `next_action` is handled.

## Blocking Findings

- User-specific paths such as real Windows/MSYS user-home paths, Codex local
  worktree paths, and sanitized local path slugs.
- Labeled process IDs such as `pid` or `process_id` numeric values.
- Labeled worker/thread UUIDs such as `thread_id`, `worker_id`,
  `worker_thread_id`, or `pendingWorktreeId` values.
- Secret-like literals such as private keys and common token prefixes.
- Actual environment/credential/private-key files, including empty or binary
  files. Reviewed `.example`, `.sample` and `.template` files still receive
  content scanning; renaming a secret file as a template does not make it safe.
- Personal/organizational email literals and deployment IP addresses. Reserved
  example domains, GitHub noreply identities, loopback/bind addresses and
  explicit documentation ranges are valid examples. Use placeholders for real
  deployments and keep site configuration local.
- Tracked generated local references under `docs/references/extensions*`,
  `docs/references/app-specific/`, `docs/references/testbed-snapshot/`, or
  `docs/references/official-assets/`.

## Evidence Rules

- Public artifacts may include hashes, counts, ports, and redacted placeholders.
- Keep local research PDFs, captures and audit downloads under ignored `tmp/`.
  Binary contents, image text and commit identity metadata need separate review;
  a clean text scan is not proof that they contain no personal information.
- Use the GitHub-provided noreply email for new public commits. A configuration
  change does not alter author/committer identities already in public history.
- Redact local install roots, temp paths, worker/thread IDs, process IDs, and
  raw generated catalog/cache paths.
- If a finding was already pushed, report it clearly. Do not rewrite history or
  force-push without explicit user approval. Use
  `docs/runbooks/public-history-leak.md` to prepare a non-destructive
  remediation plan.

## Related Checks

- `tests/unit/test_public_repo_hygiene.py`
- `docs/runbooks/public-history-leak.md`
- `git diff --check`
- `scripts/verify_mcp_sync.py` when tool/docs catalog sync is relevant
