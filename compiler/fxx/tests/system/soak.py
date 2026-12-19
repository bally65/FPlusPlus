#!/usr/bin/env python3
"""Measure one continuous process and record the exact test configuration."""
import argparse
import csv
import hashlib
import statistics
import subprocess as sp
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
SOURCE = Path(__file__).with_suffix('.fplus')


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('target', type=Path, help='new directory for RSS readings and result')
    parser.add_argument('seconds', type=int, default=3600, nargs='?')
    parser.add_argument('--mode', choices=('cpu', 'llvm'), default='cpu')
    parser.add_argument('--idle-ms', type=int, default=40,
                        help='pause between bursts of 128 checked jobs (1–1000 ms)')
    opt = parser.parse_args()
    if not 1 <= opt.seconds <= 86400:
        parser.error('duration must be 1–86400 seconds')
    if not 1 <= opt.idle_ms <= 1000:
        parser.error('idle-ms must be 1–1000')
    template = SOURCE.read_bytes()
    pause = b'assert t.delay(40).ok'
    if template.count(pause) != 1:
        raise RuntimeError('the pause in the workload has changed')
    workload = template.replace(pause, f'assert t.delay({opt.idle_ms}).ok'.encode('ascii'))
    opt.target.mkdir()
    with tempfile.TemporaryDirectory() as temp:
        exe = Path(temp) / 'soak'
        source = Path(temp) / SOURCE.name
        source.write_bytes(workload)
        sp.run([ROOT / 'fpp', 'build', source, '--system', '--' + opt.mode, '-o', exe],
               check=True)
        with (opt.target / 'rss.csv').open('x') as log:
            writer = csv.writer(log, lineterminator='\n')
            writer.writerow(['seconds', 'rss_kib', 'cpu_pct'])
            start = time.monotonic()
            process = sp.Popen([exe, str(opt.seconds)], stdout=sp.PIPE, stderr=sp.PIPE, text=True)
            print('started', process.pid, 'duration', opt.seconds, 'mode', opt.mode, flush=True)
            try:
                while process.poll() is None:
                    elapsed = time.monotonic() - start
                    if elapsed > opt.seconds + 90:
                        raise TimeoutError('unexpected soak duration')
                    reading = sp.run(['ps', '-p', str(process.pid), '-o', 'rss=,pcpu='],
                                     text=True, capture_output=True, timeout=5)
                    values = reading.stdout.strip().split()
                    if reading.returncode == 0 and len(values) == 2:
                        writer.writerow([round(elapsed, 3), *values])
                        log.flush()
                    try:
                        process.wait(timeout=5)
                    except sp.TimeoutExpired:
                        continue
                out, err = process.communicate(timeout=3)
                if process.returncode or not out.strip().startswith('soak-pass '):
                    raise RuntimeError((process.returncode, out, err))
                tag, jobs, allocated, reused, peak, elapsed = out.split()
                if (tag != 'soak-pass' or int(jobs) < 128 or int(jobs) % 128 != 0
                        or int(jobs) != int(allocated) + int(reused)
                        or min(int(allocated), int(peak)) <= 0 or int(reused) < 0
                        or int(elapsed) < opt.seconds * 10**9):
                    raise RuntimeError(f'invalid workload counters {out!r}')
            finally:
                if process.poll() is None:
                    process.terminate()
                    process.wait(timeout=10)

    with (opt.target / 'rss.csv').open() as stream:
        samples = list(csv.DictReader(stream))
    rss = [int(x['rss_kib']) for x in samples if int(x['rss_kib']) > 0 and float(x['seconds']) >= 1]
    report = (out.strip() + '\n'
              f'mode={opt.mode} seconds={opt.seconds} idle_ms={opt.idle_ms} burst=128 workers=4\n'
              f'workload_sha256={hashlib.sha256(workload).hexdigest()}\n')
    if rss:
        w = min(12, max(1, len(rss) // 4))
        report += (f'RSS KiB min {min(rss)}, max {max(rss)}, medians of first/last {w} samples '
                   f'{statistics.median(rss[:w])}/{statistics.median(rss[-w:])}\n')
    (opt.target / 'summary.log').write_text(report)
    print(report, end='')


if __name__ == '__main__':
    run()
