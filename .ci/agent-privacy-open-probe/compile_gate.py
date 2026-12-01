"""Bounded Rust compiler coordinates; never publish raw build messages."""
import re

FILES = {
    'examples/privacy_webview_open_probe.rs': 'PROBE',
    'src/browser_environment_args.rs': 'BROWSER_ARGS',
    'src/browser_native_open_diagnostic.rs': 'NATIVE_DIAGNOSTIC',
}
LOCATION = re.compile(r'^\s*-->\s+([^\r\n]+):([0-9]{1,6}):([0-9]{1,4})\s*$')


def compile_locations(log):
    found = set()
    for line in log.splitlines():
        match = LOCATION.fullmatch(line)
        if not match:
            continue
        label = FILES.get(match[1].replace(chr(92), '/'))
        row, col = int(match[2]), int(match[3])
        if label and 1 <= row <= 100000 and 1 <= col <= 4096:
            found.add((label, row, col))
    return sorted(found)[:12]
