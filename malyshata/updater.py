"""Проверка и установка обновлений «Малышат» через GitHub Releases."""
from __future__ import annotations

import base64
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import Qt, QThread, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QIcon
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QProgressBar, QPushButton,
                               QTextBrowser, QVBoxLayout)

from . import __version__
from .config import asset_path
from .settings_dialog import STYLE
from .theme import font, localize_stylesheet

GITHUB_OWNER = 'singularitypage'
GITHUB_REPO = 'malyshata'
RELEASES_URL = f'https://github.com/{GITHUB_OWNER}/{GITHUB_REPO}/releases'
DEFAULT_API_URL = f'https://api.github.com/repos/{GITHUB_OWNER}/{GITHUB_REPO}/releases/latest'
# Публичная Atom-лента релизов: не расходует лимит api.github.com (60 запросов/час с IP).
DEFAULT_FEED_URL = f'{RELEASES_URL}.atom'
RELEASE_ASSET_RE = re.compile(r'^Malyshata-.*-win64\.zip$')


class UpdateError(Exception):
    pass


def api_url() -> str:
    return (os.environ.get('MALYSHATA_UPDATE_API') or os.environ.get('ZAYKOTIKI_UPDATE_API')
            or DEFAULT_API_URL)


def version_key(value: str) -> tuple[int, ...]:
    m = re.match(r'^v?(\d+(?:\.\d+)*)', str(value).strip())
    if not m:
        return (0,)
    return tuple(int(x) for x in m.group(1).split('.'))


def is_newer(latest: str, current: str) -> bool:
    a, b = version_key(latest), version_key(current)
    n = max(len(a), len(b))
    return a + (0,) * (n - len(a)) > b + (0,) * (n - len(b))


@dataclass
class ReleaseInfo:
    version: str
    tag: str
    name: str
    notes: str
    published_at: str
    html_url: str
    zip_url: str
    zip_name: str
    zip_size: int = 0
    checksum_url: str | None = None
    checksum_name: str | None = None
    digest: str | None = None


def parse_release(data: dict) -> ReleaseInfo:
    tag = str(data.get('tag_name') or '')
    version = tag.lstrip('v')
    if not version or not re.match(r'^\d', version):
        raise UpdateError('В последнем релизе не указана версия.')
    assets = data.get('assets') or []
    zip_asset = None
    for a in assets:
        nm = str(a.get('name') or '')
        if RELEASE_ASSET_RE.match(nm) and not nm.endswith('.sha256'):
            zip_asset = a
            break
    if zip_asset is None:
        raise UpdateError('В релизе пока нет ZIP-архива для Windows.')
    zip_name = str(zip_asset.get('name'))
    checks = None
    for a in assets:
        nm = str(a.get('name') or '')
        if nm.endswith('.sha256') and (zip_name in nm or zip_name.removesuffix('.zip') in nm):
            checks = a
            break
        if nm.upper() in ('SHA256SUMS.TXT', 'SHA256SUMS'):
            checks = a
    return ReleaseInfo(
        version=version,
        tag=tag,
        name=str(data.get('name') or tag),
        notes=str(data.get('body') or ''),
        published_at=str(data.get('published_at') or ''),
        html_url=str(data.get('html_url') or RELEASES_URL),
        zip_url=str(zip_asset.get('browser_download_url') or ''),
        zip_name=zip_name,
        zip_size=int(zip_asset.get('size') or 0),
        checksum_url=str(checks.get('browser_download_url') or '') if checks else None,
        checksum_name=str(checks.get('name') or '') if checks else None,
        digest=str(zip_asset.get('digest') or '') or None,
    )


def _request(url: str, timeout: float = 20.0, stream: bool = False):
    req = urllib.request.Request(url, headers={
        'User-Agent': f'Malyshata-Updater/{__version__}',
        'Accept': 'application/vnd.github+json, application/octet-stream',
    })
    return urllib.request.urlopen(req, timeout=timeout)


def _http_error_message(exc: urllib.error.HTTPError) -> str:
    if exc.code in (403, 429):
        return (f'GitHub временно ограничил частоту проверок обновлений (код {exc.code}). '
                'Это не связано с интернетом.')
    if exc.code == 404:
        return 'Релизы ещё не опубликованы или репозиторий недоступен.'
    return f'GitHub ответил кодом {exc.code}.'


