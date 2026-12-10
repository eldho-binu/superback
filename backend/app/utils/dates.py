from datetime import datetime


def now_local() -> datetime:
    """Return current local naive datetime for consistent local store timestamps."""
    return datetime.now().replace(microsecond=0)


def format_dt(dt: datetime | None) -> str | None:
    """Return ISO-formatted datetime string."""
    return dt.isoformat() if dt else None
