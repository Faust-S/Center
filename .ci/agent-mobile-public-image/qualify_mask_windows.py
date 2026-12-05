"""Public SD15 Windows CPU mask experiment; no Agent or user data."""
import argparse
import json
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import time

import psutil
from PIL import Image, ImageChops
from qualify import MODEL_URL, MODEL_BYTES, MODEL_SHA, download_model, require
from qualify_edit_windows import CLI_SHA, source_image, edit_args, sampling, compare
from qualify_windows import sha, inspect_image
from qualify_release_windows import (download_release, extract_release, observe,
                                     ARCHIVE_NAME, ARCHIVE_BYTES, ARCHIVE_SHA, ENGINE_REV)

SELECTION = (128, 128, 384, 384)


def difference(a, b):
    r, g, bl = ImageChops.difference(a.convert('RGB'), b.convert('RGB')).split()
    return ImageChops.lighter(ImageChops.lighter(r, g), bl).point([0] + [255] * 255)


def changed_in(a, b, mask):
    return ImageChops.multiply(difference(a, b), mask).histogram()[255]


def analyze(source, baseline, native, mask_path, composite_path):
    with Image.open(source) as a, Image.open(baseline) as b, Image.open(native) as c, Image.open(mask_path) as m:
        a, b, c, m = a.convert('RGB'), b.convert('RGB'), c.convert('RGB'), m.convert('L')
        require(all(im.size == (512, 512) for im in (a, b, c, m)), 'MASK_FRAME')
        require(m.getbbox() == SELECTION and m.histogram()[255] == 256 * 256 and
                not any(m.histogram()[1:255]), 'MASK_GEOMETRY')
        outside = ImageChops.invert(m)
        baseline_inside = changed_in(a, b, m)
        native_inside = changed_in(a, c, m)
        native_vs_baseline_inside = changed_in(b, c, m)
        native_vs_baseline_outside = changed_in(b, c, outside)
        require(baseline_inside > 0 and native_inside > 0, 'NO_SELECTED_EDIT')
        require(native_vs_baseline_inside + native_vs_baseline_outside > 0, 'MASK_HAS_NO_OBSERVED_EFFECT')
        final = Image.composite(c, a, m)
        final.save(composite_path, format='PNG')
        with Image.open(composite_path) as saved:
            inside = changed_in(a, saved, m)
            outside_count = changed_in(a, saved, outside)
        require(inside == native_inside and outside_count == 0, 'COMPOSITE_PIXELS')
        return {'selectedPixels': m.histogram()[255], 'baselineChangedInside': baseline_inside,
                'nativeChangedInside': native_inside, 'nativeChangedOutside': changed_in(a, c, outside),
                'nativeVsBaselineInside': native_vs_baseline_inside,
                'nativeVsBaselineOutside': native_vs_baseline_outside,
                'compositedChangedInside': inside, 'compositedChangedOutside': outside_count}


def execute(args, root, target, tag):
    log = root / (tag + '.log')
    started = time.monotonic()
    peak = 0
    with log.open('wb') as stream, subprocess.Popen(args, cwd=root, stdin=subprocess.DEVNULL,
            stdout=stream, stderr=subprocess.STDOUT) as child:
        try:
            process = psutil.Process(child.pid)
            while child.poll() is None:
                try:
                    memory = process.memory_info()
                    peak = max(peak, memory.rss, getattr(memory, 'peak_wset', 0))
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass
                require(time.monotonic() - started < 1800, 'EDIT_TIMEOUT')
                time.sleep(.1)
            require(child.returncode == 0, 'EDIT_EXIT_' + str(child.returncode))
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()
            stream.flush()
            print(log.read_text(encoding='utf-8', errors='replace')[-12000:], flush=True)
    duration = round((time.monotonic() - started) * 1000)
    observed = sampling(log.read_text(encoding='utf-8', errors='replace'), 'SD15')
    require(observed['observedSteps'] == 7, 'MASK_SAMPLING_STEPS')
    require(peak > 0, 'MEMORY_NOT_OBSERVED')
    return {**inspect_image(target), **observed, 'durationMs': duration, 'observedPeakWorkingSetBytes': peak}


def qualify(result):
    require(sys.platform == 'win32' and platform.machine().lower() in ('amd64', 'x86_64'), 'WINDOWS_X64')
    result.mkdir(parents=True, exist_ok=False)
    receipt = {'engineRevision': ENGINE_REV, 'archiveSha256': ARCHIVE_SHA, 'archiveBytes': ARCHIVE_BYTES,
               'scope': 'PUBLIC_ORIGINAL_SD15_MASK_CPU', 'nativeMask': 'NOT_RUN', 'pixelComposition': 'NOT_RUN',
               'semanticQuality': 'NOT_RUN', 'installedAgent': 'NOT_RUN', 'GPU': 'NOT_RUN'}
    try:
        with tempfile.TemporaryDirectory(prefix='public-mask-') as folder:
            root = Path(folder)
            archive = root / ARCHIVE_NAME
            download_release(archive)
            exe, files = extract_release(archive, root / 'release')
            require(sha(exe) == CLI_SHA, 'CLI_IDENTITY')
            version, devices = observe(exe)
            receipt.update(cliSha256=sha(exe), version=version, devices=devices)
            source = result / 'source.png'
            receipt['source'] = source_image(source)
            mask = result / 'mask.png'
            selected = Image.new('L', (512, 512), 0)
            selected.paste(255, SELECTION)
            selected.save(mask, format='PNG')
            mask_digest = sha(mask)
            model = root / 'sd15.gguf'
            download_model(model, MODEL_URL, MODEL_BYTES, MODEL_SHA)
            require(sha(model) == MODEL_SHA, 'WEIGHT_IDENTITY')
            receipt.update(modelSha256=MODEL_SHA, maskSha256=mask_digest, selection=list(SELECTION))
            prompt = root / 'prompt.txt'
            prompt.write_text('A detailed photograph of a cat with amber eyes', encoding='utf-8')
            baseline = result / 'baseline.png'
            native = result / 'native-mask.png'
            composite = result / 'composite.png'
            args = edit_args(exe, {'model': model}, 'SD15', source, prompt, baseline)
            receipt['baseline'] = execute(args, root, baseline, 'baseline')
            args = edit_args(exe, {'model': model}, 'SD15', source, prompt, native) + ['--mask', str(mask)]
            receipt['masked'] = execute(args, root, native, 'masked')
            require(sha(source) == receipt['source']['preparedSha256'] and sha(mask) == mask_digest and
                    sha(model) == MODEL_SHA, 'INPUT_CHANGED')
            receipt['comparison'] = analyze(source, baseline, native, mask, composite)
            receipt.update(nativeMask='PASS', pixelComposition='PASS', compositeSha256=sha(composite))
            print(json.dumps(receipt), flush=True)
    except Exception as exc:
        receipt['failure'] = type(exc).__name__ + ': ' + str(exc)
        raise
    finally:
        (result / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--result', required=True, type=Path)
    qualify(parser.parse_args().result.resolve())