def _fetch_api_release(url: str, timeout: float = 20.0) -> ReleaseInfo:
    try:
        with _request(url, timeout=timeout) as resp:
            raw = resp.read()
        data = json.loads(raw.decode('utf-8'))
    except urllib.error.HTTPError as exc:
        raise UpdateError(_http_error_message(exc)) from exc
    except Exception as exc:
        raise UpdateError(f'Нет связи с сервером обновлений: {exc}') from exc
    return parse_release(data)


def _html_to_text(value: str) -> str:
    """Аккуратно превратить HTML из Atom-ленты в текст для окна обновления."""
    text = html.unescape(str(value or '')).replace('\r\n', '\n').replace('\r', '\n')
    text = re.sub(r'<h[1-6][^>]*>', '\n## ', text)
    text = re.sub(r'</h[1-6]>', '\n', text)
    text = re.sub(r'<li[^>]*>', '\n- ', text)
    text = re.sub(r'</li>', '', text)
    text = re.sub(r'<br\s*/?>', '\n', text)
    text = re.sub(r'</p>', '\n\n', text)
    text = re.sub(r'<[^>]+>', '', text)
    text = html.unescape(text)
    text = re.sub(r'[ \t]+\n', '\n', text)
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()


def parse_atom_feed(raw: bytes | str) -> ReleaseInfo:
    """Разбор публичной ленты GitHub Releases (обходит лимит api.github.com)."""
    try:
        text = raw.decode('utf-8', errors='replace') if isinstance(raw, (bytes, bytearray)) else str(raw)
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise UpdateError('Не удалось разобрать публичную ленту релизов GitHub.') from exc
    ns = {'a': 'http://www.w3.org/2005/Atom'}
    best = None
    best_key: tuple[int, ...] | None = None
    for entry in root.findall('a:entry', ns):
        link = ''
        for node in entry.findall('a:link', ns):
            href = str(node.attrib.get('href') or '')
            if node.attrib.get('rel', 'alternate') == 'alternate' and '/releases/tag/' in href:
                link = href
                break
        if not link:
            ident = entry.findtext('a:id', '', ns) or ''
            m = re.search(r'(?:/releases/tag/|Repository/\d+/)(v?\d[^/]*)$', ident)
            if m:
                link = f'{RELEASES_URL}/tag/{m.group(1)}'
        if '/releases/tag/' not in link:
            continue
        tag = link.rstrip('/').rsplit('/releases/tag/', 1)[-1]
        version = tag.lstrip('v')
        if not tag or not re.match(r'^\d', version):
            continue
        key = version_key(version)
        if best_key is None or key > best_key:
            best_key = key
            best = (entry, tag, version, link)
    if best is None:
        raise UpdateError('В публичной ленте релизов пока нет подходящих версий.')
    entry, tag, version, link = best
    name = str(entry.findtext('a:title', '', ns) or tag)
    notes = _html_to_text(entry.findtext('a:content', '', ns) or entry.findtext('a:summary', '', ns) or '')
    updated = str(entry.findtext('a:updated', '', ns) or entry.findtext('a:published', '', ns) or '')
    zip_name = f'Malyshata-{version}-win64.zip'
    checksum_name = zip_name + '.sha256'
    download = f'{RELEASES_URL}/download/{tag}'
    return ReleaseInfo(
        version=version,
        tag=tag,
        name=name,
        notes=notes,
        published_at=updated,
        html_url=link or RELEASES_URL,
        zip_url=f'{download}/{zip_name}',
        zip_name=zip_name,
        zip_size=0,
        checksum_url=f'{download}/{checksum_name}',
        checksum_name=checksum_name,
        digest=None,
    )


def fetch_atom_release(timeout: float = 20.0) -> ReleaseInfo:
    try:
        with _request(DEFAULT_FEED_URL, timeout=timeout) as resp:
            raw = resp.read()
    except urllib.error.HTTPError as exc:
        raise UpdateError(_http_error_message(exc)) from exc
    except Exception as exc:
        raise UpdateError(f'Нет связи с сервером обновлений: {exc}') from exc
    return parse_atom_feed(raw)


