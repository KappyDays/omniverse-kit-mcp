"""Public repository hygiene guards."""

from __future__ import annotations

import json
import importlib.util
import os
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest

PROJECT = Path(__file__).resolve().parents[2]


@pytest.fixture
def hygiene(monkeypatch):
    spec = importlib.util.spec_from_file_location(
        "_hygiene_guard_tests", PROJECT / "scripts/review_public_hygiene.py"
    )
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, module)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("value, label", [
    ("10" + ".21.34.56", "private_ip_literal"),
    ("172" + ".20.30.40", "private_ip_literal"),
    ("100" + ".64.2.3", "private_ip_literal"),
    ("45" + ".67.89.23", "public_ip_literal"),
    (":".join(("fd12", "3456", "", "1")), "private_ip_literal"),
    (":".join(("fe80", "", "ab12%eth0")), "private_ip_literal"),
    ("::ffff:" + "192" + ".168.2.3", "private_ip_literal"),
    ("2001:" + ":".join(("4861", "", "1234")), "public_ip_literal"),
    ("operator" + "@" + "mail-provider.com", "personal_email"),
])
def test_network_and_email_literals_are_classified_without_exposing_values(hygiene, value, label):
    findings = hygiene._scan_text("current-tree", "config.txt", f"endpoint=[{value}]:8111")
    assert [finding.label for finding in findings] == [label]
    assert findings[0].detail == "config.txt:1"
    assert value not in findings[0].format()
    assert value not in hygiene._redact_output_text("path/" + value + "/record")


@pytest.mark.parametrize("value", [
    "127.0.0.1", "0.0.0.0", "::1", "::", "::ffff:127.0.0.1",
    "192.0.2.25", "198.51.100.8", "203.0.113.12", "2001:db8::cafe",
    "8.8.8.8", "1.1.1.1", "user@example.com", "test@example.invalid",
    "123+developer@users.noreply.github.com", "@mcp.tool()", "name@1.2.3",
])
def test_documentation_local_bind_and_public_identity_examples_are_not_findings(hygiene, value):
    assert hygiene._scan_text("current-tree", "guide.md", value) == []


@pytest.mark.parametrize(("name", "label"), [
    (".env", "environment_file"),
    (".envrc", "environment_file"),
    (".env.production", "environment_file"),
    ("deployment.env", "environment_file"),
    ("local_scene_defaults.json", "private_site_config"),
    ("id_ed25519", "credential_file"),
    ("tls.key", "credential_file"),
    ("credentials.json", "credential_file"),
    ("service-account-prod.json", "credential_file"),
    ("signing.pfx", "credential_file"),
])
def test_sensitive_files_are_blocked_before_decoding_even_when_empty_or_binary(hygiene, tmp_path, name, label):
    (tmp_path / name).write_bytes(b"\xff\x00")
    findings = hygiene._scan_worktree_file(tmp_path, "untracked-tree", name)
    assert len(findings) == 1
    assert findings[0].label == label
    assert findings[0].detail == name and findings[0].sample == ""


def test_env_template_is_content_scanned_and_secret_sample_is_fully_redacted(hygiene, tmp_path):
    secret = "synthetic-secret-value"
    (tmp_path / ".env.example").write_text(
        "AWS_" + "SECRET_ACCESS_KEY=" + secret, encoding="utf-8"
    )
    findings = hygiene._scan_worktree_file(tmp_path, "current-tree", ".env.example")
    assert [finding.label for finding in findings] == ["aws_key"]
    assert secret not in findings[0].format()
    assert secret not in hygiene._redact_finding_for_output(findings[0]).format()


def _run_guard(repo, *args):
    result = subprocess.run(
        [sys.executable, str(PROJECT / "scripts/review_public_hygiene.py"),
         "--project", str(repo), "--format", "json", "--redact-samples", *args],
        check=False, text=True, capture_output=True, timeout=30,
    )
    return result, json.loads(result.stdout)


