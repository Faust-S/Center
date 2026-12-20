"""Emit only an allowlisted subsystem from a current, app-scoped crash buffer."""
import re
import sys
from pathlib import Path

PACKAGE = "ru.iwxa.agent.mobile"
MARKER = "ANDROID_MAIN_CRASH_MODULE="
OWN = re.compile(r">>>\s+" + re.escape(PACKAGE) + r"(?:\:[a-zA-Z0-9_]+)?\s+<<<")
FRAME = re.compile(r"#00\s+pc\s+[0-9a-fA-F]+\s+(\S+)")
ALLOWED = {
    "libllama.so": "LLAMA",
    "libggml.so": "GGML",
    "libggml-base.so": "GGML",
    "libggml-cpu.so": "GGML",
    "libwhisper.so": "SPEECH",
    "libonnxruntime.so": "MEDIA_ENGINE",
    "libstable-diffusion.so": "MEDIA_ENGINE",
    "libmonochrome.so": "WEBVIEW",
    "libwebviewchromium.so": "WEBVIEW",
    "libart.so": "ANDROID_RUNTIME",
    "libc.so": "SYSTEM_LIBC",
}

def classify(buffer):
    active = False
    found = []
    for line in buffer.splitlines():
        if ">>>" in line and "<<<" in line:
            active = OWN.search(line) is not None
        elif active and (frame := FRAME.search(line)):
            found.append(ALLOWED.get(frame[1].rsplit("/", 1)[-1], "OTHER"))
            active = False
    if not found:
        return "NO_APP_FRAME"
    return found[0] if len(set(found)) == 1 else "MULTIPLE"

if __name__ == "__main__":
    print(MARKER + classify(Path(sys.argv[1]).read_text(errors="replace")))
