#!/usr/bin/env python3
"""
Image Optimisation Tool
========================
Recursively processes all images in the `resource/` folder and writes
optimised WebP versions to the `output/` folder, preserving the exact
directory structure.

Compression strategy (no Claude API required — 100% local):
  - PNG / BMP / GIF / TIFF  →  WebP lossless  (exact pixels, no data loss)
  - JPEG / JPG              →  WebP lossy at configurable quality (default 90)
                               "near-lossless" — visually indistinguishable
  - WebP (already WebP)     →  re-encoded at target quality (re-optimises)

Output filenames keep the original name but swap the extension to .webp.

Usage:
    python app.py                         # default settings
    python app.py --quality 85            # JPEG→WebP quality (1–100)
    python app.py --max-width 1600        # resize if wider than N px
    python app.py --max-height 1200       # resize if taller than N px
    python app.py --resource my_imgs      # custom input folder name
    python app.py --output my_out         # custom output folder name
    python app.py --keep-original-ext     # keep .jpg/.png extension (embed WebP data)
    python app.py --dry-run               # preview only, write nothing

Requires:  pip install Pillow
"""

import argparse
import os
import sys
import time
from pathlib import Path

# ── Dependency check ───────────────────────────────────────────────────────────
try:
    from PIL import Image, UnidentifiedImageError
except ImportError:
    print("ERROR: Pillow is not installed.")
    print("       Run:  pip install Pillow")
    sys.exit(1)

# ── Constants ──────────────────────────────────────────────────────────────────
LOSSLESS_SOURCE_EXTS = {".png", ".bmp", ".gif", ".tiff", ".tif"}
LOSSY_SOURCE_EXTS    = {".jpg", ".jpeg", ".webp"}
ALL_SUPPORTED_EXTS   = LOSSLESS_SOURCE_EXTS | LOSSY_SOURCE_EXTS

COLOUR_GREEN  = "\033[92m"
COLOUR_YELLOW = "\033[93m"
COLOUR_RED    = "\033[91m"
COLOUR_CYAN   = "\033[96m"
COLOUR_BOLD   = "\033[1m"
COLOUR_RESET  = "\033[0m"


