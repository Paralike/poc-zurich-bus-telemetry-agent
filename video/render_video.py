"""Render the three clips in video/index.html to MP4, frame by frame, so the result never drops frames.

    python video/render_video.py                         all three clips
    python video/render_video.py --still 1 5.5 out.png   only save clip 1 at second 5.5

Needs `pip install playwright`, an installed Edge or Chrome, and ffmpeg on the PATH.
"""
import argparse
import subprocess
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
URL = (HERE / "index.html").as_uri() + "?record"
FPS, WORKERS = 30, 3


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


def render_clip(index):
    with sync_playwright() as p:
        browser, page = open_page(p)
        clip = page.evaluate("i => ({file: CLIPS[i].file, dur: CLIPS[i].dur})", index)
        out = HERE / clip["file"]
        ffmpeg = subprocess.Popen(
            ["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "png", "-i", "-",
             "-vf", "scale=out_range=tv:out_color_matrix=bt709:flags=accurate_rnd+full_chroma_int",
             "-c:v", "libx264", "-preset", "slow", "-crf", "16", "-pix_fmt", "yuv420p",
             "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
             "-movflags", "+faststart", str(out)], stdin=subprocess.PIPE)
        for n in range(round(clip["dur"] * FPS)):
            page.evaluate("([i, t]) => renderClip(i, t)", [index, n / FPS])
            ffmpeg.stdin.write(page.screenshot(type="png"))
        browser.close()
    ffmpeg.stdin.close()
    if ffmpeg.wait():
        raise RuntimeError("ffmpeg failed")
    return f"{out} ({clip['dur']} s, {out.stat().st_size / 1e6:.1f} MB)"


def main():
    args = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    args.add_argument("--still", nargs=3, action="append", metavar=("CLIP", "SECOND", "FILE"), help="only save single frames")
    args = args.parse_args()
    if args.still:
        with sync_playwright() as p:
            browser, page = open_page(p)
            for clip, second, file in args.still:
                page.evaluate("([i, t]) => renderClip(i, t)", [int(clip) - 1, float(second)])
                page.screenshot(path=file)
            browser.close()
        return
    with ProcessPoolExecutor(WORKERS) as pool:
        for line in pool.map(render_clip, range(3)):
            print(line)


if __name__ == "__main__":
    main()
