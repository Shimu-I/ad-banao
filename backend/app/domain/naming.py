"""Names that must differ from the ones already there."""


def numbered_name(name: str, number: int, limit: int) -> str:
    """The name itself for 1, else "Name (2)", cut so that the whole fits in `limit` characters."""
    if number == 1:
        return name[:limit]
    suffix = f" ({number})"
    return name[: limit - len(suffix)].rstrip() + suffix
