"""Messages for the user, which the interface translates: nothing here depends on Qt."""


def QT_TRANSLATE_NOOP(context, text):
    """Mark a text to translate later. tools/translate.py knows it by this name, that of Qt."""
    return text


class Message(str):
    """A message in English, which remembers how it was made, even sent to another process."""

    def __new__(cls, template, **arguments):
        arguments = {name: str(value) for name, value in arguments.items()}
        message = super().__new__(cls, template.format(**arguments))
        message.template, message.arguments = template, arguments
        return message

    def __getnewargs_ex__(self):
        return (self.template,), self.arguments
