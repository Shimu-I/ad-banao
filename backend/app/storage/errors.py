"""What a storage backend raises when it cannot be used at all."""


class StorageUnavailableError(Exception):
    """The place where files are kept does not answer or refuses this app."""
