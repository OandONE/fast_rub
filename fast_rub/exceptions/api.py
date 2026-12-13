"""Bot API exceptions."""
class TokenInvalid(ValueError):
    """The supplied Bot API token is invalid."""
class PollInvalid(ValueError):
    """The supplied poll configuration or identifier is invalid."""
class ServerRubikaError(Exception):
    """Rubika returned an invalid or unusable Bot API response."""
class CreateSessionError(Exception):
    """A Bot API session could not be created."""
class InvalidID(ValueError):
    """A Rubika identifier has an invalid value."""
