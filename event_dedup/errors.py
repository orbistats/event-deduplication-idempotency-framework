"""Exception hierarchy. The class of a failure decides what happens next."""


class DedupError(Exception):
    """Base class for framework errors."""


class TransientError(DedupError):
    """Worth retrying: timeout, lock, temporary dependency failure."""


class PermanentError(DedupError):
    """Retrying cannot help: invalid payload, impossible state transition."""


class ConflictError(DedupError):
    """The same event key arrived with different content."""


class InFlightError(TransientError):
    """Another worker currently holds the lease for this key."""


class LeaseLostError(TransientError):
    """This worker's lease was taken over; its work must not be committed."""
