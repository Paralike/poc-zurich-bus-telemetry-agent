"use strict";
/* Shared drawing kit for the findings clips: palette, text, shapes, easing and figures, taken from video/index.html.
   A clip file calls CLIP({ n, file, title, dur, draw(t) }); t is seconds into the clip and draw must depend on t only.
   renderClip() clears the page, calls draw and fades the first and last quarter second, so clips join without a jump. */
const CLIPS = [];
const CLIP = c => { CLIPS[c.n - 1] = c; };
const C = { page: "#101112", panel: "#191919", line: "#303234", ink: "#efefef", ink2: "#a9abad", ink3: "#77797c", good: "#0aac23", goodDark: "#14581f", warn: "#fbb315", blue: "#338ced", skin: "#e6cdb5" };
const g = document.getElementById("stage").getContext("2d");

/* ---------- helpers ---------- */
const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
const mix = (a, b, p) => a + (b - a) * p;
const ease = (t, a, b) => { const p = clamp((t - a) / (b - a)); return p * p * (3 - 2 * p); };
const pop = (t, a, d = .35) => { const p = clamp((t - a) / d); return p <= 0 ? 0 : 1 + 2.2 * (p - 1) ** 3 + 1.2 * (p - 1) ** 2; };
function layer(alpha, f) { if (alpha <= 0) return; g.save(); g.globalAlpha *= alpha; f(); g.restore(); }
function cover(a) { if (a > 0) layer(a, () => { g.fillStyle = C.page; g.fillRect(0, 0, 1920, 1080); }); } // fades what is already drawn
function scaled(x, y, s, f) { if (s <= 0) return; g.save(); g.translate(x, y); g.scale(s, s); g.translate(-x, -y); f(); g.restore(); }
function text(s, x, y, size, color = C.ink, align = "left", weight = 600) {
  g.font = `${weight} ${size}px "Segoe UI",system-ui,sans-serif`; g.textAlign = align; g.textBaseline = "alphabetic"; g.fillStyle = color; g.fillText(s, x, y);
}
function box(x, y, w, h, r, fill, stroke, lw = 3) {
  g.beginPath(); g.roundRect(x, y, w, h, r);
  if (fill) { g.fillStyle = fill; g.fill(); } if (stroke) { g.lineWidth = lw; g.strokeStyle = stroke; g.stroke(); }
}
function disc(x, y, r, fill, stroke, lw = 3) {
  g.beginPath(); g.arc(x, y, r, 0, 7); if (fill) { g.fillStyle = fill; g.fill(); } if (stroke) { g.lineWidth = lw; g.strokeStyle = stroke; g.stroke(); }
}
function path(pts, color, w, dash = []) {
  g.beginPath(); pts.forEach((p, i) => g[i ? "lineTo" : "moveTo"](p[0], p[1]));
  g.lineWidth = w; g.strokeStyle = color; g.lineCap = g.lineJoin = "round"; g.setLineDash(dash); g.stroke(); g.setLineDash([]);
}