def fetch_latest_release(api: str | None = None, timeout: float = 20.0) -> ReleaseInfo:
    url = api or api_url()
    if api is not None or url != DEFAULT_API_URL:
        # Явно заданный адрес (тесты, локальное зеркало) не подменяем другим каналом.
        return _fetch_api_release(url, timeout=timeout)
    try:
        return _fetch_api_release(url, timeout=timeout)
    except UpdateError as primary:
        try:
            return fetch_atom_release(timeout=timeout)
        except UpdateError as fallback:
            if 'ограничил' in str(primary):
                raise UpdateError('GitHub временно ограничил проверку обновлений (код 403). '
                                  'Это не связано с интернетом: повтори позже или скачай '
                                  'новую версию вручную со страницы релизов.') from fallback
            raise UpdateError(f'{primary} Запасной канал GitHub тоже не ответил: {fallback}') from fallback


def fetch_expected_sha(info: ReleaseInfo, timeout: float = 20.0) -> str:
    if info.checksum_url:
        try:
            with _request(info.checksum_url, timeout=timeout) as resp:
                text = resp.read().decode('utf-8', errors='replace')
            m = re.search(r'\b([0-9a-fA-F]{64})\b', text)
            if m:
                return m.group(1).lower()
        except Exception as exc:
            raise UpdateError(f'Не удалось загрузить контрольную сумму: {exc}') from exc
    if info.digest and ':' in info.digest:
        val = info.digest.split(':', 1)[1].strip().lower()
        if re.fullmatch(r'[0-9a-f]{64}', val):
            return val
    raise UpdateError('В релизе отсутствует SHA-256 для проверки обновления.')


def download_file(url: str, dest: Path, *, expected_sha: str | None = None,
                  progress=None, timeout: float = 30.0) -> str:
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_suffix(dest.suffix + '.part')
    h = hashlib.sha256()
    try:
        with _request(url, timeout=timeout) as resp:
            total = int(resp.headers.get('Content-Length') or 0)
            got = 0
            with part.open('wb') as f:
                while True:
                    chunk = resp.read(65536)
                    if not chunk:
                        break
                    f.write(chunk)
                    h.update(chunk)
                    got += len(chunk)
                    if progress is not None:
                        progress(got, total)
    except Exception as exc:
        try:
            part.unlink(missing_ok=True)
        except OSError:
            pass
        raise UpdateError(f'Ошибка загрузки: {exc}') from exc
    digest = h.hexdigest()
    if expected_sha and digest.lower() != expected_sha.lower():
        try:
            part.unlink(missing_ok=True)
        except OSError:
            pass
        raise UpdateError('Файл обновления повреждён: SHA-256 не совпадает.')
    part.replace(dest)
    return digest


def extract_zip_safely(zip_path: Path, extract_dir: Path) -> Path:
    extract_dir = Path(extract_dir).resolve()
    extract_dir.mkdir(parents=True, exist_ok=True)
    try:
        with zipfile.ZipFile(zip_path) as zf:
            for info in zf.infolist():
                target = (extract_dir / info.filename).resolve()
                if target != extract_dir and extract_dir not in target.parents:
                    raise UpdateError('Архив обновления содержит недопустимый путь.')
            zf.extractall(extract_dir)
    except zipfile.BadZipFile as exc:
        raise UpdateError('Архив обновления повреждён.') from exc
    candidates = sorted(extract_dir.rglob('Malyshata.exe'), key=lambda p: len(p.parts))
    if not candidates:
        raise UpdateError('В архиве не найден Malyshata.exe.')
    return candidates[0].parent


def update_install_supported() -> bool:
    return bool(getattr(sys, 'frozen', False))


