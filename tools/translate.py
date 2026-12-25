"""Update the translations of the interface, in src/kroup/translations/, from the code:

    .venv/bin/python tools/translate.py [LANGUAGE]

LANGUAGE, such as "de" or "pt_BR", starts a new translation. Then translate the unfinished
texts of the .ts file, with `pyside6-linguist` or a text editor, and run this again: it also
makes the .qm file, the one Kroup reads. It fails while a text is not translated.
"""

import subprocess
import sys
import xml.etree.ElementTree as ElementTree
from pathlib import Path

SOURCES = Path(__file__).parents[1] / "src/kroup"
TRANSLATIONS = SOURCES / "translations"


def run(tool, *arguments):
    subprocess.run([Path(sys.executable).with_name(f"pyside6-{tool}"), *map(str, arguments)], check=True)


def unfinished(file):
    """The texts that are not translated."""
    return [message.findtext("source") for message in ElementTree.parse(file).iter("message")
            if message.find("translation").get("type") == "unfinished"]


def main():
    code = sorted([*SOURCES.rglob("*.py"), *SOURCES.rglob("*.qml")])
    files = {*TRANSLATIONS.glob("kroup_*.ts"),
             *(TRANSLATIONS / f"kroup_{language}.ts" for language in sys.argv[1:])}
    missing = 0
    for file in sorted(files):
        run("lupdate", *code, "-locations", "none", "-no-obsolete", "-source-language", "en",
            "-target-language", file.stem.removeprefix("kroup_"), "-ts", file)
        run("lrelease", file, "-qm", file.with_suffix(".qm"))
        texts = unfinished(file)
        missing += len(texts)
        for text in texts:
            print(f"{file.name}: not translated: {text}", file=sys.stderr)
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
