# Public repository security review — 2026-09-08

The user authorized checking repository privacy, fixing publication risks and
pushing the completed project changes. The review covers the pending working
tree, actual staged content, public Git history and GitHub protection settings.

## Findings and remediation

| Surface | Observed finding | Remediation |
|---|---|---|
| Environment files | The real `.env` is ignored and untracked; only `.env.example` is tracked | Retain local values; expand environment/private-key ignore rules and reject risky file names even for empty/binary files |
| Local research artifacts | Six PDFs with personal/affiliation metadata and related images were eligible for accidental addition under `tmp/` | Ignore the entire root `tmp/`; preserve all original local files |
| Site-specific demo defaults | Camera paths and visibility bindings identified a particular facility scene | Move the existing values into an ignored local preset; publish neutral defaults while retaining serialized-key compatibility |
| Publication gate | Existing checks lacked deployment IP/email/file-name rules and did not inspect the actual staging index | Extend the maintained scanner and add staged-blob checks to the local pre-commit hook |
| GitHub enforcement | Repository Secret Scanning and Push Protection were disabled | Enable both; add a read-only public-hygiene workflow with a pinned checkout action |
| Commit identity | One personal email appeared in author and committer metadata of 236 public commits | Use the owner's GitHub noreply identity for future commits; retain existing history |

The email is attribution/contact information, not an authentication credential.
It carries privacy and unwanted-contact risk; its presence alone does not show
an account compromise. The user was informed of the address and rewrite impact.
No history rewrite or force-push was authorized or performed.

## Public-history evidence

The initial public branch was `abf95c5c85a6ce3fbc1127dc7669fd562ac6502d`.
It matched local HEAD and had no pending commits at the start of this review.

- Inspected 675 reachable public commits, their messages and 3,391 unique blobs
  totalling 84,624,407 bytes. No blob was omitted by a size cutoff.
- Found no actual `.env`/private-key file names, recognized secret literals,
  user-specific paths, deployment IPv4/IPv6 addresses or personal email literals
  in the scanned public file/commit-message content.
- Commit identity metadata is a separate surface: the personal address occurred
  236 times as author and 236 times as committer. Current HEAD already used a
  noreply address. Changing configuration does not alter older commit metadata.
- Gitleaks 8.30.1, downloaded from its official release and checksum-verified,
  found no recognized secrets in the public history. It reported 659 scanned
  commit diffs; this differs from the 675 reachable-commit count because merge
  commits are included in the latter.
- The eleven historical binary blobs (USD and PNG) received printable-byte
  scanning only. Compressed content and rendered pixels were not fully examined.
  These observations do not prove that every historical image is private.

Private audit evidence remains under ignored
`workspaces/isaac/scratch/public-push-20260908/`. It does not contain copies of
credential values; public reports omit the personal email and private site paths.

## Validation and publication boundary

The integrated quality gate passed all nine checks in 164.89 seconds
(`db7a136dbddf4cba95d587f24afbd4a5`): 2,050 tests passed and 16 were skipped;
Ruff, mypy, compilation, MCP synchronization, public hygiene, wheel inspection
and the locked dependency audit passed. The audit found no known dependency
vulnerabilities at this run. The final small private-file-name guard also passed
its targeted regression and Ruff checks.

The reviewed publication candidates contained no binary files, actual `.env`,
private site preset or root `tmp/` content. GitHub protection enablement was
confirmed through the repository API. Workflow syntax, read-only permissions
and the pinned checkout action were checked locally before publication.

The final publication checks cover the integrated working tree, stage and commit
range. The staged-blob regression includes a real rejected commit whose `.env`
was removed only from the working copy, followed by a successful clean commit.
Scanner regressions distinguish valid placeholders from deployment values and
ensure redacted findings do not disclose matched sensitive content.

The local site preset preserves existing defaults on this checkout. A public
clone uses neutral settings, and saved Stage metadata remains authoritative.
Native Kit UI/Stage behavior was not rerun during this publication task; config
parsing, fallback, serialization and visibility selection receive offline tests.
The private preset must also be excluded from manually built public archives;
Git ignore rules do not filter a folder ZIP or a USD containing saved site data.

This publication preserves prior project work and uses an ordinary push to
`main`. Historical attribution and older site configuration can remain reachable
in earlier commits; the working-tree cleanup does not remove existing forks,
clones or cached views. No claim of total historical erasure is made.

Context read includes root/scripts/tests/docs and Extension `CLAUDE.md` routing,
the public-repo-hygiene and extension-reload invariants, and the
public-history-leak runbook. The final response records the published revision
and observed GitHub workflow result.

## References

- [GitHub commit email settings](https://docs.github.com/en/account-and-profile/how-tos/email-preferences/setting-your-commit-email-address)
- [GitHub history cleanup and its side effects](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository)
- [GitHub push protection](https://docs.github.com/en/code-security/how-tos/secure-your-secrets/prevent-future-leaks/enable-push-protection)