def installed_app_dir() -> Path:
    if getattr(sys, 'frozen', False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def _ps_quote(text: str) -> str:
    return "'" + str(text).replace("'", "''") + "'"


def build_installer_script(pid: int, source_dir: Path, target_dir: Path) -> str:
    src = _ps_quote(str(Path(source_dir).resolve()))
    dst = _ps_quote(str(Path(target_dir).resolve()))
    lines = [
        "$ErrorActionPreference = 'SilentlyContinue'",
        f"$waitPid = {int(pid)}",
        f"$src = {src}",
        f"$dst = {dst}",
        "$log = Join-Path $env:TEMP 'Malyshata-update.log'",
        "try {",
        "  \"[$(Get-Date -Format o)] update start\" | Out-File -LiteralPath $log -Append -Encoding utf8",
        "  for ($i = 0; $i -lt 360; $i++) { if (-not (Get-Process -Id $waitPid -ErrorAction SilentlyContinue)) { break }; Start-Sleep -Milliseconds 250 }",
        "  Start-Sleep -Milliseconds 500",
        "  & robocopy $src $dst /E /IS /IT /R:6 /W:1 /NFL /NDL /NJH /NJS /NP | Out-File -LiteralPath $log -Append -Encoding utf8",
        "  $rc = $LASTEXITCODE",
        "  \"robocopy rc=$rc\" | Out-File -LiteralPath $log -Append -Encoding utf8",
        "  $exe = Join-Path $dst 'Malyshata.exe'",
        "  if (Test-Path -LiteralPath $exe) {",
        "    $psi = New-Object System.Diagnostics.ProcessStartInfo",
        "    $psi.FileName = $exe",
        "    $psi.WorkingDirectory = $dst",
        "    $psi.UseShellExecute = $false",
        "    $psi.CreateNoWindow = $true",
        "    [System.Diagnostics.Process]::Start($psi) | Out-Null",
        "  }",
        "  Start-Sleep -Milliseconds 800",
        "  Remove-Item -LiteralPath (Split-Path $src -Parent) -Recurse -Force -ErrorAction SilentlyContinue",
        "} catch { \"[$(Get-Date -Format o)] $_\" | Out-File -LiteralPath $log -Append -Encoding utf8 }",
    ]
    return "\n".join(lines)


def launch_installer(source_dir: Path, target_dir: Path, pid: int) -> bool:
    if os.name != 'nt':
        raise UpdateError('Автоустановка поддерживается только в Windows.')
    source_dir = Path(source_dir)
    if not (source_dir / 'Malyshata.exe').is_file():
        raise UpdateError('В подготовленном обновлении нет Malyshata.exe.')
    script = build_installer_script(pid, source_dir, target_dir)
    encoded = base64.b64encode(script.encode('utf-16le')).decode('ascii')
    ps = Path(os.environ.get('SystemRoot', r'C:\Windows')) / 'System32' / 'WindowsPowerShell' / 'v1.0' / 'powershell.exe'
    if not ps.is_file():
        ps = Path('powershell.exe')
    subprocess.Popen([str(ps), '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass',
                      '-WindowStyle', 'Hidden', '-EncodedCommand', encoded],
                     creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0), close_fds=True,
                     cwd=str(Path(tempfile.gettempdir())))
    return True


class ReleaseCheckThread(QThread):
    done = Signal(object, str)

    def __init__(self, url: str | None = None, parent=None):
        super().__init__(parent)
        self.url = url

    def run(self) -> None:
        try:
            info = fetch_latest_release(self.url)
        except Exception as exc:
            self.done.emit(None, str(exc))
        else:
            self.done.emit(info, '')


class UpdateDownloadThread(QThread):
    progress = Signal(int, int)
    done = Signal(str, str)

    def __init__(self, info: ReleaseInfo, staging_dir: Path, parent=None):
        super().__init__(parent)
        self.info = info
        self.staging_dir = Path(staging_dir)

    def run(self) -> None:
        try:
            self.staging_dir.mkdir(parents=True, exist_ok=True)
            sha = fetch_expected_sha(self.info)
            zip_path = self.staging_dir / self.info.zip_name
            download_file(self.info.zip_url, zip_path, expected_sha=sha,
                          progress=lambda got, total: self.progress.emit(got, total))
            extract_dir = self.staging_dir / 'extracted'
            if extract_dir.exists():
                shutil.rmtree(extract_dir, ignore_errors=True)
            source = extract_zip_safely(zip_path, extract_dir)
        except Exception as exc:
            self.done.emit('', str(exc))
        else:
            self.done.emit(str(source), '')


