from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QImage, QPainter

from malyshata import __version__
from malyshata.changelog_dialog import (ChangelogDialog, chronological_markdown,
                                          load_changelog_text, split_releases)
from malyshata.config import asset_path
from malyshata.settings_dialog import SettingsDialog
from malyshata.world import Particle, World

ROOT = Path(__file__).resolve().parents[1]


def make_world() -> World:
    return World(width=800, height=600, cat_count=1, rng_seed=1, cursor_chase=False,
                 auto_cards=False, icon_curiosity=0, icon_mischief=0, icon_stealing=False)


def test_changelog_asset_has_all_releases_from_first_to_last() -> None:
    text = load_changelog_text()
    releases = split_releases(text)
    assert releases[-1].startswith("## 1.0.0")
    assert releases[0].startswith(f"## {__version__}")
    chrono = chronological_markdown()
    assert chrono.index("## 1.0.0") < chrono.index(f"## {__version__}")
    assert asset_path("changelog.md").read_text(encoding="utf-8").strip() == text.strip()
    assert (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").strip() == text.strip()


def test_changelog_dialog_shows_full_history(qt_app) -> None:
    dlg = ChangelogDialog(theme="experimental")
    plain = dlg.text.toPlainText()
    assert "1.0.0" in plain and __version__ in plain
    dlg.close()


def test_settings_update_history_button_opens_full_history(qt_app, monkeypatch) -> None:
    dlg = SettingsDialog({"cat_count": 3, "autostart": False}, ["Буся"])
    shown = {}

    def fake_exec(self):
        shown["text"] = self.text.toPlainText()
        return 0

    monkeypatch.setattr(ChangelogDialog, "exec", fake_exec)
    assert dlg.btn_changelog.text() == "История обновлений"
    dlg.btn_changelog.click()
    assert "1.0.0" in shown.get("text", "") and __version__ in shown["text"]
    dlg.close()


def test_power_saving_still_draws_cat_speech_but_not_hearts(qt_app) -> None:
    from malyshata.effects_art import paint_particles

    world = make_world()

    def render(only_speech: bool) -> QImage:
        img = QImage(400, 300, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(0)
        p = QPainter(img)
        paint_particles(p, world, only_speech=only_speech)
        p.end()
        return img

    world.particles = [Particle("text", 200, 180, 0, 0, 0.5, 1.0, 17, "#5a3a50", 0, 0, 0, "мур-мур~")]
    speech = render(True)
    assert any(((speech.pixel(x, y) >> 24) & 255) > 0 for y in range(0, 300, 4) for x in range(0, 400, 4))
    world.particles = [Particle("heart", 200, 180, 0, 0, 0.5, 1.0, 16, "#ff8fa9")]
    quiet = render(True)
    assert all(((quiet.pixel(x, y) >> 24) & 255) == 0 for y in range(300) for x in range(400))
    loud = render(False)
    assert any(((loud.pixel(x, y) >> 24) & 255) > 0 for y in range(300) for x in range(400))
