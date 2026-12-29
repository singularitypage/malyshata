from __future__ import annotations

import hashlib
import urllib.error
import zipfile

import pytest

from malyshata import updater


def _release_data(tmp_path):
    zpath = tmp_path / 'Malyshata-1.2.3-win64.zip'
    with zipfile.ZipFile(zpath, 'w') as zf:
        zf.writestr('Malyshata/Malyshata.exe', b'MZ-not-really-exe')
        zf.writestr('Malyshata/_internal/data.txt', 'hello')
    sha = hashlib.sha256(zpath.read_bytes()).hexdigest()
    sums = tmp_path / (zpath.name + '.sha256')
    sums.write_text(sha + '  ' + zpath.name + '\n', encoding='utf-8')
    return {
        'tag_name': 'v1.2.3', 'name': 'Малышата 1.2.3', 'body': 'Что нового: \n- круглые мордочки',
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
    assert info.zip_name == 'Malyshata-1.2.3-win64.zip'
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
    assert src.name == 'Malyshata'
    assert (src / 'Malyshata.exe').is_file()
    with pytest.raises(updater.UpdateError):
        updater.download_file(info.zip_url, tmp_path / 'bad.zip', expected_sha='0' * 64)


def test_zip_slip_is_rejected(tmp_path):
    bad = tmp_path / 'bad.zip'
    with zipfile.ZipFile(bad, 'w') as zf:
        zf.writestr('../evil.txt', 'nope')
    with pytest.raises(updater.UpdateError):
        updater.extract_zip_safely(bad, tmp_path / 'x')


def test_installer_script_quotes_and_waits_for_app(tmp_path):
    source = tmp_path / "O'Brien update" / 'Malyshata'
    script = updater.build_installer_script(4242, source, tmp_path / 'target app')
    assert '$waitPid = 4242' in script
    assert "O''Brien update" in script
    assert 'robocopy' in script.lower()
    assert 'Malyshata.exe' in script
    assert 'Start-Sleep' in script
    assert updater.RELEASES_URL.startswith('https://github.com/')


ATOM_FEED = '''<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <entry>
    <id>tag:github.com,2008:Repository/1512570637/v1.13.0</id>
    <updated>2026-12-29T12:52:58Z</updated>
    <link rel="alternate" type="text/html" href="https://github.com/singularitypage/malyshata/releases/tag/v1.13.0"/>
    <title>Малышата 1.13.0</title>
    <content type="html">&lt;h2&gt;Что нового&lt;/h2&gt;&lt;ul&gt;&lt;li&gt;Старое&lt;/li&gt;&lt;/ul&gt;</content>
  </entry>
  <entry>
    <id>tag:github.com,2008:Repository/1512570637/v1.13.1</id>
    <updated>2026-12-30T10:00:00Z</updated>
    <link rel="alternate" type="text/html" href="https://github.com/singularitypage/malyshata/releases/tag/v1.13.1"/>
    <title>Малышата 1.13.1</title>
    <content type="html">&lt;h2&gt;Что нового&lt;/h2&gt;&lt;ul&gt;&lt;li&gt;&lt;strong&gt;Обновления без лимита API.&lt;/strong&gt; Запасная лента.&lt;/li&gt;&lt;/ul&gt;</content>
  </entry>
</feed>'''


class _FakeResponse:
    def __init__(self, data: bytes):
        self._data = data

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return self._data


def test_atom_feed_without_api_gives_latest_release_and_direct_links():
    info = updater.parse_atom_feed(ATOM_FEED)
    assert info.version == '1.13.1' and info.tag == 'v1.13.1'
    assert info.name == 'Малышата 1.13.1'
    assert info.zip_name == 'Malyshata-1.13.1-win64.zip'
    assert info.zip_url == ('https://github.com/singularitypage/malyshata/releases/download/'
                            'v1.13.1/Malyshata-1.13.1-win64.zip')
    assert info.checksum_url == info.zip_url + '.sha256'
    assert info.checksum_name == info.zip_name + '.sha256'
    assert info.html_url.endswith('/releases/tag/v1.13.1')
    assert info.published_at == '2026-12-30T10:00:00Z'
    assert '## Что нового' in info.notes and '- Обновления без лимита API. Запасная лента.' in info.notes
    assert '<li>' not in info.notes and '<strong>' not in info.notes


def test_bad_atom_feed_is_a_clear_update_error():
    with pytest.raises(updater.UpdateError, match='ленту релизов'):
        updater.parse_atom_feed('<not-xml')
    with pytest.raises(updater.UpdateError):
        updater.parse_atom_feed('<feed xmlns="http://www.w3.org/2005/Atom"></feed>')


def test_fetch_latest_release_falls_back_to_atom_on_403(monkeypatch):
    monkeypatch.delenv('MALYSHATA_UPDATE_API', raising=False)
    monkeypatch.delenv('ZAYKOTIKI_UPDATE_API', raising=False)
    calls = []

    def fake_request(url, timeout=20.0, stream=False):
        calls.append(url)
        if url == updater.DEFAULT_API_URL:
            raise urllib.error.HTTPError(url, 403, 'rate limit exceeded', {}, None)
        if url == updater.DEFAULT_FEED_URL:
            return _FakeResponse(ATOM_FEED.encode('utf-8'))
        raise AssertionError('unexpected url: ' + url)

    monkeypatch.setattr(updater, '_request', fake_request)
    info = updater.fetch_latest_release()
    assert info.version == '1.13.1'
    assert calls == [updater.DEFAULT_API_URL, updater.DEFAULT_FEED_URL]


def test_explicit_update_api_is_not_silently_replaced_by_public_feed(monkeypatch):
    monkeypatch.setenv('MALYSHATA_UPDATE_API', 'https://example.test/custom-release.json')
    calls = []

    def fake_request(url, timeout=20.0, stream=False):
        calls.append(url)
        raise urllib.error.HTTPError(url, 403, 'rate limit exceeded', {}, None)

    monkeypatch.setattr(updater, '_request', fake_request)
    with pytest.raises(updater.UpdateError, match='403'):
        updater.fetch_latest_release()
    assert calls == ['https://example.test/custom-release.json']


def test_rate_limit_fallback_failure_mentions_manual_download(monkeypatch):
    monkeypatch.delenv('MALYSHATA_UPDATE_API', raising=False)
    monkeypatch.delenv('ZAYKOTIKI_UPDATE_API', raising=False)
    calls = []

    def fake_request(url, timeout=20.0, stream=False):
        calls.append(url)
        raise urllib.error.HTTPError(url, 403, 'rate limit exceeded', {}, None)

    monkeypatch.setattr(updater, '_request', fake_request)
    with pytest.raises(updater.UpdateError) as exc_info:
        updater.fetch_latest_release()
    message = str(exc_info.value)
    assert '403' in message and 'ограничил' in message and 'вручную' in message
    assert calls == [updater.DEFAULT_API_URL, updater.DEFAULT_FEED_URL]
