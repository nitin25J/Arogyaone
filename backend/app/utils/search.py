"""Safe SQL LIKE escaping and pipe-delimited specialty helpers."""


def escape_like(value: str) -> str:
    """Escape SQL LIKE/ILIKE wildcard characters (%, _, \\) in user queries."""
    return (
        value.strip()
        .replace("\\", "\\\\")
        .replace("%", "\\%")
        .replace("_", "\\_")
    )


def parse_pipe_codes(raw: str | None) -> list[str]:
    """Split a pipe-delimited specialty string into an ordered list of codes."""
    if not raw:
        return []
    return [part.strip() for part in raw.split("|") if part.strip()]
