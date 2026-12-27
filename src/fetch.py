"""Cache only the small daily CSV archives, serial by default."""

import argparse
import hashlib
import csv
from functools import cache
import shutil
import subprocess
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw"
START, END = "2026-08-03", "2026-12-20"


def dates(start=START, end=END):
    first, last = map(date.fromisoformat, (start, end))
    if first > last:
        raise ValueError("start exceeds end")
    return [
        (first + timedelta(days=i)).isoformat() for i in range((last - first).days + 1)
    ]


def archive(day):
    return RAW / f"subwaydatanyc_{day}_csv.tar.xz"


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


@cache
def manifest():
    with (ROOT / "data/baseline_audit.csv").open() as f:
        return {r["date"]: r["sha256"] for r in csv.DictReader(f)}


def verify(day, p):
    """Refuse stale, unexpected or corrupt data without overwriting a prior copy."""
    expected = manifest().get(day)
    if expected is None or digest(p) != expected:
        raise ValueError(f"Archive outside pinned study or SHA-256 mismatch: {day}")


def download(day):
    p = archive(day)
    if p.exists():
        verify(day, p)
        return True
    tmp = p.with_suffix(".part")
    url = f"https://subwaydata.nyc/data/{p.name}"
    for trial in range(3):
        try:
            if shutil.which("curl"):
                subprocess.run(
                    [
                        "curl",
                        "--silent",
                        "--show-error",
                        "--fail",
                        "--location",
                        "--max-time",
                        "75",
                        "--output",
                        str(tmp),
                        url,
                    ],
                    check=True,
                )
            else:
                with urllib.request.urlopen(url, timeout=75) as f, tmp.open("wb") as t:
                    shutil.copyfileobj(f, t)
            with tmp.open("rb") as f:
                if f.read(6) != b"\xfd7zXZ\x00":
                    raise ValueError("expected xz archive")
            verify(day, tmp)
            tmp.replace(p)
            print(day, p.stat().st_size, flush=True)
            return True
        except Exception as exc:
            tmp.unlink(missing_ok=True)
            print(day, exc, flush=True)
            time.sleep(3 * 2**trial)
    return False


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", default=START)
    parser.add_argument("--end", default=END)
    parser.add_argument("--workers", default=1, type=int, choices=range(1, 5))
    args = parser.parse_args()
    RAW.mkdir(parents=True, exist_ok=True)
    days = dates(args.start, args.end)
    with ThreadPoolExecutor(args.workers) as pool:
        failed = [d for d, ok in zip(days, pool.map(download, days)) if not ok]
    if failed:
        raise SystemExit(f"Missing {failed}. Retry to resume.")
