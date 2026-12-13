"""Exceptions raised by the dynamic form runtime."""
class FormRuntimeError(Exception):
    """Base exception raised by DataFormRunTime."""
class FormCancelled(FormRuntimeError):
    """Raised when the user cancels the form."""
class FormTimedOut(FormRuntimeError, TimeoutError):
    """Raised when the current field does not receive an answer in time."""
class FormClosed(FormRuntimeError, RuntimeError):
    """Raised when a form is closed while an ask() call is waiting."""
