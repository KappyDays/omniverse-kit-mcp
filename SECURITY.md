# Security Policy

## Supported Versions

Security fixes target the current `main` branch.

## Reporting a Vulnerability

Please report security issues privately through GitHub's private vulnerability
reporting for this repository, or contact the maintainer through the GitHub
profile linked from the repository owner account.

Do not include API keys, local `.env` contents, proprietary Kit install paths,
or private scene assets in public issues.

## Preventing accidental publication

- Keep real environment files, private keys, local research documents and site
  bindings in ignored local paths. `.env.example` must contain placeholders.
- Run `scripts/review_public_hygiene.py --redact-samples` before pushing and
  `--staged --skip-history --redact-samples` before committing. Install the
  supplied pre-commit hook to check the actual staged blobs automatically.
- The GitHub public-hygiene workflow checks new commits. Enable repository
  Secret Scanning and Push Protection to detect supported credential formats
  and block recognized secrets at push time.
- Inspect images, PDFs and commit identity metadata separately. These checks
  do not establish that every binary or historical attribution is private.

An optional private scene preset for the mouse-interaction demo is
`kkr-extensions/omni.mycompany.usd_mouse_interact_demo/local_scene_defaults.json`.
It is ignored by Git; the published defaults contain no site camera bindings.
Build public archives from reviewed tracked files. A manual folder ZIP can still
include ignored presets or private USD metadata, so Git ignore rules alone do
not protect those archives.

For an already-published credential, revoke/rotate it before history cleanup.
See `docs/runbooks/public-history-leak.md`; a normal redaction commit cannot
erase data in earlier commits, forks or existing clones.

## Local Runtime Notes

This project drives local Kit applications through loopback REST endpoints such
as `http://127.0.0.1:8111`. Treat those endpoints as trusted local developer
interfaces and do not expose them to untrusted networks. The launcher and the
bundled validation extension explicitly bind the HTTP transport to
`127.0.0.1`; retain that setting in custom Kit configurations.

The full MCP profile includes elevated developer operations, including Kit
command execution and Python execution inside the controlled Kit process.
These are not a remote sandbox or a multi-tenant API. Use the narrower
`app`/`core` tool profile when those capabilities are unnecessary, keep the
MCP stdio endpoint and REST port local, and never route either through a public
proxy or shared network listener.
