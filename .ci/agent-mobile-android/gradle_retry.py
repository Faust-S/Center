"""Bounded retry policy for public Gradle dependency resolution only."""
import re

RATE_LIMIT = re.compile(r"(?:status code|response code|HTTP(?: error)?)\s*[:=]?\s*429\b", re.IGNORECASE)
RESOLUTION = re.compile(r"Could not resolve|Could not GET|Could not HEAD|Could not download|Could not find com\.chaquo", re.IGNORECASE)
NON_TRANSIENT = re.compile(r"Checksum verification failed|Dependency verification failed|checksum mismatch|Could not compile|Could not find method|Could not get unknown property|cannot find symbol|Unresolved reference|SSLHandshakeException|PKIX path building failed|(?:status code|response code|HTTP(?: error)?)\s*[:=]?\s*(?:401|403|404)\b", re.IGNORECASE)
RETRY_DELAYS = (180, 600)
MAX_RETRY_AFTER = 600


def retry_delay(output, attempt=0):
    """Return a bounded cooldown for the failed attempt, never switch repository/identity."""
    if type(attempt) is not int or not 0 <= attempt < len(RETRY_DELAYS):
        return None
    text = output.decode("utf-8", "replace")
    if not RATE_LIMIT.search(text) or not RESOLUTION.search(text) or NON_TRANSIENT.search(text):
        return None
    # Respect a visible numeric Retry-After; reject an unsupported or excessive wait.
    headers = re.findall(r"(?im)\bRetry-After\s*:\s*([^\r\n]+)", text)
    delay = RETRY_DELAYS[attempt]
    for value in headers:
        value = value.strip()
        if not re.fullmatch(r"[0-9]{1,6}", value):
            return None
        delay = max(delay, int(value))
    return delay if delay <= MAX_RETRY_AFTER else None
