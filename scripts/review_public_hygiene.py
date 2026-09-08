"""Review current tree and pending commit history for public-repo hygiene.

Default use before push:

    .venv/Scripts/python.exe scripts/review_public_hygiene.py

The default history range is the merge-base with the current upstream through
HEAD, so local commits that are about to be pushed are scanned. Pass --base and
--head for an explicit audit range, --since for a session/day audit after
commits have already been pushed, --date for a named local day, or --today for
the current local day.
"""

from __future__ import annotations

import argparse
import ipaddress
import json
import os
import re
import subprocess
import sys
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path


PROJECT = Path(__file__).resolve().parents[1]

DISALLOWED_PATH_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "windows_user_path",
        re.compile(
            r"\b[A-Za-z]:[\\/]+Users[\\/]+(?![$%<{])"
            r"[A-Za-z0-9._-]+(?:[\\/]|$)"
        ),
    ),
    (
        "msys_user_path",
        re.compile(
            r"(?<![A-Za-z0-9_])/[A-Za-z]/Users/(?![$%<{])"
            r"[A-Za-z0-9._-]+(?:/|$)"
        ),
    ),
    (
        "sanitized_windows_user_path",
        re.compile(r"\b[A-Za-z]--Users-(?![$%<{])[A-Za-z0-9._-]+\b"),
    ),
    ("codex_worktree_path", re.compile(r"\.codex[\\/]+worktrees")),
)

SECRET_LIKE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("private_key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("aws_key", re.compile(r"\bAWS_" + r"SECRET_ACCESS_KEY\s*=")),
    ("github_token", re.compile(r"\bghp_" + r"[A-Za-z0-9_]{20,}\b")),
    ("openai_token", re.compile(r"\bsk-" + r"[A-Za-z0-9_-]{20,}\b")),
    ("slack_token", re.compile(r"\bxox" + r"[baprs]-[A-Za-z0-9-]{20,}\b")),
)
SECRET_LIKE_LABELS = frozenset(label for label, _ in SECRET_LIKE_PATTERNS)

_IP_LITERAL = re.compile(
    r"(?<![\w:])(?:[0-9a-fA-F]{0,4}:){2,}[0-9a-fA-F:.]*(?:%[\w.-]+)?(?![\w:])"
    r"|(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?![\w.])"
)
_EMAIL_LITERAL = re.compile(
    r"(?<![\w.+-])[A-Za-z0-9][A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]*@"
    r"[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,63}(?![\w.-])"
)
_DOCUMENTATION_NETWORKS = tuple(ipaddress.ip_network(value) for value in (
    "192.0.2.0/24", "198.51.100.0/24", "203.0.113.0/24", "2001:db8::/32",
))
# Exact public DNS service identities, not arbitrary deployment hosts/ranges:
# developers.google.com/speed/public-dns/docs/using
# developers.cloudflare.com/1.1.1.1/ip-addresses/
_PUBLIC_DNS = frozenset(ipaddress.ip_address(value) for value in (
    "8.8.8.8", "8.8.4.4", "1.1.1.1", "1.0.0.1",
    "2001:4860:4860::8888", "2001:4860:4860::8844",
    "2606:4700:4700::1111", "2606:4700:4700::1001",
))
_NETWORK_EMAIL_LABELS = frozenset({"private_ip_literal", "public_ip_literal", "personal_email"})
CONTENT_SCOPE = "UTF-8 text and sensitive file names; other binary content is not inspected"


def _ip_label(value: str) -> str | None:
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        return None
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped is not None:
        address = address.ipv4_mapped
    if address.is_loopback or address.is_unspecified or address in _PUBLIC_DNS:
        return None
    if any(address.version == net.version and address in net for net in _DOCUMENTATION_NETWORKS):
        return None
    return "public_ip_literal" if address.is_global else "private_ip_literal"


def _personal_email(value: str) -> bool:
    domain = value.rsplit("@", 1)[1].lower()
    # Only reserved examples and GitHub's published developer noreply identity.
    # Other real author/contact addresses are not implicitly allowlisted.
    return not (
        domain.endswith((".example", ".invalid", ".test", ".localhost"))
        or any(domain == item or domain.endswith("." + item)
               for item in ("example.com", "example.org", "example.net"))
        or domain == "users.noreply.github.com"
    )


