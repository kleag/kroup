from PySide6.QtCore import QObject, Qt
from PySide6.QtTest import QTest

from gui_tools import load, wait_for


def test_shortcuts_are_shown_as_on_each_system(gui):
    window = gui[2]
    theme = window.findChild(QObject, "theme")
    save, start, cut = (window.findChild(QObject, name) for name in ("saveItem", "startItem", "cutItem"))
    theme.setProperty("mac", False)
    assert [item.property("side") for item in (save, start, cut)] == ["Ctrl+S", "Ctrl+Home", "Delete"]
    theme.setProperty("mac", True)
    assert [item.property("side") for item in (save, start, cut)] == ["⌘S", "⌘↖", "⌫"]


def test_the_delete_key_of_a_mac_cuts(gui, make_file):
    client, session, window = gui
    load(session.openFiles, [make_file("a.wav", 10)], session)
    for mac, left in (False, 10), (True, 8):
        window.findChild(QObject, "theme").setProperty("mac", mac)
        session.transport.select(2, 4)
        QTest.keyClick(window, Qt.Key.Key_Backspace)
        if mac:
            wait_for(lambda: session.transport.duration == left)
        QTest.qWait(50)
        assert session.transport.duration == left


def test_quit(gui):
    window = gui[2]
    QTest.keyClick(window, Qt.Key.Key_Q, Qt.KeyboardModifier.ControlModifier)
    wait_for(lambda: not window.isVisible())
