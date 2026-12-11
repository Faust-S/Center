"""Build-only MSDelta mode selection. No change to installed decoder or format.

Each alternative uses the same Windows API, source and target bytes, CRC
and bounded block layout. Admit only strictly smaller exact round trips.
"""
import argparse
from pathlib import Path
import sys
import unittest

# Windows SDK msdelta.h: RAW, RAW|AMD64, E8. No legacy PA19 or size overrides.
RAW = 0x01
AMD64 = 0x08
E8 = 0x01


class CreateMode:
    """Forward the existing creator's ABI and allocation/free unchanged."""
    def __init__(self, library, file_type, set_flags, reset_flags):
        self.library = library
        self.mode = (file_type, set_flags, reset_flags)

    def CreateDeltaB(self, file_type, set_flags, reset_flags, *args):
        if (file_type, set_flags, reset_flags) != (RAW, 0, 0):
            raise ValueError("DELTA_OPTIMIZER_BASELINE_CHANGED")
        return self.library.CreateDeltaB(*self.mode, *args)

    def __getattr__(self, name):
        return getattr(self.library, name)


def select(library, source, target, create, apply, *, report=lambda *_: None):
    baseline = create(library, source, target)
    if apply(library, source, baseline) != target:
        raise ValueError("DELTA_OPTIMIZER_BASELINE_MISMATCH")
    best = baseline
    # Avoid wasting CPU on trivial deltas, while preserving the original
    # small ABI-control case. AMD64 is tried only on the leading PE block.
    if len(baseline) > 4096:
        modes = [(RAW, E8, 0), (RAW, 0, E8)]
        if source.startswith(b"MZ") and target.startswith(b"MZ"):
            modes.extend([(RAW | AMD64, 0, 0),
                          (RAW | AMD64, E8, 0)])
        for mode in modes:
            try:
                candidate = create(CreateMode(library, *mode), source, target)
                if len(candidate) >= len(best):
                    continue
                if apply(library, source, candidate) != target:
                    report("REJECTED", mode, len(candidate))
                    continue
            except (OSError, ValueError):
                # Unsupported native mode or rejected bounded output.
                # The verified original remains available; never relax gates.
                report("REJECTED", mode, 0)
                continue
            best = candidate
            report("ADMITTED", mode, len(best))
    return best, len(baseline)


class Tests(unittest.TestCase):
    def test_select_only_exact_smaller(self):
        base = object()
        old, new = b"MZ old", b"MZ new"
        payloads = {
            (RAW, E8, 0): b"a" * 3000,
            (RAW, 0, E8): b"b" * 2000,
            (RAW | AMD64, 0, 0): b"c" * 2500,
        }
        def create(lib, source, target):
            self.assertEqual((source, target), (old, new))
            if lib is base:
                return b"d" * 5000
            if lib.mode not in payloads:
                raise OSError("unsupported")
            return payloads[lib.mode]
        def apply(lib, source, delta):
            self.assertIs(lib, base)
            return b"wrong" if delta.startswith(b"b") else new
        self.assertEqual(select(base, old, new, create, apply),
                         (b"c" * 2500, 5000))

    def test_invalid_baseline_fails(self):
        with self.assertRaisesRegex(ValueError, "BASELINE_MISMATCH"):
            select(None, b"a", b"b", lambda *_: b"delta", lambda *_: b"bad")

    def test_small_uses_original(self):
        calls = []
        def create(lib, *_):
            calls.append(lib)
            return b"small"
        self.assertEqual(select(None, b"a", b"b", create, lambda *_: b"b"),
                         (b"small", 5))
        self.assertEqual(calls, [None])

    def test_forwards_native_call(self):
        class Native:
            def CreateDeltaB(self, *args):
                return args
        mode = CreateMode(Native(), RAW | AMD64, E8, 0)
        self.assertEqual(mode.CreateDeltaB(RAW, 0, 0, "a", "b"),
                         (RAW | AMD64, E8, 0, "a", "b"))
        with self.assertRaisesRegex(ValueError, "BASELINE_CHANGED"):
            mode.CreateDeltaB(RAW, E8, 0)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--agent", type=Path, required=True)
    p.add_argument("--candidate", type=Path, required=True)
    p.add_argument("--bundle", type=Path, required=True)
    args = p.parse_args()
    sys.path.insert(0, str(args.agent.resolve(strict=True)))
    from tools import measure_agent0610_powerpoint_delta as measurement
    # The exact original measurement retains all size, source, executable,
    # transport, SHA-256, manifest and ZIP admission gates.
    if measurement.MAX_DELTA != 4 * 1024 * 1024 or measurement.BLOCK != 16 * 1024 * 1024:
        raise ValueError("DELTA_OPTIMIZER_LIMIT_CHANGED")
    original_create = measurement.create
    total_before = total_after = blocks = 0

    def report(status, mode, size):
        # Fixed numerical data only; no private file paths or exception text.
        print("DELTA_OPTIMIZER_OPTION=%s:%d:%d:%d:%d" %
              (status, *mode, size), flush=True)

    def choose(library, source, target):
        nonlocal total_before, total_after, blocks
        best, before = select(library, source, target, original_create,
                              measurement.apply, report=report)
        # Do not count the original measurement's tiny ABI-control case.
        if len(target) > 4096:
            blocks += 1
            total_before += before
            total_after += len(best)
            print("DELTA_OPTIMIZER_BLOCK=%d:%d:%d" %
                  (blocks, before, len(best)), flush=True)
        return best

    measurement.create = choose
    try:
        measurement.measure(args.candidate, args.bundle, reviewed_edit=True)
    finally:
        measurement.create = original_create
        print("POWERPOINT_DELTA_BASELINE_BYTES=" + str(total_before), flush=True)
        print("POWERPOINT_DELTA_SELECTED_BYTES=" + str(total_after), flush=True)
        print("POWERPOINT_DELTA_SAVED_BYTES=" + str(total_before - total_after), flush=True)


if __name__ == "__main__":
    if sys.argv[1:] == ["--self-test"]:
        unittest.main(argv=[sys.argv[0]])
    else:
        main()
