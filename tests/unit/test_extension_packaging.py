"""Offline packaging preserves exact source and refuses unsafe/ambiguous output."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import zipfile

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def packager(monkeypatch):
    for name in ("verify_extension_release", "package_extension"):
        spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / (name + ".py"))
        module = importlib.util.module_from_spec(spec)
        monkeypatch.setitem(sys.modules, name, module)
        spec.loader.exec_module(module)
    return module


@pytest.fixture
def source(tmp_path):
    root = tmp_path / "extension"
    (root / "config").mkdir(parents=True)
    (root / "demo").mkdir()
    (root / "config/extension.toml").write_text('[package]\nversion="1.2.3"\n[[python.module]]\nname="demo"\n')
    (root / "demo/__init__.py").write_text('raise RuntimeError("never execute packaged code")\n')
    (root / "demo/settings.json").write_text('{"origin": 7}\n')
    return root


def test_preview_and_reproducible_exact_archive(packager, source, tmp_path):
    cache = source / "demo/__pycache__"
    cache.mkdir()
    (cache / "ignored.pyc").write_bytes(b"cache")
    first, second = tmp_path / "first.zip", tmp_path / "second.zip"
    before = {p.relative_to(source): p.read_bytes() for p in source.rglob('*') if p.is_file()}
    preview = packager.package(source, first, dry_run=True)
    assert preview['status'] == 'preview' and not preview['created'] and not first.exists()
    result = packager.package(source, first)
    assert result['status'] == 'packaged' and result['verification']['status'] == 'passed'
    assert result['live_validation'] == 'not_performed'
    assert result['files'] == preview['files']
    for p in source.rglob('*'):
        if p.is_file():
            os.utime(p, (1700000000, 1700000000))
    again = packager.package(source, second)
    assert again['archive_sha256'] == result['archive_sha256']
    assert first.read_bytes() == second.read_bytes()
    with zipfile.ZipFile(first) as archive:
        assert set(archive.namelist()) == set(preview['files'])
        assert 'config/extension.toml' in archive.namelist()
        for info in archive.infolist():
            assert info.date_time == (1980,1,1,0,0,0)
            assert archive.read(info) == before[Path(info.filename)]
        # This is the tool's own verified output, not an untrusted archive.
        archive.extractall(tmp_path / 'relocated')
    assert packager.release.verify(tmp_path / 'relocated', archive_path=first)['status'] == 'passed'
    assert before == {p.relative_to(source): p.read_bytes() for p in source.rglob('*') if p.is_file()}


def test_edited_generated_provenance_is_preserved_not_promoted(packager, source, tmp_path):
    provenance = b'{"live_validation":"not_performed","generated_files":{"demo/settings.json":"old"}}'
    (source / 'generation.json').write_bytes(provenance)
    result = packager.package(source, tmp_path / 'edited.zip')
    assert result['status'] == 'packaged'
    assert result['files']['demo/settings.json']['sha256'] == hashlib.sha256((source/'demo/settings.json').read_bytes()).hexdigest()
    assert (source / 'generation.json').read_bytes() == provenance


@pytest.mark.parametrize('fault',['existing','inside','relative','extension','missing-parent','syntax','missing-module'])
def test_preflight_refusal_never_writes_or_overwrites(packager, source, tmp_path, fault):
    archive = tmp_path / 'new.zip'
    if fault == 'existing':
        archive.write_bytes(b'preserve')
    elif fault == 'inside':
        archive = source / 'new.zip'
    elif fault == 'relative':
        archive = Path('relative.zip')
    elif fault == 'extension':
        archive = tmp_path / 'new.txt'
    elif fault == 'missing-parent':
        archive = tmp_path / 'missing/new.zip'
    elif fault == 'syntax':
        (source/'demo/__init__.py').write_text('def invalid syntax:')
    else:
        (source/'config/extension.toml').write_text('[package]\nversion="1"\n[[python.module]]\nname="missing"\n')
    for dry_run in (True,False):
        result = packager.package(source, archive, dry_run=dry_run)
        assert result['status'] == 'failed' and not result['created']
    if fault == 'existing':
        assert archive.read_bytes() == b'preserve'
    else:
        assert not archive.exists()


def test_source_edit_during_write_is_not_certified(packager, source, tmp_path, monkeypatch):
    real_verify = packager.release.verify
    def changed(*args, **kwargs):
        (source/'demo/settings.json').write_text('{"origin": 9}')
        return real_verify(*args, **kwargs)
    monkeypatch.setattr(packager.release, 'verify', changed)
    archive = tmp_path/'changed.zip'
    result = packager.package(source,archive)
    assert result['status'] == 'failed' and result['created'] and archive.exists()
    assert result['verification']['status'] == 'failed'
    assert any('ZIP content differs' in e for e in result['verification']['errors'])


def test_write_failure_retains_only_new_output(packager, source, tmp_path, monkeypatch):
    def fail(*args, **kwargs):
        raise OSError('simulated disk error')
    monkeypatch.setattr(zipfile.ZipFile, 'writestr', fail)
    archive = tmp_path/'partial.zip'
    result = packager.package(source,archive)
    assert result['status'] == 'failed' and result['created'] and archive.exists()
    assert 'retained' in result['note']
    assert (source/'demo/settings.json').read_text() == '{"origin": 7}\n'


@pytest.mark.skipif(os.name != 'nt', reason='Windows junction protection')
@pytest.mark.parametrize('location',['source-root','source-child','output-parent'])
def test_windows_junction_is_refused_before_traversal(packager, source, tmp_path, location):
    external = tmp_path/'external'
    external.mkdir()
    (external/'keep.txt').write_text('preserve')
    junction = source/'linked' if location == 'source-child' else tmp_path/'linked'
    destination = source if location == 'source-root' else external
    created = subprocess.run(['cmd','/c','mklink','/J',str(junction),str(destination)],
                             capture_output=True,text=True,timeout=10)
    assert created.returncode == 0, created.stderr
    archive = junction/'new.zip' if location == 'output-parent' else tmp_path/'new.zip'
    origin = junction if location == 'source-root' else source
    result = packager.package(origin,archive)
    assert result['status'] == 'failed' and not result['created']
    assert 'junction' in result['errors'][0]
    assert not archive.exists() and (external/'keep.txt').read_text() == 'preserve'
    if location != 'output-parent':
        assert packager.release.verify(origin)['status'] == 'failed'


def test_cli_packages_then_refuses_existing_output(source,tmp_path):
    args = [sys.executable,str(ROOT/'scripts/package_extension.py'),str(source),'--archive',str(tmp_path/'cli.zip')]
    result = subprocess.run(args,capture_output=True,text=True,timeout=10)
    assert result.returncode == 0 and json.loads(result.stdout)['status'] == 'packaged'
    repeated = subprocess.run(args,capture_output=True,text=True,timeout=10)
    assert repeated.returncode == 1 and json.loads(repeated.stdout)['status'] == 'failed'