def _network_email_labels(text: str) -> set[str]:
    labels = {label for match in _IP_LITERAL.finditer(text) if (label := _ip_label(match.group()))}
    if any(_personal_email(match.group()) for match in _EMAIL_LITERAL.finditer(text)):
        labels.add("personal_email")
    return labels


def _sensitive_file_label(rel: str) -> str | None:
    name = Path(rel).name.lower()
    if name.endswith((".example", ".sample", ".template")):
        return None  # Template contents are still scanned.
    if name == "local_scene_defaults.json":
        return "private_site_config"
    if name in {".env", ".envrc"} or name.startswith(".env.") or name.endswith(".env"):
        return "environment_file"
    if (name.endswith((".key", ".pem", ".p12", ".pfx", ".jks", ".keystore"))
            or name in {"id_rsa", "id_dsa", "id_ecdsa", "id_ed25519", "credentials", ".netrc", ".pypirc"}
            or re.fullmatch(r"(?:.*[._-])?(?:credentials|secrets?)(?:[._-].*)?\.(?:json|ya?ml|toml|ini)", name)
            or re.fullmatch(r"(?:service[-_]account|client[-_]secret)(?:[._-].*)?\.json", name)):
        return "credential_file"
    return None

SENSITIVE_IDENTIFIER_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "process_id_number",
        re.compile(
            r"\b(?:pid|process[_ -]?id)\b"
            r"['\"]?\s*[:=]\s*['\"]?"
            r"\d+\b"
        ),
    ),
    (
        "worker_thread_uuid",
        re.compile(
            r"\b(?:thread[_ -]?id|worker[_ -]?id|worker[_ -]?thread[_ -]?id|"
            r"pendingWorktreeId|pending[_ -]?worktree[_ -]?id)\b"
            r"['\"]?\s*[:=]\s*['\"]?"
            r"(?:019[0-9A-Fa-f]{5}|[0-9A-Fa-f]{8})"
            r"-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}"
            r"-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}\b"
        ),
    ),
)

DISALLOWED_GENERATED_REFERENCES = (
    "docs/references/extensions.json",
    "docs/references/extensions-catalog.md",
    "docs/references/harvest-progress.json",
    "docs/references/app-specific/",
    "docs/references/testbed-snapshot/",
    "docs/references/official-assets/",
)


def _local_user_names() -> tuple[str, ...]:
    candidates = {
        os.environ.get("USERNAME", ""),
        os.environ.get("USER", ""),
        Path.home().name,
    }
    return tuple(
        sorted(
            name
            for name in candidates
            if name and re.fullmatch(r"[A-Za-z0-9._-]+", name)
        )
    )


LOCAL_USER_NAMES = _local_user_names()


@dataclass(frozen=True)
class Finding:
    source: str
    label: str
    detail: str
    sample: str = ""
    commit: str | None = None
    reachability: str | None = None
    public_presence: str | None = None

    def format(self) -> str:
        source_parts = [self.source]
        if self.reachability:
            source_parts.append(self.reachability)
        if self.public_presence:
            source_parts.append(self.public_presence)
        source = "/".join(source_parts)
        if self.sample:
            return f"[{source}] {self.detail}: matches {self.label}: {self.sample}"
        return f"[{source}] {self.detail}: matches {self.label}"


@dataclass(frozen=True)
class PushDecision:
    status: str
    normal_push_allowed: bool
    requires_user_approval: bool
    next_action: str


def _redact_output_text(value: str) -> str:
    if any(pattern.search(value) for _label, pattern in SECRET_LIKE_PATTERNS):
        # A key-name match alone must not leave its value exposed beside it.
        return "<redacted-sensitive-text>"
    redacted = value
    for label, pattern in (
        DISALLOWED_PATH_PATTERNS
        + SECRET_LIKE_PATTERNS
        + SENSITIVE_IDENTIFIER_PATTERNS
    ):
        if label in SECRET_LIKE_LABELS:
            replacement = f"<secret-like:{label}>"
        elif label.startswith(("process_id", "worker_thread")):
            replacement = f"<sensitive-id:{label}>"
        else:
            replacement = "<local-user-path>"
        redacted = pattern.sub(replacement, redacted)
    for user_name in LOCAL_USER_NAMES:
        redacted = re.sub(
            rf"(['\"]){re.escape(user_name)}(['\"])",
            r"\1<local-user>\2",
            redacted,
            flags=re.IGNORECASE,
        )
    redacted = _IP_LITERAL.sub(
        lambda match: "<network-address>" if _ip_label(match.group()) else match.group(), redacted
    )
    return _EMAIL_LITERAL.sub(
        lambda match: "<personal-email>" if _personal_email(match.group()) else match.group(), redacted
    )


