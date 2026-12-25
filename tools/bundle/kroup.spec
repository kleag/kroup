# Make an application that needs no Python, from the installed package:
#
#   pyinstaller tools/bundle/kroup.spec
#
# It is a folder, not a single file: it starts faster, and the LGPL libraries can be replaced.
import re
import shutil
import sys
import sysconfig
from importlib.metadata import distribution
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files

BUNDLED = ("kroup", "PySide6-Essentials", "shiboken6", "numpy", "onnxruntime", "sounddevice",
           "soundfile", "soxr", "cffi")
VERSION = distribution("kroup").version


def licenses():
    """A folder with the license files of what is bundled."""
    folder = Path(workpath) / "licenses"
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    for file in Path(SPECPATH).glob("*.txt"):
        shutil.copy(file, folder)
    places = Path(sysconfig.get_path("stdlib")), Path(sys.base_prefix)  # the latter on Windows
    python = next(place / "LICENSE.txt" for place in places if (place / "LICENSE.txt").exists())
    shutil.copy(python, folder / "Python-LICENSE.txt")
    for name in BUNDLED:
        for file in distribution(name).files:
            if re.search("licen[sc]e|copying|notice", file.name, re.IGNORECASE):
                parts = [part for part in file.parts if part not in ("..", "licenses")]
                shutil.copy(file.locate(), folder / "-".join([name, *parts[1:]]))
    versions = [f"{name} {distribution(name).version}" for name in BUNDLED]
    (folder / "versions.txt").write_text("\n".join([f"Python {sys.version}", *versions, ""]))
    return str(folder)


def allowed(files):
    """Without the parts of Qt that are under the GPL only. Kroup does not use them."""
    return [file for file in files if not re.search("virtualkeyboard|qtvkb|timeline", file[0], re.IGNORECASE)]


import kroup.__main__  # noqa: E402
from kroup.i18n import languages  # noqa: E402

analysis = Analysis([kroup.__main__.__file__],
                    datas=collect_data_files("kroup") + [(licenses(), "licenses")],
                    excludes=["tkinter"])
exe = EXE(PYZ(analysis.pure), analysis.scripts, exclude_binaries=True, name="Kroup", console=False)
folder = COLLECT(exe, allowed(analysis.binaries), allowed(analysis.datas), name="Kroup")
if sys.platform == "darwin":
    BUNDLE(folder, name="Kroup.app", bundle_identifier="io.github.kleag.kroup", version=VERSION,
           # The oldest one it was tested on: Qt asks for 14.4, but some of PySide is built for 26.
           info_plist={"LSMinimumSystemVersion": "15.0", "NSHighResolutionCapable": True,
                       # Otherwise the dialogs of macOS stay in English.
                       "CFBundleLocalizations": languages(),
                       "LSApplicationCategoryType": "public.app-category.music"})