class UpdateDialog(QDialog):
    def __init__(self, current_version: str, *, info: ReleaseInfo | None = None,
                 auto_install: bool = False, install_handler=None, parent=None):
        super().__init__(parent)
        self.current_version = current_version
        self._info: ReleaseInfo | None = None
        self._auto_install = bool(auto_install)
        self._install_handler = install_handler
        self._state = 'idle'
        self._check_thread = None
        self._download_thread = None
        self._source_dir = ''
        self.setWindowTitle('Обновление Малышат')
        self.setWindowIcon(QIcon(str(asset_path('app_icon.ico'))))
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        self.setModal(True)
        self.setMinimumWidth(640)
        self.setFont(font(14))
        self.setStyleSheet(localize_stylesheet(STYLE + UPDATE_QSS))
        self._build()
        if info is not None:
            self._set_info(info)
        else:
            self._start_check()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 24)
        root.setSpacing(12)
        title = QLabel('Обновление игры', self)
        title.setObjectName('UpdateTitle')
        root.addWidget(title)
        self.cur_label = QLabel(f'Установлена версия {self.current_version}', self)
        self.cur_label.setObjectName('MutedLabel')
        root.addWidget(self.cur_label)
        self.status = QLabel('Проверяем обновления…', self)
        self.status.setWordWrap(True)
        self.status.setObjectName('UpdateStatus')
        root.addWidget(self.status)
        self.progress = QProgressBar(self)
        self.progress.setRange(0, 0)
        self.progress.setTextVisible(True)
        self.progress.setFixedHeight(20)
        root.addWidget(self.progress)
        self.notes = QTextBrowser(self)
        self.notes.setOpenExternalLinks(True)
        self.notes.setMinimumHeight(190)
        self.notes.setMaximumHeight(280)
        self.notes.setObjectName('UpdateNotes')
        root.addWidget(self.notes)
        self.hint = QLabel('Обновление скачается с GitHub, проверится по SHA-256 и установится с перезапуском.', self)
        self.hint.setWordWrap(True)
        self.hint.setObjectName('MutedLabel')
        root.addWidget(self.hint)
        row = QHBoxLayout()
        row.addStretch(1)
        self.btn_close = QPushButton('Закрыть', self)
        self.btn_close.setObjectName('GhostButton')
        self.btn_close.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_close.clicked.connect(self.reject)
        self.btn_primary = QPushButton('Обновить игру', self)
        self.btn_primary.setObjectName('PrimaryButton')
        self.btn_primary.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_primary.setDefault(True)
        self.btn_primary.clicked.connect(self._on_primary)
        row.addWidget(self.btn_close)
        row.addWidget(self.btn_primary)
        root.addLayout(row)

    def _clear_notes(self) -> None:
        self.notes.clear()
        self.notes.hide()

    def _show_progress(self, mode: str = 'busy', value: int = 0) -> None:
        if mode == 'busy':
            self.progress.setRange(0, 0)
        else:
            self.progress.setRange(0, 100)
            self.progress.setValue(value)
        self.progress.show()

    def _hide_progress(self) -> None:
        self.progress.hide()

    def _set_primary(self, text: str | None) -> None:
        if not text:
            self.btn_primary.hide()
        else:
            self.btn_primary.setText(text)
            self.btn_primary.setEnabled(True)
            self.btn_primary.show()

    def _start_check(self) -> None:
        self._state = 'checking'
        self._clear_notes()
        self._set_primary(None)
        self.btn_close.setEnabled(True)
        self.status.setText('Проверяем обновления…')
        self.hint.show()
        self._show_progress('busy')
        self._check_thread = ReleaseCheckThread(parent=self)
        self._check_thread.done.connect(self._check_done)
        self._check_thread.start()

    def _check_done(self, info, error: str) -> None:
        self._check_thread = None
        self._hide_progress()
        if error:
            self._state = 'check_error'
            self.status.setText('Не удалось проверить обновления')
            message = error.strip()
            if 'ограничил' not in message:
                message += '\n\nПроверь подключение к интернету и попробуй ещё раз.'
            message += f'\n\n[Открыть страницу релизов на GitHub]({RELEASES_URL})'
            self.notes.setMarkdown(message)
            self.notes.show()
            self._set_primary('Повторить')
            self.adjustSize()
            return
        if info is not None and is_newer(info.version, self.current_version):
            self._set_info(info)
        else:
            self._state = 'up_to_date'
            self._info = info
            self.status.setText(f'Установлена последняя версия — {self.current_version}.')
            self.hint.setText('Когда выйдет новая версия, здесь появится кнопка «Обновить игру».')
            self._set_primary(None)
            self.adjustSize()

    def _set_info(self, info: ReleaseInfo) -> None:
        self._info = info
        self._state = 'available'
        self.status.setText(f'Доступна новая версия {info.version}  ·  у вас {self.current_version}')
        body = info.notes.strip() or 'Новая версия Малышат уже ждёт!'
        body += f"\n\n[Открыть релиз на GitHub]({info.html_url})"
        self.notes.setMarkdown(body)
        self.notes.show()
        self._hide_progress()
        self.hint.setText('Нажми «Обновить игру»: архив скачается, проверится по SHA-256, приложение перезапустится и установит новую версию.' if self._auto_install else 'Открыт исходный запуск: архив можно скачать, а автоустановка работает в собранной exe-версии.')
        self._set_primary('Обновить игру')
        self.adjustSize()

    def _start_download(self) -> None:
        if self._info is None:
            return
        self._state = 'downloading'
        self.btn_close.setEnabled(False)
        self._set_primary(None)
        self.status.setText('Скачиваем обновление…')
        self.hint.setText('Не закрывай окно: после загрузки приложение само перезапустится и установит обновление.')
        self._show_progress('percent', 0)
        root = Path(tempfile.gettempdir()) / f'MalyshataUpdate-{self._info.version}'
        self._download_thread = UpdateDownloadThread(self._info, root, parent=self)
        self._download_thread.progress.connect(self._download_progress)
        self._download_thread.done.connect(self._download_done)
        self._download_thread.start()

    def _download_progress(self, got: int, total: int) -> None:
        if total > 0:
            pct = max(0, min(100, int(got * 100 / total)))
            self.progress.setRange(0, 100)
            self.progress.setValue(pct)
            self.status.setText(f'Скачиваем обновление… {pct}%')
        else:
            self.status.setText(f'Скачиваем обновление… {got / 1048576:.1f} МБ')

    def _download_done(self, source_dir: str, error: str) -> None:
        self._download_thread = None
        self.btn_close.setEnabled(True)
        self._hide_progress()
        if error:
            self._state = 'download_error'
            self.status.setText('Не удалось скачать обновление')
            self.notes.setPlainText(error)
            self.notes.show()
            self.hint.setText('Можно попробовать ещё раз или скачать релиз вручную с GitHub.')
            self._set_primary('Повторить')
            self.adjustSize()
            return
        self._source_dir = source_dir
        if self._auto_install and self._install_handler is not None:
            self.status.setText('Обновление загружено. Устанавливаю и перезапускаю…')
            self.hint.setText('Приложение закроется на пару секунд и откроется уже в новой версии.')
            self.repaint()
            try:
                ok = bool(self._install_handler(Path(source_dir), self._info))
            except Exception as exc:
                ok = False
                self._state = 'download_error'
                self.status.setText('Не удалось запустить установку')
                self.notes.setPlainText(str(exc))
                self.notes.show()
                self._set_primary('Повторить')
                return
            if ok:
                self.accept()
                return
            self._state = 'download_error'
            self.status.setText('Не удалось запустить установку')
            self.notes.setPlainText('Не удалось запустить установщик. Закрой окно и попробуй ещё раз.')
            self.notes.show()
            self._set_primary('Повторить')
            self.adjustSize()
            return
        self._state = 'manual_downloaded'
        self.status.setText(f'Архив {self._info.version} готов к установке.')
        self.hint.setText('Автоустановка доступна только в собранной exe-версии. Открой страницу релиза и скачай архив оттуда.')
        self._set_primary('Открыть страницу релиза')
        self.adjustSize()

    def _on_primary(self) -> None:
        if self._state == 'available':
            self._start_download()
        elif self._state in ('check_error', 'download_error'):
            if self._state == 'check_error' or self._info is None:
                self._start_check()
            else:
                self._start_download()
        elif self._state == 'manual_downloaded' and self._info is not None:
            QDesktopServices.openUrl(QUrl(self._info.html_url))

    def reject(self) -> None:
        if self._state == 'downloading':
            return
        super().reject()


UPDATE_QSS = """
QDialog { background-color: #fff8f0; }
QLabel#UpdateTitle { color: #4b3346; font-size: 26px; font-weight: 700; }
QLabel#UpdateStatus { color: #5a3a50; font-size: 16px; font-weight: 600; padding-top: 4px; }
QTextBrowser#UpdateNotes { background-color: #fffdf8; border: 1.5px solid #eed9df; border-radius: 16px; padding: 10px 12px; color: #5a3a50; font-size: 14px; }
QProgressBar { background-color: #fff3ef; border: 1.5px solid #e6c7d2; border-radius: 10px; text-align: center; color: #6d4a60; font-size: 12px; }
QProgressBar::chunk { background-color: #ff96ad; border-radius: 8px; }
"""