def _redact_finding_for_output(finding: Finding) -> Finding:
    return Finding(
        source=finding.source,
        label=finding.label,
        detail=_redact_output_text(finding.detail),
        sample=(f"<redacted:{finding.label}>"
                if finding.label in SECRET_LIKE_LABELS | _NETWORK_EMAIL_LABELS
                else _redact_output_text(finding.sample)),
        commit=finding.commit,
        reachability=finding.reachability,
        public_presence=finding.public_presence,
    )


def _git(project: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(project), *args],
        check=check,
        text=True,
        encoding="utf-8",
        errors="replace",
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )


def _git_output(project: Path, *args: str, check: bool = True) -> str:
    result = _git(project, *args, check=check)
    return result.stdout


def _tracked_files(project: Path) -> list[str]:
    return [
        rel
        for rel in _git_output(project, "ls-files", "-z").split("\0")
        if rel
    ]


def _untracked_files(project: Path) -> list[str]:
    return [
        rel
        for rel in _git_output(
            project, "ls-files", "--others", "--exclude-standard", "-z"
        ).split("\0")
        if rel
    ]


def _is_generated_reference(rel: str) -> bool:
    return any(
        rel == generated.rstrip("/") or rel.startswith(generated)
        for generated in DISALLOWED_GENERATED_REFERENCES
    )


def _scan_text(
    source: str,
    detail: str,
    text: str,
    *,
    path: str | None = None,
    commit: str | None = None,
    reachability: str | None = None,
) -> list[Finding]:
    findings: list[Finding] = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        network_email_labels = _network_email_labels(line)
        sensitive_line = network_email_labels or any(
            pattern.search(line) for _label, pattern in SECRET_LIKE_PATTERNS
        )
        sample = "<redacted-sensitive-line>" if sensitive_line else line.strip()[:240]
        for label in sorted(network_email_labels):
            findings.append(Finding(
                source, label, f"{detail}:{line_no}", f"<redacted:{label}>",
                commit=commit, reachability=reachability,
            ))
        for label, pattern in (
            DISALLOWED_PATH_PATTERNS
            + SECRET_LIKE_PATTERNS
            + SENSITIVE_IDENTIFIER_PATTERNS
        ):
            if pattern.search(line):
                findings.append(
                    Finding(
                        source=source,
                        label=label,
                        detail=f"{detail}:{line_no}",
                        sample=sample,
                        commit=commit,
                        reachability=reachability,
                    )
                )
        if _looks_like_split_user_path(line):
            findings.append(
                Finding(
                    source=source,
                    label="split_windows_user_path",
                    detail=f"{detail}:{line_no}",
                    sample=sample,
                    commit=commit,
                    reachability=reachability,
                )
            )
    return findings


def _looks_like_split_user_path(line: str) -> bool:
    if "/Users/" not in line and "\\Users\\" not in line:
        return False
    for user_name in LOCAL_USER_NAMES:
        if re.search(rf"['\"]{re.escape(user_name)}['\"]", line, re.IGNORECASE):
            return True
    return False


def _pattern_for_label(label: str) -> re.Pattern[str] | None:
    for pattern_label, pattern in (
        DISALLOWED_PATH_PATTERNS
        + SECRET_LIKE_PATTERNS
        + SENSITIVE_IDENTIFIER_PATTERNS
    ):
        if pattern_label == label:
            return pattern
    return None


def _label_present_in_text(label: str, text: str) -> bool:
    if label in _NETWORK_EMAIL_LABELS:
        return label in _network_email_labels(text)
    if label == "split_windows_user_path":
        return any(_looks_like_split_user_path(line) for line in text.splitlines())
    pattern = _pattern_for_label(label)
    return bool(pattern and pattern.search(text))


