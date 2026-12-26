from __future__ import annotations

import hashlib
import zipfile

import pytest

from zaykotiki import updater


def _release_data(tmp_path):
    zpath = tmp_path / 'Zaykotiki-1.2.3-win64.zip'
    with zipfile.ZipFile(zpath, 'w') as zf:
        zf.writestr('Zaykotiki/Zaykotiki.exe', b'MZ-not-really-exe')
        zf.writestr('Zaykotiki/_internal/data.txt', 'hello')
    sha = hashlib.sha256(zpath.read_bytes()).hexdigest()
    sums = tmp_path / (zpath.name + '.sha256')
    sums.write_text(sha + '  ' + zpath.name + '\n', encoding='utf-8')
    return {
        'tag_name': 'v1.2.3', 'name': 'Зайкотики 1.2.3', 'body': 'Что нового: \n- круглые мордочки',
        'published_at': '2026-12-26T12:00:00Z', 'html_url': 'https://example.test/release',
        'assets': [
            {'name': zpath.name, 'size': zpath.stat().st_size, 'browser_download_url': zpath.as_uri(),
             'digest': 'sha256:' + sha},
            {'name': sums.name, 'size': sums.stat().st_size, 'browser_download_url': sums.as_uri()},
        ],
    }, zpath, sha


def test_version_compare():
    assert updater.is_newer('1.1.0', '1.0.0')
    assert updater.is_newer('v1.2', '1.1.9')
    assert updater.is_newer('1.0.0.1', '1.0.0')
    assert not updater.is_newer('1.1.0', '1.1.0')
    assert not updater.is_newer('1.0.9', '1.1.0')
    assert updater.version_key('v2.10.3-beta') == (2, 10, 3)


def test_parse_release_and_checksum(tmp_path):
    data, zp, sha = _release_data(tmp_path)
    info = updater.parse_release(data)
    assert info.version == '1.2.3'
    assert info.zip_name == 'Zaykotiki-1.2.3-win64.zip'
    assert info.zip_url == zp.as_uri()
    assert info.checksum_url.endswith('.sha256')
    assert updater.fetch_expected_sha(info) == sha
    assert info.notes.startswith('Что нового')


def test_parse_release_without_zip_is_error():
    with pytest.raises(updater.UpdateError):
        updater.parse_release({'tag_name': 'v1.2.3', 'assets': []})
    with pytest.raises(updater.UpdateError):
        updater.parse_release({'tag_name': ''})


def test_download_verifies_sha_and_extracts_update(tmp_path):
    data, zp, sha = _release_data(tmp_path)
    info = updater.parse_release(data)
    got = tmp_path / 'download.zip'
    seen = []
    digest = updater.download_file(info.zip_url, got, expected_sha=sha,
                                   progress=lambda a, b: seen.append((a, b)))
    assert digest == sha and got.read_bytes() == zp.read_bytes()
    assert seen and seen[-1][0] == zp.stat().st_size
    src = updater.extract_zip_safely(got, tmp_path / 'extracted')
    assert src.name == 'Zaykotiki'
    assert (src / 'Zaykotiki.exe').is_file()
    with pytest.raises(updater.UpdateError):
        updater.download_file(info.zip_url, tmp_path / 'bad.zip', expected_sha='0' * 64)


def test_zip_slip_is_rejected(tmp_path):
    bad = tmp_path / 'bad.zip'
    with zipfile.ZipFile(bad, 'w') as zf:
        zf.writestr('../evil.txt', 'nope')
    with pytest.raises(updater.UpdateError):
        updater.extract_zip_safely(bad, tmp_path / 'x')


def test_installer_script_quotes_and_waits_for_app(tmp_path):
    source = tmp_path / "O'Brien update" / 'Zaykotiki'
    script = updater.build_installer_script(4242, source, tmp_path / 'target app')
    assert '$waitPid = 4242' in script
    assert "O''Brien update" in script
    assert 'robocopy' in script.lower()
    assert 'Zaykotiki.exe' in script
    assert 'Start-Sleep' in script
    assert updater.RELEASES_URL.startswith('https://github.com/')
