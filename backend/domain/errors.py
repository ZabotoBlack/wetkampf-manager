class PendingRuleError(Exception):
    """A rule is not defined yet (open question). The software refuses to guess."""


class PermissionDenied(Exception):
    """The actor's role or scope does not allow this action."""


class InvalidState(Exception):
    """The action is not possible in the current state (e.g. a confirmed score is locked)."""


class RegistrationClosed(InvalidState):
    """Registration is not open (not opened yet, or past the deadline for clubs)."""
