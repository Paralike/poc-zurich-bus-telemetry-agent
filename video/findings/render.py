"""Render the findings clips to MP4 and join them into findings.mp4.

    python video/findings/render.py                      all clips, then findings.mp4
    python video/findings/render.py --clip 2             only clip 2 (no join)
    python video/findings/render.py --still 2 3.5 out.png   only save clip 2 at second 3.5 (repeatable)

Needs `pip install playwright`, an installed Edge or Chrome, and ffmpeg on the PATH.
"""
import argparse
import subprocess
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
URL = (HERE / "index.html").as_uri() + "?record"
FPS, WORKERS = 30, 3


def open_page(p, only=None):
    """Open the preview page. With `only`, load just that clip number, so an error in another clip cannot interfere."""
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
    if only:
        page.route("**/clips/*.js", lambda r: r.continue_() if f"/clips/{only}_" in r.request.url else r.abort())
    page.goto(URL)
    if errors:
        raise RuntimeError(errors[0])
    return browser, page


def render_clip(index):
    with sync_playwright() as p:
        browser, page = open_page(p, index + 1)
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


def join(files):
    with tempfile.TemporaryDirectory() as tmp:
        listing = Path(tmp) / "parts.txt"
        listing.write_text("".join(f"file '{(HERE / f).as_posix()}'\n" for f in files))
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(listing),
                        "-c", "copy", "-movflags", "+faststart", str(HERE / "findings.mp4")], check=True)
    print(HERE / "findings.mp4")


def main():
    args = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    args.add_argument("--still", nargs=3, action="append", metavar=("CLIP", "SECOND", "FILE"), help="only save single frames")
    args.add_argument("--clip", type=int, help="only render this clip")
    args = args.parse_args()
    if args.still:
        with sync_playwright() as p:
            for number in sorted({int(clip) for clip, _, _ in args.still}):
                browser, page = open_page(p, number)
                for clip, second, file in args.still:
                    if int(clip) == number:
                        page.evaluate("([i, t]) => renderClip(i, t)", [number - 1, float(second)])
                        page.screenshot(path=file)
                browser.close()
        return
    if args.clip:
        print(render_clip(args.clip - 1))
        return
    with sync_playwright() as p:
        browser, page = open_page(p)
        files = page.evaluate("CLIPS.map(c => c.file)")
        browser.close()
    with ProcessPoolExecutor(WORKERS) as pool:
        for line in pool.map(render_clip, range(len(files))):
            print(line)
    join(files)


if __name__ == "__main__":
    main()
