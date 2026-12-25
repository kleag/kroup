"""The language of the interface: that of the system, or English if there is no translation.

The translations are in translations/, made by tools/translate.py.
"""

from pathlib import Path

from PySide6.QtCore import QCoreApplication, QLibraryInfo, QLocale, QTranslator

from kroup.audio.messages import Message

translate = QCoreApplication.translate

FOLDER = Path(__file__).parent / "translations"
SOURCE = "en"  # the language of the texts in the code


def languages():
    """The codes of the known languages, such as "fr"."""
    return sorted([SOURCE, *(file.stem.removeprefix("kroup_") for file in FOLDER.glob("kroup_*.qm"))])


def choose_language(wanted):
    """The first known language among these, such as "fr-CA", by order of preference."""
    known = languages()
    for name in wanted:
        parts = name.replace("-", "_").split("_")
        for code in (parts[0] + "_" + parts[-1], parts[0]):  # "pt_BR", then "pt"
            if code in known:
                return code
    return SOURCE


def install(app, language=None):
    """Translate what is made from now on. Returns the translators, which the application keeps."""
    language = language or choose_language(QLocale.system().uiLanguages())
    if language == SOURCE:
        return []
    of_qt = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
    translators = []
    for name, folder in (("qtbase", of_qt), ("qtdeclarative", of_qt), ("kroup", str(FOLDER))):
        translator = QTranslator(app)
        if translator.load(f"{name}_{language}", folder):  # Qt may not know this language
            app.installTranslator(translator)
            translators.append(translator)
    return translators


def translated(message):
    """A message of the audio package, in the language of the interface."""
    if not isinstance(message, Message):
        return str(message)
    return translate("audio", message.template).format(**message.arguments)