def test_staged_mode_reads_index_blob_even_when_worktree_was_cleaned(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init")
    address = "10" + ".31.42.53"
    path = repo / "deployment.txt"
    path.write_text("endpoint=" + address, encoding="utf-8")
    _git(repo, "add", path.name)
    path.write_text("endpoint=<deployment-host>", encoding="utf-8")
    result, payload = _run_guard(repo, "--staged")
    assert result.returncode == 1 and payload["scan_mode"] == "staged-index"
    assert payload["history_range"] == "skipped" and not payload["push_decision"]["normal_push_allowed"]
    assert [(f["source"], f["label"]) for f in payload["findings"]] == [
        ("staged-index", "private_ip_literal")
    ]
    assert address not in result.stdout
    clean_result, clean = _run_guard(repo, "--skip-history")
    assert clean_result.returncode == 0 and clean["finding_count"] == 0
    assert "binary content is not inspected" in clean["content_scope"]


def test_staged_mode_ignores_unstaged_changes_and_handles_sensitive_binary_files(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init")
    path = repo / "deployment.txt"
    path.write_text("endpoint=<deployment-host>", encoding="utf-8")
    _git(repo, "add", path.name)
    path.write_text("endpoint=" + "10" + ".31.42.53", encoding="utf-8")
    result, payload = _run_guard(repo, "--staged")
    assert result.returncode == 0 and payload["finding_count"] == 0
    (repo / "credentials.pfx").write_bytes(b"\xff\x00")
    _git(repo, "add", "credentials.pfx")
    result, payload = _run_guard(repo, "--staged")
    assert result.returncode == 1
    assert [item["label"] for item in payload["findings"]] == ["credential_file"]


def test_staged_mode_checks_unchanged_index_entries_and_accepts_skip_history(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "test@example.invalid")
    _git(repo, "config", "user.name", "Test User")
    (repo / ".env").write_text("placeholder", encoding="utf-8")
    _commit_all(repo, "existing configuration")
    (repo / ".env").unlink()  # The index still has it; unrelated staged work must not hide it.
    (repo / "README.md").write_text("new docs", encoding="utf-8")
    _git(repo, "add", "README.md")
    result, payload = _run_guard(repo, "--staged", "--skip-history")
    assert result.returncode == 1 and payload["history_range"] == "skipped"
    assert [(item["source"], item["label"], item["detail"]) for item in payload["findings"]] == [
        ("staged-index", "environment_file", ".env")
    ]


def test_history_detects_empty_sensitive_file_that_was_added_then_removed(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "test@example.invalid")
    _git(repo, "config", "user.name", "Test User")
    (repo / "README.md").write_text("baseline", encoding="utf-8")
    _commit_all(repo, "baseline")
    (repo / ".env.production").write_bytes(b"")
    _commit_all(repo, "add configuration")
    (repo / ".env.production").unlink()
    _commit_all(repo, "remove configuration")
    result, payload = _run_guard(repo, "--base", "HEAD~2")
    assert result.returncode == 1
    assert [(item["source"], item["label"]) for item in payload["findings"]] == [
        ("history-path", "environment_file")
    ]

_DISALLOWED_PATH_PATTERNS = (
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
_DISALLOWED_GENERATED_REFERENCES = (
    "docs/references/extensions.json",
    "docs/references/extensions-catalog.md",
    "docs/references/harvest-progress.json",
    "docs/references/app-specific/",
    "docs/references/testbed-snapshot/",
    "docs/references/official-assets/",
)
_SECRET_LIKE_PATTERNS = (
    ("private_key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("aws_key", re.compile(r"\bAWS_" + r"SECRET_ACCESS_KEY\s*=")),
    ("github_token", re.compile(r"\bghp_" + r"[A-Za-z0-9_]{20,}\b")),
    ("openai_token", re.compile(r"\bsk-" + r"[A-Za-z0-9_-]{20,}\b")),
    ("slack_token", re.compile(r"\bxox" + r"[baprs]-[A-Za-z0-9-]{20,}\b")),
)
_SENSITIVE_IDENTIFIER_PATTERNS = (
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


def _looks_like_split_user_path(line: str) -> bool:
    if "/Users/" not in line and "\\Users\\" not in line:
        return False
    return any(
        re.search(rf"['\"]{re.escape(name)}['\"]", line, re.IGNORECASE)
        for name in _local_user_names()
    )


def _tracked_files() -> list[str]:
    return subprocess.check_output(
        ["git", "-C", str(PROJECT), "ls-files"],
        text=True,
        encoding="utf-8",
    ).splitlines()


def _tracked_text_files() -> list[tuple[str, str]]:
    files: list[tuple[str, str]] = []
    for rel in _tracked_files():
        path = PROJECT / rel
        try:
            files.append((rel, path.read_text(encoding="utf-8")))
        except FileNotFoundError:
            # Deleted paths remain in `git ls-files` until staged; there is no
            # worktree text to scan for public hygiene.
            continue
        except UnicodeDecodeError:
            continue
    return files


def test_tracked_text_files_do_not_embed_user_specific_paths() -> None:
    tracked = _tracked_text_files()
    offenders: list[str] = []
    for rel, text in tracked:
        for label, pattern in _DISALLOWED_PATH_PATTERNS:
            if pattern.search(text):
                offenders.append(f"{rel}: matches {label}")
        for label, pattern in _SENSITIVE_IDENTIFIER_PATTERNS:
            if pattern.search(text):
                offenders.append(f"{rel}: matches {label}")
        for line_no, line in enumerate(text.splitlines(), start=1):
            if _looks_like_split_user_path(line):
                offenders.append(f"{rel}:{line_no}: matches split_windows_user_path")
    assert not offenders, "User-specific public path literals found:\n" + "\n".join(
        offenders[:50]
    )


def test_tracked_files_do_not_include_generated_reference_corpora() -> None:
    offenders: list[str] = []
    for rel in _tracked_files():
        if any(
            rel == generated.rstrip("/") or rel.startswith(generated)
            for generated in _DISALLOWED_GENERATED_REFERENCES
        ):
            offenders.append(rel)
    assert not offenders, "Generated local reference files are tracked:\n" + "\n".join(
        offenders[:50]
    )


def test_tracked_text_files_do_not_embed_secret_like_literals() -> None:
    offenders: list[str] = []
    for rel, text in _tracked_text_files():
        for label, pattern in _SECRET_LIKE_PATTERNS:
            if pattern.search(text):
                offenders.append(f"{rel}: matches {label}")
    assert not offenders, "Secret-like literals found in tracked files:\n" + "\n".join(
        offenders[:50]
    )


def _git(repo: Path, *args: str, env: dict[str, str] | None = None) -> None:
    subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env={**os.environ, **(env or {})},
    )


def _commit_all(
    repo: Path,
    message: str,
    *,
    env: dict[str, str] | None = None,
) -> None:
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", message, env=env)


def test_public_hygiene_script_scans_untracked_non_ascii_path(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "test@example.invalid")
    _git(repo, "config", "user.name", "Test User")

    (repo / "README.md").write_text("baseline\n", encoding="utf-8")
    _commit_all(repo, "baseline")

    evidence_dir = repo / "한글 폴더"
    evidence_dir.mkdir()
    leaked_path = "C:" + "/Users/" + "localuser" + "/capture.png"
    (evidence_dir / "증거.md").write_text(leaked_path, encoding="utf-8")

    result = subprocess.run(
        [
            sys.executable,
            str(PROJECT / "scripts" / "review_public_hygiene.py"),
            "--project",
            str(repo),
            "--redact-samples",
        ],
        text=True,
        encoding="utf-8",
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    assert result.returncode == 1
    assert "untracked-tree" in result.stdout
    assert "windows_user_path" in result.stdout
    assert "Traceback" not in result.stderr


def test_public_hygiene_script_flags_new_history_added_local_paths(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "test@example.invalid")
    _git(repo, "config", "user.name", "Test User")

    (repo / "evidence.md").write_text("capture: redacted\n", encoding="utf-8")
    _commit_all(repo, "baseline")

    leaked_path = "C:" + "/Users/" + "localuser" + "/AppData/Local/Temp/capture.png"
    (repo / "evidence.md").write_text(f"capture: {leaked_path}\n", encoding="utf-8")
    _commit_all(repo, "leak local path")

    result = subprocess.run(
        [
            sys.executable,
            str(PROJECT / "scripts" / "review_public_hygiene.py"),
            "--project",
            str(repo),
            "--base",
            "HEAD~1",
            "--head",
            "HEAD",
        ],
        text=True,
        encoding="utf-8",
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    assert result.returncode == 1
    assert "history-added-line" in result.stdout
    assert "windows_user_path" in result.stdout


def test_public_hygiene_script_since_scans_pushed_session_history(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "test@example.invalid")
    _git(repo, "config", "user.name", "Test User")

    before_session = {
        "GIT_AUTHOR_DATE": "2026-06-21T00:00:00+0000",
        "GIT_COMMITTER_DATE": "2026-06-21T00:00:00+0000",
    }
    during_session = {
        "GIT_AUTHOR_DATE": "2026-06-23T01:00:00+0000",
        "GIT_COMMITTER_DATE": "2026-06-23T01:00:00+0000",
    }
    after_redaction = {
        "GIT_AUTHOR_DATE": "2026-06-23T02:00:00+0000",
        "GIT_COMMITTER_DATE": "2026-06-23T02:00:00+0000",
    }

    (repo / "evidence.md").write_text("capture: redacted\n", encoding="utf-8")
    _commit_all(repo, "baseline", env=before_session)

    leaked_path = "C:" + "/Users/" + "localuser" + "/AppData/Local/Temp/capture.png"
    (repo / "evidence.md").write_text(f"capture: {leaked_path}\n", encoding="utf-8")
    _commit_all(repo, "leak local path", env=during_session)

    (repo / "evidence.md").write_text(
        "capture: local validation capture path redacted\n",
        encoding="utf-8",
    )
    _commit_all(repo, "redact current tree", env=after_redaction)

    result = subprocess.run(
        [
            sys.executable,
            str(PROJECT / "scripts" / "review_public_hygiene.py"),
            "--project",
            str(repo),
            "--since",
            "2026-06-22T00:00:00+0000",
            "--head",
            "HEAD",
        ],
        text=True,
        encoding="utf-8",
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    assert result.returncode == 1
    assert "history-added-line" in result.stdout
    assert "windows_user_path" in result.stdout
    assert "leak local path" in result.stdout


def test_public_hygiene_script_today_scans_current_day_history(
    tmp_path: Path,
) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "test@example.invalid")
    _git(repo, "config", "user.name", "Test User")

    today = date.today().isoformat()
    before_today = {
        "GIT_AUTHOR_DATE": "2000-01-01T00:00:00+0000",
        "GIT_COMMITTER_DATE": "2000-01-01T00:00:00+0000",
    }
    during_today = {
        "GIT_AUTHOR_DATE": f"{today}T12:00:00+0000",
        "GIT_COMMITTER_DATE": f"{today}T12:00:00+0000",
    }
    after_redaction = {
        "GIT_AUTHOR_DATE": f"{today}T13:00:00+0000",
        "GIT_COMMITTER_DATE": f"{today}T13:00:00+0000",
    }

    (repo / "evidence.md").write_text("capture: redacted\n", encoding="utf-8")
    _commit_all(repo, "baseline", env=before_today)

    leaked_path = "C:" + "/Users/" + "localuser" + "/AppData/Local/Temp/capture.png"
    (repo / "evidence.md").write_text(f"capture: {leaked_path}\n", encoding="utf-8")
    _commit_all(repo, "leak local path", env=during_today)

    (repo / "evidence.md").write_text(
        "capture: local validation capture path redacted\n",
        encoding="utf-8",
    )
    _commit_all(repo, "redact current tree", env=after_redaction)

    result = subprocess.run(
        [
            sys.executable,
            str(PROJECT / "scripts" / "review_public_hygiene.py"),
            "--project",
            str(repo),
            "--today",
            "--head",
            "HEAD",
        ],
        text=True,
        encoding="utf-8",
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    assert result.returncode == 1
    assert f"since {today} 00:00" in result.stdout
    assert "history-added-line" in result.stdout
    assert "windows_user_path" in result.stdout
    assert "leak local path" in result.stdout


def test_public_hygiene_script_date_scans_named_day_history(
    tmp_path: Path,
) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "test@example.invalid")
    _git(repo, "config", "user.name", "Test User")

    before_day = {
        "GIT_AUTHOR_DATE": "2026-06-22T23:00:00+0900",
        "GIT_COMMITTER_DATE": "2026-06-22T23:00:00+0900",
    }
    during_day = {
        "GIT_AUTHOR_DATE": "2026-06-23T01:00:00+0900",
        "GIT_COMMITTER_DATE": "2026-06-23T01:00:00+0900",
    }
    after_day = {
        "GIT_AUTHOR_DATE": "2026-06-24T01:00:00+0900",
        "GIT_COMMITTER_DATE": "2026-06-24T01:00:00+0900",
    }

    (repo / "evidence.md").write_text("capture: redacted\n", encoding="utf-8")
    _commit_all(repo, "baseline", env=before_day)

    leaked_path = "C:" + "/Users/" + "localuser" + "/AppData/Local/Temp/capture.png"
    (repo / "evidence.md").write_text(f"capture: {leaked_path}\n", encoding="utf-8")
    _commit_all(repo, "leak named day path", env=during_day)

    (repo / "evidence.md").write_text(
        "capture: local validation capture path redacted\n",
        encoding="utf-8",
    )
    _commit_all(repo, "redact after named day", env=after_day)

    result = subprocess.run(
        [
            sys.executable,
            str(PROJECT / "scripts" / "review_public_hygiene.py"),
            "--project",
            str(repo),
            "--date",
            "2026-06-23",
            "--head",
            "HEAD",
        ],
        text=True,
        encoding="utf-8",
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    assert result.returncode == 1
    assert "since 2026-06-23 00:00" in result.stdout
    assert "history-added-line" in result.stdout
    assert "windows_user_path" in result.stdout
    assert "leak named day path" in result.stdout


def test_public_hygiene_script_date_rejects_invalid_date() -> None:
    result = subprocess.run(
        [
            sys.executable,
            str(PROJECT / "scripts" / "review_public_hygiene.py"),
            "--date",
            "2026-13-40",
        ],
        text=True,
        encoding="utf-8",
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    assert result.returncode == 2
    assert "invalid --date value" in result.stderr


def test_public_hygiene_script_since_scans_root_commit(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "test@example.invalid")
    _git(repo, "config", "user.name", "Test User")

    leaked_path = "C:" + "/Users/" + "localuser" + "/AppData/Local/Temp/capture.png"
    (repo / "evidence.md").write_text(f"capture: {leaked_path}\n", encoding="utf-8")
    _commit_all(repo, "root leak")

    result = subprocess.run(
        [
            sys.executable,
            str(PROJECT / "scripts" / "review_public_hygiene.py"),
            "--project",
            str(repo),
            "--since",
            "1970-01-01T00:00:00+0000",
            "--head",
            "HEAD",
        ],
        text=True,
        encoding="utf-8",
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    assert result.returncode == 1
    assert "history-added-line" in result.stdout
    assert "windows_user_path" in result.stdout


def test_public_hygiene_script_flags_split_user_path_literals(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "test@example.invalid")
    _git(repo, "config", "user.name", "Test User")

    split_user = "splituser"
    (repo / "evidence.py").write_text("leaked_path = 'redacted'\n", encoding="utf-8")
    _commit_all(repo, "baseline")

    leak_line = (
        'leaked_path = "C:" + "/Users/" + "'
        + split_user
        + '" + "/AppData/Local/Temp/capture.png"\n'
    )
    (repo / "evidence.py").write_text(leak_line, encoding="utf-8")
    _commit_all(repo, "split user path leak")

    result = subprocess.run(
        [
            sys.executable,
            str(PROJECT / "scripts" / "review_public_hygiene.py"),
            "--project",
            str(repo),
            "--base",
            "HEAD~1",
            "--head",
            "HEAD",
        ],
        text=True,
        encoding="utf-8",
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env={**os.environ, "USERNAME": split_user, "USER": split_user},
    )

    assert result.returncode == 1
    assert "history-added-line" in result.stdout
    assert "split_windows_user_path" in result.stdout


def test_public_hygiene_script_flags_labeled_worker_thread_uuid(
    tmp_path: Path,
) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "test@example.invalid")
    _git(repo, "config", "user.name", "Test User")

    thread_id = "12345678" + "-1234-4234-9234-123456789abc"
    (repo / "evidence.md").write_text(
        f"scenario worker thread_id={thread_id}\n",
        encoding="utf-8",
    )
    _commit_all(repo, "worker thread id leak")

    result = subprocess.run(
        [
            sys.executable,
            str(PROJECT / "scripts" / "review_public_hygiene.py"),
            "--project",
            str(repo),
            "--skip-history",
            "--redact-samples",
        ],
        text=True,
        encoding="utf-8",
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    assert result.returncode == 1
    assert "worker_thread_uuid" in result.stdout
    assert thread_id not in result.stdout
    assert "<sensitive-id:worker_thread_uuid>" in result.stdout


def test_public_hygiene_script_flags_labeled_worker_thread_uuid_history(
    tmp_path: Path,
) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "test@example.invalid")
    _git(repo, "config", "user.name", "Test User")

    (repo / "evidence.md").write_text("baseline\n", encoding="utf-8")
    _commit_all(repo, "baseline")

    thread_id = "12345678" + "-1234-4234-9234-123456789abc"
    (repo / "evidence.md").write_text(
        f'{{"pendingWorktreeId": "{thread_id}"}}\n',
        encoding="utf-8",
    )
    _commit_all(repo, "worker thread id leak")

    (repo / "evidence.md").write_text(
        '{"pendingWorktreeId": "<worker-thread-id>"}\n',
        encoding="utf-8",
    )
    _commit_all(repo, "redact worker thread id")

    result = subprocess.run(
        [
            sys.executable,
            str(PROJECT / "scripts" / "review_public_hygiene.py"),
            "--project",
            str(repo),
            "--base",
            "HEAD~2",
            "--head",
            "HEAD",
            "--format",
            "json",
            "--redact-samples",
        ],
        text=True,
        encoding="utf-8",
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    assert result.returncode == 1
    payload = json.loads(result.stdout)
    assert payload["finding_count"] == 1
    finding = payload["findings"][0]
    assert finding["source"] == "history-added-line"
    assert finding["label"] == "worker_thread_uuid"
    assert thread_id not in finding["sample"]
    assert "<sensitive-id:worker_thread_uuid>" in finding["sample"]


def test_public_hygiene_script_flags_labeled_process_id_number(
    tmp_path: Path,
) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "test@example.invalid")
    _git(repo, "config", "user.name", "Test User")

    leaked_id = "4242"
    (repo / "evidence.md").write_text(
        f"kit start pid={leaked_id}\n",
        encoding="utf-8",
    )
    _commit_all(repo, "process id leak")

    result = subprocess.run(
        [
            sys.executable,
            str(PROJECT / "scripts" / "review_public_hygiene.py"),
            "--project",
            str(repo),
            "--skip-history",
            "--redact-samples",
        ],
        text=True,
        encoding="utf-8",
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    assert result.returncode == 1
    assert "process_id_number" in result.stdout
    assert leaked_id not in result.stdout
    assert "<sensitive-id:process_id_number>" in result.stdout
    assert "push-decision: blocked_current_tree" in result.stdout
    assert "normal-push-allowed: false" in result.stdout


def test_public_hygiene_script_flags_labeled_process_id_in_python_source(
    tmp_path: Path,
) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "test@example.invalid")
    _git(repo, "config", "user.name", "Test User")

    leaked_id = "4242"
    (repo / "fixture.py").write_text(
        f'PUBLIC_REPORT = "pid={leaked_id}"\n',
        encoding="utf-8",
    )
    _commit_all(repo, "python source process id leak")

    result = subprocess.run(
        [
            sys.executable,
            str(PROJECT / "scripts" / "review_public_hygiene.py"),
            "--project",
            str(repo),
            "--skip-history",
            "--redact-samples",
        ],
        text=True,
        encoding="utf-8",
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    assert result.returncode == 1
    assert "fixture.py" in result.stdout
    assert "process_id_number" in result.stdout
    assert leaked_id not in result.stdout
    assert "<sensitive-id:process_id_number>" in result.stdout


def test_public_hygiene_script_flags_labeled_process_id_number_history(
    tmp_path: Path,
) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "test@example.invalid")
    _git(repo, "config", "user.name", "Test User")

    (repo / "evidence.md").write_text("baseline\n", encoding="utf-8")
    _commit_all(repo, "baseline")

    leaked_id = "4242"
    (repo / "evidence.md").write_text(
        f'{{"process_id": {leaked_id}}}\n',
        encoding="utf-8",
    )
    _commit_all(repo, "process id leak")

    (repo / "evidence.md").write_text(
        '{"process_id": "<process-id>"}\n',
        encoding="utf-8",
    )
    _commit_all(repo, "redact process id")

    result = subprocess.run(
        [
            sys.executable,
            str(PROJECT / "scripts" / "review_public_hygiene.py"),
            "--project",
            str(repo),
            "--base",
            "HEAD~2",
            "--head",
            "HEAD",
            "--format",
            "json",
            "--redact-samples",
        ],
        text=True,
        encoding="utf-8",
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    assert result.returncode == 1
    payload = json.loads(result.stdout)
    assert payload["finding_count"] == 1
    finding = payload["findings"][0]
    assert finding["source"] == "history-added-line"
    assert finding["label"] == "process_id_number"
    assert leaked_id not in finding["sample"]
    assert "<sensitive-id:process_id_number>" in finding["sample"]


def test_public_hygiene_script_flags_labeled_process_id_in_python_history(
    tmp_path: Path,
) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "test@example.invalid")
    _git(repo, "config", "user.name", "Test User")

    (repo / "fixture.py").write_text("PUBLIC_REPORT = 'baseline'\n", encoding="utf-8")
    _commit_all(repo, "baseline")

    leaked_id = "4242"
    (repo / "fixture.py").write_text(
        f'PUBLIC_REPORT = "pid={leaked_id}"\n',
        encoding="utf-8",
    )
    _commit_all(repo, "python source process id leak")

    (repo / "fixture.py").write_text(
        'PUBLIC_REPORT = "pid=<process-id>"\n',
        encoding="utf-8",
    )
    _commit_all(repo, "redact process id")

    result = subprocess.run(
        [
            sys.executable,
            str(PROJECT / "scripts" / "review_public_hygiene.py"),
            "--project",
            str(repo),
            "--base",
            "HEAD~2",
            "--head",
            "HEAD",
            "--format",
            "json",
            "--redact-samples",
        ],
        text=True,
        encoding="utf-8",
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    assert result.returncode == 1
    payload = json.loads(result.stdout)
    assert payload["finding_count"] == 1
    finding = payload["findings"][0]
    assert finding["source"] == "history-added-line"
    assert finding["label"] == "process_id_number"
    assert "fixture.py" in finding["detail"]
    assert leaked_id not in finding["sample"]
    assert "<sensitive-id:process_id_number>" in finding["sample"]


def test_public_hygiene_script_flags_untracked_local_paths(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "test@example.invalid")
    _git(repo, "config", "user.name", "Test User")

    (repo / "README.md").write_text("baseline\n", encoding="utf-8")
    _commit_all(repo, "baseline")

    leaked_path = "C:" + "/Users/" + "localuser" + "/AppData/Local/Temp/capture.png"
    (repo / "draft-evidence.md").write_text(
        f"capture: {leaked_path}\n",
        encoding="utf-8",
    )

    result = subprocess.run(
        [
            sys.executable,
            str(PROJECT / "scripts" / "review_public_hygiene.py"),
            "--project",
            str(repo),
            "--skip-history",
        ],
        text=True,
        encoding="utf-8",
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    assert result.returncode == 1
    assert "untracked-tree" in result.stdout
    assert "windows_user_path" in result.stdout


def test_public_hygiene_script_accepts_redacted_history(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "test@example.invalid")
    _git(repo, "config", "user.name", "Test User")

    (repo / "evidence.md").write_text("capture: redacted\n", encoding="utf-8")
    _commit_all(repo, "baseline")

    (repo / "evidence.md").write_text(
        "capture: local validation capture path redacted\n",
        encoding="utf-8",
    )
    _commit_all(repo, "redacted evidence")

    result = subprocess.run(
        [
            sys.executable,
            str(PROJECT / "scripts" / "review_public_hygiene.py"),
            "--project",
            str(repo),
            "--base",
            "HEAD~1",
            "--head",
            "HEAD",
        ],
        text=True,
        encoding="utf-8",
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    assert result.returncode == 0, result.stdout + result.stderr


def test_public_hygiene_script_json_format_reports_findings(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "test@example.invalid")
    _git(repo, "config", "user.name", "Test User")

    (repo / "evidence.md").write_text("capture: redacted\n", encoding="utf-8")
    _commit_all(repo, "baseline")

    leaked_path = "C:" + "/Users/" + "localuser" + "/AppData/Local/Temp/capture.png"
    (repo / "evidence.md").write_text(f"capture: {leaked_path}\n", encoding="utf-8")
    _commit_all(repo, "leak local path")

    result = subprocess.run(
        [
            sys.executable,
            str(PROJECT / "scripts" / "review_public_hygiene.py"),
            "--project",
            str(repo),
            "--base",
            "HEAD~1",
            "--head",
            "HEAD",
            "--format",
            "json",
        ],
        text=True,
        encoding="utf-8",
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    assert result.returncode == 1
    payload = json.loads(result.stdout)
    assert payload["ok"] is False
    assert payload["finding_count"] >= 1
    assert any(
        finding["source"] == "current-tree"
        and finding["label"] == "windows_user_path"
        for finding in payload["findings"]
    )


def test_public_hygiene_script_redacts_samples_for_public_json(
    tmp_path: Path,
) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "test@example.invalid")
    _git(repo, "config", "user.name", "Test User")

    leaked_path = "C:" + "/Users/" + "localuser" + "/AppData/Local/Temp/capture.png"
    (repo / "evidence.md").write_text(f"capture: {leaked_path}\n", encoding="utf-8")
    _commit_all(repo, "leak local path")

    result = subprocess.run(
        [
            sys.executable,
            str(PROJECT / "scripts" / "review_public_hygiene.py"),
            "--project",
            str(repo),
            "--skip-history",
            "--format",
            "json",
            "--redact-samples",
        ],
        text=True,
        encoding="utf-8",
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    assert result.returncode == 1
    assert "localuser" not in result.stdout
    payload = json.loads(result.stdout)
    assert payload["findings"][0]["sample"] == (
        "capture: <local-user-path>AppData/Local/Temp/capture.png"
    )


def test_public_hygiene_script_redacts_samples_for_public_text(
    tmp_path: Path,
) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "test@example.invalid")
    _git(repo, "config", "user.name", "Test User")

    leaked_path = "C:" + "/Users/" + "localuser" + "/AppData/Local/Temp/capture.png"
    (repo / "evidence.md").write_text(f"capture: {leaked_path}\n", encoding="utf-8")
    _commit_all(repo, "leak local path")

    result = subprocess.run(
        [
            sys.executable,
            str(PROJECT / "scripts" / "review_public_hygiene.py"),
            "--project",
            str(repo),
            "--skip-history",
            "--redact-samples",
        ],
        text=True,
        encoding="utf-8",
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    assert result.returncode == 1
    assert "localuser" not in result.stdout
    assert "<local-user-path>AppData/Local/Temp/capture.png" in result.stdout


def test_public_hygiene_script_json_classifies_history_reachability(
    tmp_path: Path,
) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "test@example.invalid")
    _git(repo, "config", "user.name", "Test User")

    (repo / "evidence.md").write_text("capture: redacted\n", encoding="utf-8")
    _commit_all(repo, "baseline")

    leaked_path = "C:" + "/Users/" + "localuser" + "/AppData/Local/Temp/public.png"
    (repo / "evidence.md").write_text(f"capture: {leaked_path}\n", encoding="utf-8")
    _commit_all(repo, "public leak")
    public_tip = subprocess.check_output(
        ["git", "-C", str(repo), "rev-parse", "HEAD"],
        text=True,
        encoding="utf-8",
    ).strip()
    _git(repo, "update-ref", "refs/remotes/origin/main", public_tip)

    (repo / "evidence.md").write_text(
        "capture: local validation capture path redacted\n",
        encoding="utf-8",
    )
    _commit_all(repo, "redact public leak")

    pending_path = "C:" + "/Users/" + "localuser" + "/AppData/Local/Temp/pending.png"
    (repo / "evidence.md").write_text(f"capture: {pending_path}\n", encoding="utf-8")
    _commit_all(repo, "pending leak")

    (repo / "evidence.md").write_text(
        "capture: local validation capture path redacted\n",
        encoding="utf-8",
    )
    _commit_all(repo, "redact pending leak")

    result = subprocess.run(
        [
            sys.executable,
            str(PROJECT / "scripts" / "review_public_hygiene.py"),
            "--project",
            str(repo),
            "--since",
            "1970-01-01T00:00:00+0000",
            "--head",
            "HEAD",
            "--format",
            "json",
        ],
        text=True,
        encoding="utf-8",
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    assert result.returncode == 1
    payload = json.loads(result.stdout)
    assert payload["public_ref"] == "origin/main"
    assert payload["reachability_counts"] == {
        "already_public": 1,
        "pending_push": 1,
    }
    assert payload["public_presence_counts"] == {
        "present_on_public_ref": 1,
    }
    assert payload["push_decision"] == {
        "status": "blocked_pending_push",
        "normal_push_allowed": False,
        "requires_user_approval": True,
        "next_action": (
            "Fix or remove pending-push findings before a normal public push. "
            "If already-public findings are also present, follow "
            "docs/runbooks/public-history-leak.md before any rewrite or "
            "risk-accepting push."
        ),
    }
    assert any(
        finding["reachability"] == "already_public"
        and finding["commit"] == public_tip
        and finding["public_presence"] == "present_on_public_ref"
        for finding in payload["findings"]
    )
    assert any(
        finding["reachability"] == "pending_push"
        and finding["public_presence"] is None
        and "pending leak" in finding["detail"]
        for finding in payload["findings"]
    )


def test_public_hygiene_script_json_marks_public_history_absent_from_public_tip(
    tmp_path: Path,
) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "test@example.invalid")
    _git(repo, "config", "user.name", "Test User")

    (repo / "evidence.md").write_text("capture: redacted\n", encoding="utf-8")
    _commit_all(repo, "baseline")

    leaked_path = "C:" + "/Users/" + "localuser" + "/AppData/Local/Temp/public.png"
    (repo / "evidence.md").write_text(f"capture: {leaked_path}\n", encoding="utf-8")
    _commit_all(repo, "public leak")

    (repo / "evidence.md").write_text(
        "capture: local validation capture path redacted\n",
        encoding="utf-8",
    )
    _commit_all(repo, "redact public leak")
    public_tip = subprocess.check_output(
        ["git", "-C", str(repo), "rev-parse", "HEAD"],
        text=True,
        encoding="utf-8",
    ).strip()
    _git(repo, "update-ref", "refs/remotes/origin/main", public_tip)

    result = subprocess.run(
        [
            sys.executable,
            str(PROJECT / "scripts" / "review_public_hygiene.py"),
            "--project",
            str(repo),
            "--since",
            "1970-01-01T00:00:00+0000",
            "--head",
            "HEAD",
            "--format",
            "json",
        ],
        text=True,
        encoding="utf-8",
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    assert result.returncode == 1
    payload = json.loads(result.stdout)
    assert payload["reachability_counts"] == {"already_public": 1}
    assert payload["public_presence_counts"] == {"absent_from_public_ref": 1}
    assert payload["push_decision"] == {
        "status": "blocked_already_public_history",
        "normal_push_allowed": False,
        "requires_user_approval": True,
        "next_action": (
            "Stop pushing from the affected branch and follow "
            "docs/runbooks/public-history-leak.md. Explicit user approval is "
            "required before history rewrite/force-push or before a "
            "non-destructive push that accepts residual public-history risk."
        ),
    }
    finding = payload["findings"][0]
    assert finding["reachability"] == "already_public"
    assert finding["public_presence"] == "absent_from_public_ref"
