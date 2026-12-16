"""Build video/final_video.mp4: intro recording, six vertical infographics with the recorded voice, closing recording.

    python video/vertical/build.py                        everything
    python video/vertical/build.py --still 2 7.5 a.png    only save infographic 2 at second 7.5 of its voice recording
    python video/vertical/build.py --clips 2 5            re-render only these infographics, reuse the others

Needs `pip install playwright`, an installed Edge or Chrome, and ffmpeg on the PATH.
"""
import argparse
import json
import shutil
import subprocess
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
VIDEO, PARTS = HERE.parent, HERE / "parts"
FPS, WORKERS, RATE = 30, 4, 48000
# begin.mp4 also contains the closing take (0 to 10.3 s) and a black gap; the real introduction starts at frame 477.
DEMO, SIMULATION, LOGO = PARTS / "demo", VIDEO.parent / "simulation" / "index.html", HERE / "logo_chip.png"
TALK = {"intro": ("begin.mp4", 477, 1183), "outro": ("ending.mp4", 0, 308)}
X264 = ["-c:v", "libx264", "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p", "-r", str(FPS), "-video_track_timescale", "15360",
        "-color_range", "tv", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709"]
VOICE = "highpass=f=75,acompressor=threshold=-34dB:ratio=2.5:attack=8:release=160"


def run(*cmd):
    done = subprocess.run(["ffmpeg", "-y", "-hide_banner", "-nostdin", *map(str, cmd)], capture_output=True, text=True)
    if done.returncode:
        raise RuntimeError(done.stderr[-1500:])
    return done.stderr


def open_page(p, url=HERE / "index.html", size=(1080, 1920), scale=1):
    browser = None
    for channel in ("msedge", "chrome", None):
        try:
            browser = p.chromium.launch(channel=channel)
            break
        except Exception:
            if channel is None:
                raise
    page = browser.new_page(viewport=dict(width=size[0], height=size[1]), device_scale_factor=scale)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(url.as_uri() + "?record")
    if errors:
        raise RuntimeError(errors[0])
    return browser, page


def clips():
    with sync_playwright() as p:
        browser, page = open_page(p)
        out = page.evaluate("CLIPS.map(c => ({n: c.n, voice: c.voice, start: c.from, frames: Math.round(durOf(c) * 30)}))")
        browser.close()
    return out


def shoot_demo(job):
    """Save the simulation at the given seconds in double resolution, with the logo in the dashboard header."""
    with sync_playwright() as p:
        browser, page = open_page(p, SIMULATION, (1920, 1080), 2)
        page.evaluate("""src => { const i = new Image(); i.src = src; i.style.cssText = "height:54px;margin-right:20px;vertical-align:middle";
            document.querySelector("header b").prepend(i); return i.decode(); }""", LOGO.as_uri())
        for n, second in job:
            page.evaluate("v => render(v)", second)
            page.screenshot(path=DEMO / f"{n:04d}.jpg", type="jpeg", quality=95)
        browser.close()


def demo():
    with sync_playwright() as p:
        browser, page = open_page(p)
        times = list(enumerate(page.evaluate("demo.times")))
        browser.close()
    shutil.rmtree(DEMO, ignore_errors=True)
    DEMO.mkdir(parents=True)
    with ProcessPoolExecutor(WORKERS) as pool:
        list(pool.map(shoot_demo, [times[i::WORKERS] for i in range(WORKERS)]))


def show(page, index, t):
    if index == 4:
        page.evaluate("t => demo.load(t + CLIPS[4].from)", t)
    page.evaluate("([i, t]) => renderClip(i, t)", [index, t])


def render(clip):
    out = PARTS / f"clip{clip['n']}.mp4"
    with sync_playwright() as p:
        browser, page = open_page(p)
        enc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "png", "-i", "-",
                                "-vf", "scale=out_range=tv:out_color_matrix=bt709:flags=accurate_rnd+full_chroma_int", *X264, str(out)], stdin=subprocess.PIPE)
        for n in range(clip["frames"]):
            show(page, clip["n"] - 1, n / FPS)
            enc.stdin.write(page.screenshot(type="png"))
        browser.close()
    enc.stdin.close()
    if enc.wait():
        raise RuntimeError("ffmpeg failed")
    return out


def sound(source, start, frames, out):
    """Cut the voice to exactly `frames` video frames and bring it to one common loudness (the recordings differ by 7 LU)."""
    n = frames * RATE // FPS
    cut = f"aresample={RATE},aformat=channel_layouts=stereo,atrim=start={start},asetpts=PTS-STARTPTS,atrim=end_sample={n},{VOICE}"
    log = run("-i", source, "-vn", "-af", f"{cut},loudnorm=I=-16:TP=-1.5:print_format=json", "-f", "null", "-")
    loud = float(json.loads(log[log.rindex("{"):log.rindex("}") + 1])["input_i"])
    fades = f"afade=t=in:d=0.02,afade=t=out:st={frames / FPS - .05}:d=0.05"
    run("-i", source, "-vn", "-af", f"{cut},volume={-15 - loud}dB,alimiter=limit=0.78:level=false:attack=3:release=60,"
        f"apad=whole_len={n},atrim=end_sample={n},{fades}", "-ar", RATE, "-c:a", "pcm_s16le", out)


def main():
    args = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    args.add_argument("--still", nargs=3, action="append", metavar=("CLIP", "SECOND", "FILE"))
    args.add_argument("--clips", nargs="+", type=int)
    args = args.parse_args()
    if args.still:
        with sync_playwright() as p:
            browser, page = open_page(p)
            for clip, second, file in args.still:
                show(page, int(clip) - 1, float(second) - page.evaluate("i => CLIPS[i].from", int(clip) - 1))
                page.screenshot(path=file)
            browser.close()
        return
    PARTS.mkdir(exist_ok=True)
    todo = clips()
    if not args.clips or 5 in args.clips:
        demo()
    with ProcessPoolExecutor(WORKERS) as pool:
        for out in pool.map(render, [c for c in todo if not args.clips or c["n"] in args.clips]):
            print(out)
    for name, (file, first, last) in TALK.items():
        run("-i", VIDEO / file, "-an", "-vf", f"trim=start_frame={first}:end_frame={last},setpts=PTS-STARTPTS", *X264, PARTS / f"{name}.mp4")
        sound(VIDEO / file, first / FPS, last - first, PARTS / f"{name}.wav")
    for c in todo:
        sound(VIDEO / c["voice"], c["start"], c["frames"], PARTS / f"clip{c['n']}.wav")
    order = ["intro", *(f"clip{c['n']}" for c in todo), "outro"]
    for ext in ("mp4", "wav"):
        (PARTS / f"{ext}.txt").write_text("".join(f"file '{n}.{ext}'\n" for n in order))
    run("-f", "concat", "-i", PARTS / "mp4.txt", "-f", "concat", "-i", PARTS / "wav.txt", "-map", "0:v", "-map", "1:a",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", VIDEO / "final_video.mp4")
    print(VIDEO / "final_video.mp4")


if __name__ == "__main__":
    main()
