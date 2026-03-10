from datetime import datetime, timezone, timedelta

SHANGHAI_TZ = timezone(timedelta(hours=8))

def to_beijing_time(dt: datetime | None) -> datetime | None:
    """
    Ensure datetime is in Beijing time (East Eight District).
    If naive, assume it's already Beijing time and add timezone.
    If aware, convert to Beijing time.
    """
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=SHANGHAI_TZ)
    return dt.astimezone(SHANGHAI_TZ)