# ── Helpers ────────────────────────────────────────────────────────────────────
def human_size(n_bytes: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n_bytes < 1024:
            return f"{n_bytes:.1f} {unit}"
        n_bytes /= 1024
    return f"{n_bytes:.1f} TB"


def resize_if_needed(img: Image.Image, max_w: int | None, max_h: int | None) -> Image.Image:
    """Down-scale image proportionally if either dimension exceeds the limit."""
    w, h = img.size
    if (max_w and w > max_w) or (max_h and h > max_h):
        img.thumbnail(
            (max_w or w, max_h or h),
            Image.LANCZOS,
        )
    return img


def convert_image(
    src_path: Path,
    dst_path: Path,
    quality: int,
    max_w: int | None,
    max_h: int | None,
    dry_run: bool,
) -> tuple[int, int, bool]:
    """
    Convert a single image.
    Returns (original_bytes, new_bytes, success).
    """
    original_bytes = src_path.stat().st_size

    try:
        with Image.open(src_path) as img:
            # Preserve metadata where possible
            img.load()

            # Resize if requested
            img = resize_if_needed(img, max_w, max_h)

            # Determine lossless vs lossy
            ext = src_path.suffix.lower()
            is_lossless_source = ext in LOSSLESS_SOURCE_EXTS

            if dry_run:
                return original_bytes, 0, True

            dst_path.parent.mkdir(parents=True, exist_ok=True)

            if is_lossless_source:
                # Preserve transparency (RGBA) for lossless WebP
                if img.mode not in ("RGBA", "RGB", "L", "LA"):
                    img = img.convert("RGBA" if img.has_transparency else "RGB")

                img.save(
                    dst_path,
                    format="WEBP",
                    lossless=True,
                    quality=100,   # ignored for lossless but set for clarity
                    method=6,      # slowest / best compression (0–6)
                )
            else:
                # Lossy WebP — drop alpha only if source is JPEG (no alpha possible)
                if img.mode == "RGBA":
                    img = img.convert("RGB")
                elif img.mode not in ("RGB", "L", "LA", "RGBA"):
                    img = img.convert("RGB")

                img.save(
                    dst_path,
                    format="WEBP",
                    lossless=False,
                    quality=quality,
                    method=6,
                )

        new_bytes = dst_path.stat().st_size
        return original_bytes, new_bytes, True

    except UnidentifiedImageError:
        print(f"  {COLOUR_YELLOW}SKIP{COLOUR_RESET}  Not a recognised image: {src_path.name}")
        return original_bytes, 0, False
    except Exception as exc:
        print(f"  {COLOUR_RED}ERROR{COLOUR_RESET} {src_path.name}: {exc}")
        return original_bytes, 0, False


# ── Main ───────────────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(
        description="Batch-convert images in resource/ → output/ as optimised WebP."
    )
    parser.add_argument(
        "--resource", default="resource",
        help="Input folder (default: resource)"
    )
    parser.add_argument(
        "--output", default="output",
        help="Output folder (default: output)"
    )
    parser.add_argument(
        "--quality", type=int, default=90, metavar="1-100",
        help="Lossy WebP quality for JPEG sources (default: 90)"
    )
    parser.add_argument(
        "--max-width", type=int, default=None, metavar="PX",
        help="Resize down if image is wider than PX (default: no limit)"
    )
    parser.add_argument(
        "--max-height", type=int, default=None, metavar="PX",
        help="Resize down if image is taller than PX (default: no limit)"
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Scan and preview without writing any files"
    )
    args = parser.parse_args()

    # Resolve paths relative to app.py location
    base_dir    = Path(__file__).parent
    resource_dir = base_dir / args.resource
    output_dir   = base_dir / args.output

    # ── Sanity checks ──────────────────────────────────────────────────────────
    if not resource_dir.exists():
        print(f"{COLOUR_RED}ERROR:{COLOUR_RESET} resource folder not found: {resource_dir}")
        print(f"       Create a folder called '{args.resource}/' next to app.py and drop your images in.")
        sys.exit(1)

    if not 1 <= args.quality <= 100:
        print(f"{COLOUR_RED}ERROR:{COLOUR_RESET} --quality must be between 1 and 100.")
        sys.exit(1)

    # ── Discover images ────────────────────────────────────────────────────────
    all_images = sorted(
        p for p in resource_dir.rglob("*")
        if p.is_file() and p.suffix.lower() in ALL_SUPPORTED_EXTS
    )

    if not all_images:
        print(f"{COLOUR_YELLOW}No supported images found in {resource_dir}{COLOUR_RESET}")
        print(f"Supported: {', '.join(sorted(ALL_SUPPORTED_EXTS))}")
        sys.exit(0)

    # ── Print header ───────────────────────────────────────────────────────────
    print()
    print(f"{COLOUR_BOLD}{'=' * 60}{COLOUR_RESET}")
    print(f"{COLOUR_BOLD}  Image Optimisation Tool{COLOUR_RESET}")
    print(f"{'=' * 60}")
    print(f"  Input  : {resource_dir}")
    print(f"  Output : {output_dir}")
    print(f"  Images : {len(all_images)} found")
    print(f"  Quality: {args.quality} (lossy sources)  |  lossless (PNG/BMP/GIF/TIFF)")
    if args.max_width:  print(f"  Max W  : {args.max_width}px")
    if args.max_height: print(f"  Max H  : {args.max_height}px")
    if args.dry_run:    print(f"  {COLOUR_YELLOW}DRY RUN — no files will be written{COLOUR_RESET}")
    print(f"{'=' * 60}")
    print()

    # ── Process ────────────────────────────────────────────────────────────────
    total_original = 0
    total_new      = 0
    total_ok       = 0
    total_skip     = 0
    t_start        = time.time()

    for src_path in all_images:
        # Mirror directory structure under output/
        relative    = src_path.relative_to(resource_dir)
        dst_path    = output_dir / relative.with_suffix(".webp")

        orig_bytes, new_bytes, ok = convert_image(
            src_path, dst_path, args.quality, args.max_width, args.max_height, args.dry_run
        )

        if ok and not args.dry_run:
            saving_pct = (1 - new_bytes / orig_bytes) * 100 if orig_bytes > 0 else 0
            colour     = COLOUR_GREEN if saving_pct >= 0 else COLOUR_RED
            arrow      = "↓" if saving_pct >= 0 else "↑"
            lossless_tag = " [lossless]" if src_path.suffix.lower() in LOSSLESS_SOURCE_EXTS else f" [q{args.quality}]"
            print(
                f"  {colour}✓{COLOUR_RESET}  {relative}"
                f"\n      {human_size(orig_bytes)} → {human_size(new_bytes)}"
                f"  {colour}{arrow}{abs(saving_pct):.1f}%{COLOUR_RESET}{lossless_tag}"
            )
            total_original += orig_bytes
            total_new      += new_bytes
            total_ok       += 1
        elif ok and args.dry_run:
            print(f"  {COLOUR_CYAN}~{COLOUR_RESET}  {relative}  ({human_size(orig_bytes)})")
            total_original += orig_bytes
            total_ok       += 1
        else:
            total_skip += 1

    # ── Summary ────────────────────────────────────────────────────────────────
    elapsed = time.time() - t_start
    print()
    print(f"{'=' * 60}")
    print(f"{COLOUR_BOLD}  Summary{COLOUR_RESET}")
    print(f"{'=' * 60}")
    print(f"  Processed : {total_ok} image(s)")
    print(f"  Skipped   : {total_skip} file(s)")

    if not args.dry_run and total_ok > 0 and total_original > 0:
        total_saving_pct = (1 - total_new / total_original) * 100
        saved_bytes      = total_original - total_new
        colour           = COLOUR_GREEN if total_saving_pct >= 0 else COLOUR_RED
        print(f"  Before    : {human_size(total_original)}")
        print(f"  After     : {human_size(total_new)}")
        print(f"  Saved     : {colour}{human_size(saved_bytes)} ({total_saving_pct:.1f}%){COLOUR_RESET}")
    elif args.dry_run:
        print(f"  Total size: {human_size(total_original)}  (dry run — nothing written)")

    print(f"  Time      : {elapsed:.1f}s")
    print(f"{'=' * 60}")
    print()

    if not args.dry_run and total_ok > 0:
        print(f"{COLOUR_GREEN}Done! Optimised images saved to: {output_dir}{COLOUR_RESET}")
    print()


if __name__ == "__main__":
    main()
