"""The language of the interface, and the translations."""

import pickle
import re
import xml.etree.ElementTree as ElementTree
from pathlib import Path

import pytest
from PySide6.QtCore import QTranslator, QUrl

from gui_tools import load, values
from kroup import i18n
from kroup.audio.messages import Message

CATALOGS = Path(__file__).parents[1] / "src/kroup/translations"  # not in the package


@pytest.fixture
def french(app):
    translators = i18n.install(app, "fr")
    assert translators
    yield
    for translator in translators:
        app.removeTranslator(translator)


@pytest.mark.parametrize("wanted, language", [
    (["fr-Latn-FR", "fr-FR", "fr"], "fr"),
    (["fr_CA"], "fr"),
    (["en-US", "en", "fr-FR", "fr"], "en"),  # and not the only one that has a file
    (["tlh", "fr"], "fr"),
    (["C"], "en"),
    ([], "en")])
def test_the_language_is_the_first_known_one(wanted, language):
    assert i18n.choose_language(wanted) == language


def test_a_regional_language_wins_over_the_general_one(monkeypatch):
    monkeypatch.setattr(i18n, "languages", lambda: ["en", "pt", "pt_BR"])
    assert i18n.choose_language(["pt-Latn-BR"]) == "pt_BR"
    assert i18n.choose_language(["pt-PT"]) == "pt"


def test_english_needs_no_translator(app):
    assert i18n.install(app, "en") == []


def test_the_window_in_french(french, gui, make_file):
    client, session, window = gui
    load(session.openFiles, [make_file("a.wav", 20)], session)
    texts = values(window, "item => item.visible && item.text")
    assert {"Tout", "Suivre", "Projet ▾", "Ouvrir…", "100\u00a0%", "0:00,0"} <= set(texts)
    assert not {"Fit", "Follow", "Open song…"} & set(texts)
    session.openFiles([QUrl("https://example.org/a.wav")])
    assert session.message == "https://example.org/a.wav\u00a0: ce n’est pas un fichier local"


def test_errors_of_the_audio_package_in_french(french, gui, tmp_path):
    client, session, window = gui
    load(session.openFiles, [QUrl.fromLocalFile(str(tmp_path / "missing.wav"))], session)
    assert session.message.endswith("missing.wav\u00a0: fichier introuvable")
    client.errors = [Message("Cannot open the audio output: {error}", error="{no} device")]
    session.transport.refresh()
    assert "Impossible d’ouvrir la sortie audio\u00a0: {no} device" in session.message


def test_a_message_crosses_processes():
    message = pickle.loads(pickle.dumps(Message("Cannot: {error}", error=ValueError("{0}"))))
    assert message == "Cannot: {0}"
    assert (message.template, message.arguments) == ("Cannot: {error}", {"error": "{0}"})


@pytest.mark.skipif(not CATALOGS.is_dir(), reason="needs the sources")
def test_the_catalogs(app):
    """tools/translate.py was run, and the translations have what the code replaces."""
    catalogs = sorted(CATALOGS.glob("*.ts"))
    assert catalogs
    for catalog in catalogs:
        translator = QTranslator()
        assert translator.load(catalog.stem, str(i18n.FOLDER)), catalog
        for context in ElementTree.parse(catalog).iter("context"):
            for message in context.iter("message"):
                source, translation = message.findtext("source"), message.findtext("translation")
                assert translation, source
                assert _holes(source) == _holes(translation), source
                assert translator.translate(context.findtext("name"), source,
                                            message.findtext("comment")) == translation


def _holes(text):
    return sorted(re.findall(r"%\d|\{\w*\}", text))
