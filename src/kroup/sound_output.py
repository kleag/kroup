"""The choice of the audio output, for the interface."""

from PySide6.QtCore import Property, QObject, Signal, Slot


class SoundOutput(QObject):
    changed = Signal()

    def __init__(self, client, settings, parent=None):
        super().__init__(parent)
        self._client = client
        self._settings = settings
        self._outputs = []  # (identifier, name)
        client.set_output(settings.output)

    @Slot()
    def refresh(self):
        """Look for the outputs. The answer comes later."""
        self._client.ask_outputs()

    def set_outputs(self, outputs):
        if outputs != self._outputs:
            self._outputs = outputs
            self.changed.emit()

    @Property(list, notify=changed)
    def outputs(self):
        """Those to choose from, the chosen one included even if it is not connected."""
        found = [{"key": key, "name": name, "connected": True} for key, name in self._outputs]
        chosen = self._settings.output
        if chosen and chosen not in dict(self._outputs):
            found.append({"key": chosen, "name": self._settings.output_name, "connected": False})
        return found

    @Property(str, notify=changed)
    def chosen(self):
        """The identifier of the chosen output, empty for that of the system."""
        return self._settings.output

    @Property(str, notify=changed)
    def name(self):
        """Its name, empty for that of the system."""
        return dict(self._outputs).get(self._settings.output, self._settings.output_name)

    @Slot(str)
    def choose(self, key):
        if key != self._settings.output:
            self._settings.set_output(key, dict(self._outputs).get(key, ""))
            self._client.set_output(key)
            self.changed.emit()