def _scan_worktree_file(project: Path, source: str, rel: str) -> list[Finding]:
    findings: list[Finding] = []
    if _is_generated_reference(rel):
        return [Finding(source, "generated_reference", rel)]
    if label := _sensitive_file_label(rel):
        return [Finding(source, label, rel)]

    path = project / rel
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return findings
    except FileNotFoundError:
        return findings
    except OSError as exc:
        return [Finding(source, "unreadable_file", f"{rel}: {type(exc).__name__}")]
    findings.extend(_scan_text(source, rel, text, path=rel))
    return findings


def scan_current_tree(project: Path) -> list[Finding]:
    findings: list[Finding] = []
    for rel in _tracked_files(project):
        findings.extend(_scan_worktree_file(project, "current-tree", rel))
    for rel in _untracked_files(project):
        findings.extend(_scan_worktree_file(project, "untracked-tree", rel))
    return findings


def scan_staged_index(project: Path) -> list[Finding]:
    """Scan every index blob, including unchanged tracked files; never read worktree content."""
    entries: dict[str, list[tuple[str, str, str]]] = {}
    for entry in _git_output(project, "ls-files", "--stage", "-z").split("\0"):
        if entry:
            metadata, rel = entry.split("\t", 1)
            entries.setdefault(rel, []).append(tuple(metadata.split()))
    findings: list[Finding] = []
    blobs: list[tuple[str, str]] = []
    for rel in sorted(entries):
        label = "generated_reference" if _is_generated_reference(rel) else _sensitive_file_label(rel)
        if label:
            findings.append(Finding("staged-index", label, rel))
            continue
        indexed = entries.get(rel, [])
        if len(indexed) != 1 or indexed[0][2] != "0":
            findings.append(Finding("staged-index", "unmerged_index", rel))
            continue
        mode, object_id, _stage = indexed[0]
        if mode not in {"100644", "100755", "120000"}:
            findings.append(Finding("staged-index", "unsupported_index_entry", rel))
            continue
        blobs.append((rel, object_id))
    if not blobs:
        return findings
    # Read immutable index objects in one Git process; worktree edits cannot
    # replace the bytes being checked, and hook cost does not scale by spawn time.
    output = subprocess.run(
        ["git", "-C", str(project), "cat-file", "--batch"], check=True,
        input=("\n".join(object_id for _rel, object_id in blobs) + "\n").encode("ascii"),
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
    ).stdout
    cursor = 0
    for rel, object_id in blobs:
        end_header = output.find(b"\n", cursor)
        header = output[cursor:end_header].split()
        if (end_header < cursor or len(header) != 3
                or header[0] != object_id.encode("ascii") or header[1] != b"blob"):
            raise ValueError(f"Invalid index blob response for {rel}")
        size = int(header[2])
        start, end = end_header + 1, end_header + 1 + size
        if size < 0 or output[end:end + 1] != b"\n":
            raise ValueError(f"Incomplete index blob response for {rel}")
        blob = output[start:end]
        cursor = end + 1
        try:
            text = blob.decode("utf-8")
        except UnicodeDecodeError:
            continue  # Explicit CONTENT_SCOPE; sensitive binary names were checked above.
        findings.extend(_scan_text("staged-index", rel, text, path=rel))
    return findings


def _default_base(project: Path, head: str) -> str | None:
    upstream = _git_output(
        project,
        "rev-parse",
        "--abbrev-ref",
        "--symbolic-full-name",
        "@{u}",
        check=False,
    ).strip()
    if upstream:
        merge_base = _git_output(project, "merge-base", upstream, head, check=False).strip()
        if merge_base:
            return merge_base

    count_text = _git_output(project, "rev-list", "--count", head, check=False).strip()
    try:
        count = int(count_text)
    except ValueError:
        return None
    if count > 1:
        return f"{head}~1"
    return None


def _ref_exists(project: Path, ref: str) -> bool:
    return _git(project, "rev-parse", "--verify", ref, check=False).returncode == 0


def _default_public_ref(project: Path) -> str | None:
    upstream = _git_output(
        project,
        "rev-parse",
        "--abbrev-ref",
        "--symbolic-full-name",
        "@{u}",
        check=False,
    ).strip()
    if upstream:
        return upstream
    if _ref_exists(project, "origin/main"):
        return "origin/main"
    return None


def _resolve_public_ref(project: Path, public_ref: str | None) -> str | None:
    if public_ref:
        if not _ref_exists(project, public_ref):
            raise ValueError(f"invalid --public-ref value: {public_ref}")
        return public_ref
    return _default_public_ref(project)