/* ---------- figures ---------- */
function mirrored(x, dir, f) { g.save(); if (dir < 0) { g.translate(2 * x, 0); g.scale(-1, 1); } f(); g.restore(); }
function head(x, y, r, hair, dir, talk = 0) { mirrored(x, dir, () => face(x, y, r, hair, talk)); } // dir: -1 looks left, 1 right
function face(x, y, r, hair, talk) {
  disc(x, y, r, C.skin);
  g.beginPath(); g.arc(x, y, r * 1.04, Math.PI * .86, Math.PI * 1.94); g.quadraticCurveTo(x + r * .1, y - r * .75, x - r * .98, y + r * .42); g.closePath(); g.fillStyle = hair; g.fill();
  for (const k of [.12, .62]) disc(x + r * k, y - r * .02, r * .075, "#2a2320");
  if (talk >= 0) { g.beginPath(); g.ellipse(x + r * .38, y + r * .46, r * .17, r * (.03 + talk * .12), 0, 0, 7); g.fillStyle = "#8a4a3c"; g.fill(); }
}
function bust(x, y, s, coat, hair, dir, talk) { // y = bottom edge
  g.beginPath(); g.moveTo(x - 190 * s, y); g.bezierCurveTo(x - 190 * s, y - 190 * s, x - 110 * s, y - 215 * s, x, y - 215 * s);
  g.bezierCurveTo(x + 110 * s, y - 215 * s, x + 190 * s, y - 190 * s, x + 190 * s, y); g.closePath(); g.fillStyle = coat; g.fill();
  box(x - 36 * s, y - 262 * s, 72 * s, 80 * s, 34 * s, "#cdb096");
  head(x, y - 335 * s, 98 * s, hair, dir, talk);
}
function person(x, y, h, coat, o = {}) {  // y = feet
  const step = o.step || 0, hip = y - .42 * h, sh = y - .74 * h;
  path([[x - .05 * h, hip], [x - .06 * h - step * .1 * h, y - .03 * h]], "#4b5056", .085 * h);
  path([[x + .05 * h, hip], [x + .06 * h + step * .1 * h, y - .03 * h - (o.tap || 0) * .03 * h]], "#5a6067", .085 * h);
  box(x - .13 * h, sh - .04 * h, .26 * h, .40 * h, .1 * h, coat);
  head(x, y - .885 * h, .09 * h, o.hair || "#4a3426", o.dir || 1, -1);
  const hand = o.phone ? [x + .2 * h, y - .64 * h] : o.watch ? [x + .13 * h, y - .62 * h] : [x + .14 * h, y - .42 * h];
  if (!o.phone && !o.watch) path([[x + .12 * h, sh + .03 * h], hand], o.sleeve || "#1f6ab8", .065 * h);
  else path([[x + .12 * h, sh + .03 * h], [x + .17 * h, y - .55 * h], hand], o.sleeve || "#1f6ab8", .065 * h);
  path([[x - .12 * h, sh + .03 * h], [x - .14 * h, y - .42 * h]], o.sleeve || "#1f6ab8", .065 * h);
  if (o.phone) box(hand[0] - .01 * h, hand[1] - .09 * h, .065 * h, .12 * h, .012 * h, o.lit ? C.warn : "#0b0c0d", "#8b8e91", 3);
}
function busSide(x, y, w, label, body = C.blue) { // y = ground, faces right
  const h = w * .36, top = y - h - w * .05;
  path([[x + w * .34, top], [x + w * .12, top - w * .12]], "#8b8e91", w * .012);
  path([[x + w * .40, top], [x + w * .18, top - w * .12]], "#8b8e91", w * .012);
  box(x, top, w, h, w * .045, body);
  for (let i = 0; i < 4; i++) box(x + w * (.045 + i * .165), top + h * .17, w * .14, h * .36, w * .015, "#12202e");
  box(x + w * .715, top + h * .17, w * .105, h * .74, w * .012, "#12202e");
  box(x + w * .85, top + h * .17, w * .15, h * .42, w * .02, "#12202e");
  if (label) text(label, x + w * .42, top + h * .86, h * .27, "#fff", "center");
  for (const k of [.2, .64]) { disc(x + w * k, y - w * .05, w * .065, "#0b0c0d"); disc(x + w * k, y - w * .05, w * .028, "#8b8e91"); }
}
function train(x, y) {                    // y = ground, nose at x, faces left
  g.beginPath(); g.moveTo(x + 150, y - 290); g.lineTo(2100, y - 290); g.lineTo(2100, y - 24); g.lineTo(x + 20, y - 24); g.quadraticCurveTo(x - 10, y - 100, x + 60, y - 200); g.quadraticCurveTo(x + 95, y - 285, x + 150, y - 290); g.closePath();
  g.fillStyle = "#c9ccd0"; g.fill();
  g.beginPath(); g.moveTo(x + 70, y - 190); g.lineTo(x + 170, y - 190); g.lineTo(x + 170, y - 255); g.lineTo(x + 130, y - 255); g.quadraticCurveTo(x + 95, y - 240, x + 70, y - 190); g.closePath(); g.fillStyle = "#12202e"; g.fill();
  for (let i = 0; i < 6; i++) box(x + 210 + i * 140, y - 250, 110, 80, 10, "#12202e");
  g.fillStyle = "#8d9298"; g.fillRect(x + 12, y - 100, 2100, 18);
  for (let i = 0; i < 6; i++) disc(x + 120 + i * 130, y - 22, 22, "#0b0c0d", "#6b6f73", 4);
}

/* ---------- shared heading and entry point ---------- */
function heading(s, t, at = .1) { // same place in every clip: baseline y = 150, left edge x = 120
  layer(ease(t, at, at + .3), () => { box(120, 78, 14, 84, 7, C.warn); text(s, 164, 150, 92, C.ink); });
}
function fitText(s, x, y, size, maxW, color = C.ink, align = "left", weight = 600) { // shrinks to fit maxW
  g.font = `${weight} ${size}px "Segoe UI",system-ui,sans-serif`; const w = g.measureText(s).width;
  text(s, x, y, w > maxW ? size * maxW / w : size, color, align, weight);
}
function renderClip(i, t) {
  g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1; g.setLineDash([]); g.fillStyle = C.page; g.fillRect(0, 0, 1920, 1080);
  g.save(); CLIPS[i].draw(t); g.restore();
  cover(Math.max(1 - ease(t, 0, .25), ease(t, CLIPS[i].dur - .25, CLIPS[i].dur - 1 / 30)));
}
