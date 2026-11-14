"""The daily restart time: FLUX_RESTART_TIME (HH:MM, 24 hour, in the container's TZ)."""
import re
import time

_TIME = re.compile(r"^\s*([01]?\d|2[0-3]):([0-5]\d)\s*$")


def parse(text):
    """Minutes since midnight, or None for an empty or malformed value."""
    match = _TIME.match(text or "")
    return int(match.group(1)) * 60 + int(match.group(2)) if match else None


def seconds_until(target_minute, now=None):
    """Seconds from `now` (epoch, local time) until the next HH:MM; never 0, a full day at most."""
    now = time.time() if now is None else now
    local = time.localtime(now)
    since_midnight = local.tm_hour * 3600 + local.tm_min * 60 + local.tm_sec
    delta = target_minute * 60 - since_midnight
    if delta <= 0:
        delta += 86400
    return delta
