"""Bounded retry policy for public Gradle dependency resolution only."""
import re

RATE_LIMIT = re.compile(r"(?:status code|response code|HTTP(?: error)?)\s*[:=]?\s*429\b", re.IGNORECASE)
RESOLUTION = re.compile(r"Could not resolve|Could not GET|Could not HEAD|Could not download|Could not find com\.chaquo", re.IGNORECASE)
NON_TRANSIENT = re.compile(r"Checksum verification failed|Dependency verification failed|checksum mismatch|Could not compile|Could not find method|Could not get unknown property|cannot find symbol|Unresolved reference|SSLHandshakeException|PKIX path building failed|(?:status code|response code|HTTP(?: error)?)\s*[:=]?\s*(?:401|403|404)\b", re.IGNORECASE)


def retry_delay(output):
    """Return one conservative wait, or None; never switch repository/identity."""
    text = output.decode("utf-8", "replace")
    if not RATE_LIMIT.search(text) or not RESOLUTION.search(text) or NON_TRANSIENT.search(text):
        return None
    # Gradle usually reports the HTTP status without response headers.
    # If a header is visible, respect it; do not retry an unknown/date value
    # or a wait beyond the bounded CI allowance.
    headers = re.findall(r"(?im)\bRetry-After\s*:\s*([^\r\n]+)", text)
    delay = 180
    for value in headers:
        value = value.strip()
        if not re.fullmatch(r"[0-9]{1,6}", value):
            return None
        delay = max(delay, int(value))
    return delay if delay <= 300 else None


NATIVE_ADAPTER_READY = re.compile(rb"(?m)^LLAMA_ADAPTER_APPLIED=[a-f0-9]{64}\r?$")
NATIVE_NON_TRANSIENT = re.compile(rb"CMake Error|ninja: build stopped|fatal error:|undefined reference|LLAMA_SOURCE_PIN_MISMATCH|LLAMA_AAR_BUILT=|LLAMA_PREPARE_FAILED:\s*(?:git|worktree)\b|(?:^|\n)e: [^\r\n]+\.kt:\d+", re.IGNORECASE)


def native_input_retry_delay(output):
    """Only retry a confirmed Gradle limit after one successful adapter application.

    prepare-llama removes its temporary worktree on failure. Do not repeat a
    failed source fetch, adapter application, native compiler/linker failure,
    or a run which already produced an AAR receipt.
    """
    if len(NATIVE_ADAPTER_READY.findall(output)) != 1 or NATIVE_NON_TRANSIENT.search(output):
        return None
    return retry_delay(output)
