#!/usr/bin/env python3
"""HWP/HWPX → PDF batch converter using LibreOffice headless."""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from dotenv import load_dotenv
from tqdm import tqdm

load_dotenv()


def find_libreoffice() -> str:
    custom = os.getenv("LIBREOFFICE_PATH", "").strip()
    if custom and Path(custom).is_file():
        return custom
    for cmd in ("libreoffice", "libreoffice7.6", "libreoffice7.5", "soffice"):
        path = shutil.which(cmd)
        if path:
            return path
    return ""


def find_files(inp: Path) -> list[Path]:
    if inp.is_file():
        return [inp]
    if inp.is_dir():
        return sorted(
            f for f in inp.rglob("*")
            if f.suffix.lower() in (".hwp", ".hwpx")
        )
    return []


def convert_one(
    src: Path,
    out_dir: Path,
    lo: str,
    timeout: int,
    profile_dir: str,
    dest_lock: threading.Lock,
) -> str | None:
    """Convert a single file to PDF. Returns error message or None on success."""
    with tempfile.TemporaryDirectory() as tmp:
        try:
            result = subprocess.run(
                [
                    lo,
                    "--headless",
                    "--norestore",
                    f"-env:UserInstallation=file://{profile_dir}",
                    "--convert-to", "pdf",
                    "--outdir", tmp,
                    str(src),
                ],
                capture_output=True,
                text=True,
                timeout=timeout,
            )
        except subprocess.TimeoutExpired:
            return f"timeout after {timeout}s"

        lo_output = (result.stdout.strip() + "\n" + result.stderr.strip()).strip()

        if result.returncode != 0:
            return lo_output or f"exited with code {result.returncode}"

        candidates = list(Path(tmp).glob("*.pdf"))
        if not candidates:
            return lo_output or "no PDF produced"

        # Lock covers the check-then-move so parallel workers never race on the same name.
        with dest_lock:
            dest = out_dir / (src.stem + ".pdf")
            counter = 2
            while dest.exists():
                dest = out_dir / f"{src.stem}_{counter}.pdf"
                counter += 1
            shutil.move(str(candidates[0]), dest)

        return None


def main() -> None:
    parser = argparse.ArgumentParser(
        description="HWP/HWPX → PDF batch converter (LibreOffice headless)"
    )
    parser.add_argument("input", help="Input file or directory")
    parser.add_argument(
        "-o", "--output",
        default=os.getenv("DEFAULT_OUTPUT", "output"),
        help="Output directory (default: ./output or $DEFAULT_OUTPUT)"
    )
    parser.add_argument(
        "--timeout", type=int,
        default=int(os.getenv("DEFAULT_TIMEOUT", "60")),
        help="Seconds per file (default: 60 or $DEFAULT_TIMEOUT)"
    )
    parser.add_argument(
        "--list", action="store_true", help="List matched files without converting"
    )
    parser.add_argument(
        "-j", "--jobs", type=int,
        default=int(os.getenv("DEFAULT_JOBS", "1")),
        help="Parallel workers (default: 1 or $DEFAULT_JOBS)"
    )
    args = parser.parse_args()

    inp = Path(args.input)
    files = find_files(inp)

    if not inp.exists():
        sys.exit(f"Input not found: {inp}")
    if not files:
        sys.exit("No .hwp / .hwpx files found.")

    if args.list:
        for f in files:
            print(f)
        print(f"\nTotal: {len(files)} file(s)")
        return

    lo = find_libreoffice()
    if not lo:
        sys.exit(
            "LibreOffice not found.\n"
            "Install with:  sudo apt install libreoffice"
        )

    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)

    errors: list[tuple[Path, str]] = []
    dest_lock = threading.Lock()

    # Each worker gets its own LO user profile to avoid lock conflicts.
    with tempfile.TemporaryDirectory() as profiles_root:
        def task(item: tuple[int, Path]) -> tuple[Path, str | None]:
            worker_id, src = item
            profile = str(Path(profiles_root) / f"worker_{worker_id % args.jobs}")
            return src, convert_one(src, out_dir, lo, args.timeout, profile, dest_lock)

        jobs = min(args.jobs, len(files))
        with ThreadPoolExecutor(max_workers=jobs) as pool:
            futures = {pool.submit(task, (i, f)): f for i, f in enumerate(files)}
            with tqdm(total=len(files), unit="file", desc="Converting") as bar:
                for fut in as_completed(futures):
                    src, err = fut.result()
                    if err:
                        errors.append((src, err))
                    bar.update(1)

    print(f"\nDone: {len(files) - len(errors)}/{len(files)} converted → {out_dir}/")

    if errors:
        print("\nFailed files:")
        for path, msg in errors:
            print(f"  {path.name}: {msg}")
        sys.exit(1)


if __name__ == "__main__":
    main()
