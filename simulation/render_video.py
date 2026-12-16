"""Render simulation/index.html to an MP4, frame by frame, so the result never drops frames.

    python simulation/render_video.py [--still 12.5 out.png]

Needs `pip install playwright`, an installed Edge or Chrome, and ffmpeg on the PATH.
"""
import argparse
import math
import subprocess
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
URL = (HERE / "index.html").as_uri() + "?record"
OUT = HERE / "monitoring_simulation.mp4"
FPS, WORKERS = 30, 6


def open_page(p):
    for channel in ("msedge", "chrome", None):
        try:
            browser = p.chromium.launch(channel=channel)
            break
        except Exception:
            if channel is None:
                raise
    page = browser.new_page(viewport=dict(width=1920, height=1080))
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(URL)
    if errors:
        raise RuntimeError(errors[0])
    return browser, page


def render_part(job):
    """Encode frames [first, last) as one video segment."""
    path, first, last = job
    ffmpeg = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "mjpeg", "-i", "-",
         "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p",
         "-vf", "scale=in_range=full:out_range=tv", str(path)], stdin=subprocess.PIPE)
    with sync_playwright() as p:
        browser, page = open_page(p)
        for n in range(first, last):
            page.evaluate("v => render(v)", n / FPS)
            ffmpeg.stdin.write(page.screenshot(type="jpeg", quality=96))
        browser.close()
    ffmpeg.stdin.close()
    if ffmpeg.wait():
        raise RuntimeError("ffmpeg failed")
    return path


def main():
    args = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    args.add_argument("--still", nargs=2, action="append", metavar=("SECOND", "FILE"), help="only save single frames")
    args = args.parse_args()
    with sync_playwright() as p:
        browser, page = open_page(p)
        total = page.evaluate("TOTAL")
        for second, file in args.still or []:
            page.evaluate("v => render(v)", float(second))
            page.screenshot(path=file)
        browser.close()
    if args.still:
        return
    frames = math.ceil(total * FPS)
    with tempfile.TemporaryDirectory() as tmp:
        cuts = [frames * i // WORKERS for i in range(WORKERS + 1)]
        jobs = [(Path(tmp) / f"part{i}.mp4", cuts[i], cuts[i + 1]) for i in range(WORKERS)]
        with ProcessPoolExecutor(WORKERS) as pool:
            parts = list(pool.map(render_part, jobs))
        listing = Path(tmp) / "parts.txt"
        listing.write_text("".join(f"file '{x.as_posix()}'\n" for x in parts))
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(listing),
                        "-c", "copy", "-movflags", "+faststart", str(OUT)], check=True)
    print(f"{OUT} ({total:.0f} s, {OUT.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