def _commit_reachability(project: Path, commit: str, public_ref: str | None) -> str:
    if not public_ref:
        return "unknown"
    result = _git(project, "merge-base", "--is-ancestor", commit, public_ref, check=False)
    return "already_public" if result.returncode == 0 else "pending_push"


def _public_ref_presence(
    project: Path,
    public_ref: str | None,
    rel: str,
    label: str,
    reachability: str,
) -> str | None:
    if not public_ref or reachability != "already_public":
        return None
    result = _git(project, "show", f"{public_ref}:{rel}", check=False)
    if result.returncode != 0:
        return "absent_from_public_ref"
    if _sensitive_file_label(rel) == label:
        return "present_on_public_ref"
    if _label_present_in_text(label, result.stdout):
        return "present_on_public_ref"
    return "absent_from_public_ref"


def _base_and_commits_since(
    project: Path,
    head: str,
    since: str,
) -> tuple[str | None, list[str]]:
    result = _git(
        project,
        "rev-list",
        "--reverse",
        f"--since={since}",
        head,
        check=False,
    )
    if result.returncode != 0:
        raise ValueError(result.stderr.strip() or f"invalid --since value: {since}")
    commits = result.stdout.splitlines()
    if not commits:
        return head, []
    parent_result = _git(project, "rev-parse", f"{commits[0]}^", check=False)
    parent = parent_result.stdout.strip() if parent_result.returncode == 0 else None
    return parent, commits


def _today_since_expression() -> str:
    return f"{date.today().isoformat()} 00:00"


def _date_since_expression(value: str) -> str:
    try:
        parsed = date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(
            f"invalid --date value: {value}; expected YYYY-MM-DD"
        ) from exc
    return f"{parsed.isoformat()} 00:00"


def _changed_files_in_range(project: Path, base: str, head: str) -> list[str]:
    output = _git_output(project, "diff", "--name-only", f"{base}..{head}")
    return output.splitlines()


def _commits_in_range(project: Path, base: str, head: str) -> list[str]:
    output = _git_output(project, "rev-list", "--reverse", f"{base}..{head}")
    return output.splitlines()


def _changed_files_in_commits(project: Path, commits: list[str]) -> list[str]:
    files: set[str] = set()
    for commit in commits:
        output = _git_output(
            project,
            "show",
            "--format=",
            "--name-only",
            "--no-renames",
            commit,
        )
        files.update(line for line in output.splitlines() if line)
    return sorted(files)


def _scan_commit_added_lines(
    project: Path,
    commit: str,
    public_ref: str | None,
) -> list[Finding]:
    full_commit = _git_output(project, "rev-parse", commit).strip()
    reachability = _commit_reachability(project, full_commit, public_ref)
    subject = _git_output(project, "show", "-s", "--format=%h %s", commit).strip()
    diff = _git_output(project, "show", "--format=", "--unified=0", "--no-ext-diff", commit)
    findings: list[Finding] = []
    changed_paths = _git_output(
        project, "diff-tree", "--root", "--no-commit-id", "--name-only", "-r", "-m",
        "--diff-filter=ACMR", "-z", commit,
    ).split("\0")
    for rel in sorted(set(changed_paths) - {""}):
        if label := _sensitive_file_label(rel):
            findings.append(Finding(
                "history-path", label, f"{subject} {rel}", commit=full_commit,
                reachability=reachability,
                public_presence=_public_ref_presence(project, public_ref, rel, label, reachability),
            ))
    current_file = "<unknown>"
    for line in diff.splitlines():
        if line.startswith("+++ b/"):
            current_file = line.removeprefix("+++ b/")
            continue
        if not line.startswith("+") or line.startswith("+++"):
            continue
        line_findings = _scan_text(
            "history-added-line",
            f"{subject} {current_file}",
            line[1:],
            path=current_file,
            commit=full_commit,
            reachability=reachability,
        )
        findings.extend(
            Finding(
                source=finding.source,
                label=finding.label,
                detail=finding.detail,
                sample=finding.sample,
                commit=finding.commit,
                reachability=finding.reachability,
                public_presence=_public_ref_presence(
                    project,
                    public_ref,
                    current_file,
                    finding.label,
                    reachability,
                ),
            )
            for finding in line_findings
        )
    return findings


