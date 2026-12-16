"use strict";
/* Vertical stage (1080 x 1920) on top of ../findings/kit.js. draw(v) gets v = second in the ORIGINAL voice recording, so every
   cue in a clip file can be read straight off the transcript. from/to = the part of the recording that is used (only silence is cut).
   Content stays between y = 150 and y = 1570, because the YouTube Shorts buttons and title cover the bottom of the picture. */
const VW = 1080, VH = 1920;
function cover(a) { if (a > 0) layer(a, () => { g.fillStyle = C.page; g.fillRect(0, 285, VW, VH - 285); }); } // leaves the heading alone
const durOf = c => Math.round((c.to - c.from) * 30) / 30;
const LOGO = Object.assign(new Image(), { src: "logo_chip.png" });
function header(c, t) {
  if (LOGO.complete && LOGO.naturalWidth) { g.imageSmoothingQuality = "high"; g.drawImage(LOGO, 388, 40, 303, 86); } // infographics only, not on the recordings

  for (let i = 0; i < CLIPS.length; i++) {
    const x = 60 + i * 162, p = i + 1 < c.n ? 1 : i + 1 > c.n ? 0 : clamp(t / durOf(c));
    box(x, 150, 150, 12, 6, "#3a3d40"); if (p > 0) box(x, 150, Math.max(12, 150 * p), 12, 6, C.warn);
  }
  layer(ease(t, 0, .25), () => fitText(c.title, 60, 258, 88, 960, C.ink, "left", 700));
}
function renderClip(i, t) {
  const c = CLIPS[i];
  g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1; g.setLineDash([]); g.fillStyle = C.page; g.fillRect(0, 0, VW, VH);
  g.save(); c.draw(t + c.from); g.restore();
  cover(Math.max(1 - ease(t, 0, .2), ease(t, durOf(c) - .2, durOf(c) - 1 / 30)));
  header(c, t);
}