def scan_history(
    project: Path,
    base: str | None,
    head: str,
    *,
    commits: list[str] | None = None,
    public_ref: str | None = None,
) -> list[Finding]:
    if commits is None and not base:
        return []
    if commits is None and _git_output(project, "rev-parse", base).strip() == _git_output(
        project, "rev-parse", head
    ).strip():
        return []

    history_commits = commits if commits is not None else _commits_in_range(project, base, head)
    if not history_commits:
        return []

    findings: list[Finding] = []
    changed_files = (
        _changed_files_in_range(project, base, head)
        if base
        else _changed_files_in_commits(project, history_commits)
    )
    for rel in changed_files:
        if _is_generated_reference(rel):
            findings.append(
                Finding("history-path", "generated_reference", f"{base}..{head} {rel}")
            )
    for commit in history_commits:
        findings.extend(_scan_commit_added_lines(project, commit, public_ref))
    return findings


def _reachability_counts(findings: list[Finding]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for finding in findings:
        if not finding.reachability:
            continue
        counts[finding.reachability] = counts.get(finding.reachability, 0) + 1
    return dict(sorted(counts.items()))


def _public_presence_counts(findings: list[Finding]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for finding in findings:
        if not finding.public_presence:
            continue
        counts[finding.public_presence] = counts.get(finding.public_presence, 0) + 1
    return dict(sorted(counts.items()))


def _push_decision(findings: list[Finding]) -> PushDecision:
    if not findings:
        return PushDecision(
            status="clean",
            normal_push_allowed=True,
            requires_user_approval=False,
            next_action="No public hygiene findings detected for this review range.",
        )

    pending_count = sum(
        1 for finding in findings if finding.reachability == "pending_push"
    )
    already_public_count = sum(
        1 for finding in findings if finding.reachability == "already_public"
    )
    current_tree_count = sum(
        1
        for finding in findings
        if finding.reachability is None
        and finding.source in {"current-tree", "untracked-tree", "staged-index"}
    )
    present_on_public_ref_count = sum(
        1
        for finding in findings
        if finding.public_presence == "present_on_public_ref"
    )

    if pending_count:
        return PushDecision(
            status="blocked_pending_push",
            normal_push_allowed=False,
            requires_user_approval=bool(already_public_count),
            next_action=(
                "Fix or remove pending-push findings before a normal public push. "
                "If already-public findings are also present, follow "
                "docs/runbooks/public-history-leak.md before any rewrite or "
                "risk-accepting push."
            ),
        )
    if current_tree_count:
        return PushDecision(
            status="blocked_current_tree",
            normal_push_allowed=False,
            requires_user_approval=bool(already_public_count),
            next_action=(
                "Redact or remove current-tree findings before a normal public push."
            ),
        )
    if already_public_count:
        next_action = (
            "Stop pushing from the affected branch and follow "
            "docs/runbooks/public-history-leak.md. Explicit user approval is "
            "required before history rewrite/force-push or before a "
            "non-destructive push that accepts residual public-history risk."
        )
        if present_on_public_ref_count:
            next_action += " The current public ref tip still contains a finding class."
        return PushDecision(
            status="blocked_already_public_history",
            normal_push_allowed=False,
            requires_user_approval=True,
            next_action=next_action,
        )
    return PushDecision(
        status="blocked_review_required",
        normal_push_allowed=False,
        requires_user_approval=False,
        next_action="Review and resolve public hygiene findings before a normal push.",
    )


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, default=PROJECT)
    parser.add_argument("--staged", action="store_true",
                        help="scan all index blobs (including unchanged files), without worktree/history scanning")
    range_group = parser.add_mutually_exclusive_group()
    range_group.add_argument(
        "--base",
        help="exclusive lower bound commit for history scan",
    )
    range_group.add_argument(
        "--since",
        help=(
            "scan history since this git date expression, e.g. "
            "'2026-06-23 00:00'"
        ),
    )
    range_group.add_argument(
        "--today",
        action="store_true",
        help="scan history since local midnight today",
    )
    range_group.add_argument(
        "--date",
        help="scan history since local midnight for YYYY-MM-DD",
    )
    parser.add_argument("--head", default="HEAD", help="inclusive upper bound commit")
    parser.add_argument(
        "--public-ref",
        help=(
            "ref treated as already public for history finding classification; "
            "defaults to the current upstream, then origin/main"
        ),
    )
    parser.add_argument(
        "--skip-history",
        action="store_true",
        help="scan only the current tracked tree",
    )
    parser.add_argument(
        "--format",
        choices=("text", "json"),
        default="text",
        help="output format",
    )
    parser.add_argument(
        "--redact-samples",
        action="store_true",
        help=(
            "redact project path, finding details, and samples in output for "
            "public-safe review summaries; scan logic is unchanged"
        ),
    )
    args = parser.parse_args(argv)
    if args.staged and (args.base or args.since or args.today or args.date or args.public_ref
                        or args.head != "HEAD"):
        parser.error("--staged is an index-only mode; do not combine it with history options")
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(list(argv or []))
    project = args.project.resolve()
    head = args.head
    history_commits: list[str] | None = None
    try:
        if args.staged:
            since, base, public_ref = None, None, None
        elif args.today:
            since = _today_since_expression()
        elif args.date:
            since = _date_since_expression(args.date)
        else:
            since = args.since
        if args.staged:
            pass
        elif since:
            base, history_commits = _base_and_commits_since(project, head, since)
        else:
            base = args.base if args.base else _default_base(project, head)
        if not args.staged:
            public_ref = None if args.skip_history else _resolve_public_ref(project, args.public_ref)
    except ValueError as exc:
        print(f"Public repository hygiene review error: {exc}", file=sys.stderr)
        return 2

    findings = scan_staged_index(project) if args.staged else scan_current_tree(project)
    if not args.skip_history and not args.staged:
        findings.extend(
            scan_history(
                project,
                base,
                head,
                commits=history_commits,
                public_ref=public_ref,
            )
        )

    if args.skip_history or args.staged:
        range_text = "skipped"
    elif since:
        range_text = f"{base}..{head} (since {since})" if base else "none"
    else:
        range_text = f"{base}..{head}" if base else "none"
    output_findings = (
        [_redact_finding_for_output(finding) for finding in findings]
        if args.redact_samples
        else findings
    )
    output_project = (
        _redact_output_text(str(project)) if args.redact_samples else str(project)
    )
    push_decision = _push_decision(findings)
    if args.format == "json":
        print(json.dumps(
            {
                "ok": not findings,
                "scan_mode": "staged-index" if args.staged else "working-tree",
                "content_scope": CONTENT_SCOPE,
                "project": output_project,
                "history_range": range_text,
                "public_ref": public_ref,
                "finding_count": len(findings),
                "reachability_counts": _reachability_counts(findings),
                "public_presence_counts": _public_presence_counts(findings),
                "push_decision": asdict(push_decision),
                "findings": [asdict(finding) for finding in output_findings],
            },
            indent=2,
        ))
        return 1 if findings else 0

    if findings:
        print("Public repository hygiene review failed:")
        print(f"  content scope: {CONTENT_SCOPE}")
        print(f"  project: {output_project}")
        print(f"  history range: {range_text}")
        if public_ref:
            print(f"  public ref: {public_ref}")
        reachability_counts = _reachability_counts(findings)
        if reachability_counts:
            counts_text = ", ".join(
                f"{key}={value}" for key, value in reachability_counts.items()
            )
            print(f"  reachability: {counts_text}")
        public_presence_counts = _public_presence_counts(findings)
        if public_presence_counts:
            counts_text = ", ".join(
                f"{key}={value}" for key, value in public_presence_counts.items()
            )
            print(f"  public-ref-current: {counts_text}")
        print(f"  push-decision: {push_decision.status}")
        print(
            "  normal-push-allowed: "
            f"{str(push_decision.normal_push_allowed).lower()}"
        )
        if push_decision.requires_user_approval:
            print("  requires-user-approval: true")
        print(f"  next-action: {push_decision.next_action}")
        for finding in output_findings[:100]:
            print(f"  - {finding.format()}")
        if len(findings) > 100:
            print(f"  ... {len(findings) - 100} more finding(s)")
        return 1

    print("Public repository hygiene review OK")
    print(f"  content scope: {CONTENT_SCOPE}")
    print(f"  project: {output_project}")
    print(f"  history range: {range_text}")
    if public_ref:
        print(f"  public ref: {public_ref}")
    print(f"  push-decision: {push_decision.status}")
    print(
        "  normal-push-allowed: "
        f"{str(push_decision.normal_push_allowed).lower()}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
