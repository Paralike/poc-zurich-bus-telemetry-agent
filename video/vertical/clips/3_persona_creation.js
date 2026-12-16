"use strict";
{
  /* "When working with clients, it's important to know their motivation. I sketched three personas: an enthusiast, a worker and a
     politician, because each cares about something different."  Scenes use card coordinates: 0..560 across, 0..SH down. */
  const X = 60, CW = 960, CH = 376, W = 560, SH = 480, K = CH / SH, TX = X + W * K + 38;
  const CARDS = [ // at = the name is spoken, care = what this persona cares about lights up
    { y: 392, at: 6.85, care: 9.65, name: "Enthusiast", lines: ["Wants a better", "transport system"], scene: enthusiast },
    { y: 792, at: 7.7, care: 10.2, name: "Worker", lines: ["It’s a job, no passion", "to drive change"], scene: worker },
    { y: 1192, at: 8.5, care: 10.75, name: "Politician", lines: ["Wants results that", "are easy to present"], scene: politician },
  ];
  // head and shoulders like the kit's bust, but the head can tilt (up < 0) and the mouth can smile
  function figure(x, y, s, coat, hair, tilt, smile, extra) {
    g.beginPath(); g.moveTo(x - 190 * s, y); g.bezierCurveTo(x - 190 * s, y - 190 * s, x - 110 * s, y - 215 * s, x, y - 215 * s);
    g.bezierCurveTo(x + 110 * s, y - 215 * s, x + 190 * s, y - 190 * s, x + 190 * s, y); g.closePath(); g.fillStyle = coat; g.fill();
    box(x - 36 * s, y - 262 * s, 72 * s, 80 * s, 34 * s, "#cdb096");
    const hy = y - 335 * s, r = 98 * s;
    g.save(); g.translate(x, hy + r * .7); g.rotate(tilt); g.translate(-x, -hy - r * .7);
    if (extra) extra(x, hy, r, true);
    face(x, hy, r, hair, -1);
    g.beginPath(); const mx = x + r * .38, my = y - 335 * s + r * .44, w = r * .24;
    g.moveTo(mx - w, my); g.quadraticCurveTo(mx, my + smile * r * .3, mx + w, my); g.lineWidth = r * .075; g.strokeStyle = "#8a4a3c"; g.lineCap = "round"; g.stroke();
    if (extra) extra(x, hy, r, false);
    g.restore();
  }
  function arm(s, h, len, color, w, bend = 1) { // shoulder, hand, length of each half
    const dx = h[0] - s[0], dy = h[1] - s[1], d = Math.max(1, Math.hypot(dx, dy)), k = Math.sqrt(Math.max(0, len * len - d * d / 4)) * bend;
    path([s, [(s[0] + h[0]) / 2 - dy / d * k, (s[1] + h[1]) / 2 + dx / d * k], h], color, w); disc(h[0], h[1], w * .48, C.skin);
  }
  function star(x, y, r, color) {
    if (r <= 0) return; g.beginPath();
    for (let i = 0; i < 8; i++) { const a = i * Math.PI / 4, q = i % 2 ? r * .24 : r; g.lineTo(x + Math.sin(a) * q, y - Math.cos(a) * q); }
    g.closePath(); g.fillStyle = color; g.fill();
  }

  /* ---------- the scenes; u = seconds since the card appeared ---------- */
  function enthusiast(u) {                // redraws a clumsy bus line as a smooth one, then a bus runs on it
    const A = [305, 290], B = [350, 110], D = [430, 300], E = [500, 110];
    const at = p => [0, 1].map(k => (1 - p) ** 3 * A[k] + 3 * p * (1 - p) ** 2 * B[k] + 3 * p * p * (1 - p) * D[k] + p ** 3 * E[k]);
    const p = ease(u, .4, 1.7), done = ease(u, 1.75, 2.1), bob = Math.abs(Math.sin(u * 5)) * -9;
    box(268, 34, 268, 310, 14, "#f2f2f2", "#8b8e91", 6);
    layer(1 - done * .65, () => path([A, [305, 200], [385, 262], [385, 130], [448, 215], [500, 190], E], "#b4b7ba", 7, [2, 16]));
    const pts = []; for (let i = 0; i <= 40; i++) pts.push(at(i / 40 * p));
    if (p > 0) path(pts, C.good, 15);
    for (const q of [0, .36, .68, 1]) { const [x, y] = at(q); scaled(x, y, pop(p, q * .85, .15), () => disc(x, y, 14, "#f2f2f2", C.goodDark, 7)); }
    if (done > 0) { const [x, y] = at(mix(.2, .84, ease(u, 2, 5.6))); scaled(x, y, pop(u, 1.8), () => busSide(x - 58, y + 10, 116, "")); }
    figure(150, SH + 12 + bob, .78, C.blue, "#6b3f22", .02 + Math.sin(u * 5) * .025, 1, (x, y, r, behind) => {
      if (behind) for (const [a, k] of [[-2.9, .9], [-2.5, 1], [-2.05, 1.05], [-1.6, 1.08], [-1.15, 1.05], [-.75, .98]]) disc(x + Math.cos(a) * r * k, y + Math.sin(a) * r * k, r * .36, "#6b3f22");
    });
    path([[128, 330 + bob], [124, 385 + bob]], "#dbe9f7", 6); path([[172, 330 + bob], [176, 378 + bob]], "#dbe9f7", 6);
    const tip = at(p), rest = [345, 400 + bob], hand = [mix(tip[0] - 12, rest[0], done), mix(tip[1] + 52, rest[1], done)];
    path([[hand[0] - 10, hand[1] + 26], [hand[0] + 12, hand[1] - 48]], C.warn, 13);
    arm([250, 385 + bob], hand, 142, "#1f6ab8", 46, 1);
  }

  function worker(u) {                    // types, glances at the clock, types on
    const look = ease(u, .75, 1.0) * (1 - ease(u, 1.6, 1.85)) + ease(u, 2.9, 3.15) * (1 - ease(u, 3.75, 4.0));
    const cx = 445, cy = 118, r = 78, m = u * .55 - .9;
    disc(cx, cy, r, "#f2f2f2", "#6b6f73", 9);
    for (let i = 0; i < 12; i++) { const a = i * Math.PI / 6; path([[cx + Math.cos(a) * r * .74, cy + Math.sin(a) * r * .74], [cx + Math.cos(a) * r * .84, cy + Math.sin(a) * r * .84]], "#191919", 5); }
    const ha = Math.PI * 7 / 6 + m / 12, ma = m - Math.PI / 2;
    path([[cx, cy], [cx + Math.cos(ha) * r * .42, cy + Math.sin(ha) * r * .42]], "#191919", 10);
    path([[cx, cy], [cx + Math.cos(ma) * r * .68, cy + Math.sin(ma) * r * .68]], "#191919", 7); disc(cx, cy, 8, "#191919");
    figure(185, SH - 18, .78, "#5f7f7a", "#1d1b1a", mix(.1, -.3, look), .3, (x, y, q, behind) => {
      if (behind) return; for (const k of [.12, .62]) disc(x + q * k, y, q * .2, null, "#e9e9e9", 5); path([[x + q * .32, y], [x + q * .42, y]], "#e9e9e9", 5); path([[x - q * .08, y], [x - q * .5, y - q * .06]], "#e9e9e9", 5);
    });
    path([[150, 300], [185, 385], [220, 300]], "#dfe3e6", 7); box(160, 385, 50, 34, 6, "#f2f2f2"); // badge on a lanyard
    const tap = k => Math.max(0, Math.sin(u * 15 + k)) * 9 * (1 - look);
    arm([290, 375], [372, 424 - tap(0)], 74, "#4d6a66", 44, 1);
    g.fillStyle = "#5b4636"; g.fillRect(0, SH - 44, W, 44); g.fillStyle = "#75604e"; g.fillRect(0, SH - 44, W, 9);
    path([[345, SH - 50], [455, SH - 50]], "#c9ccd0", 12); path([[458, SH - 50], [505, SH - 165]], "#c9ccd0", 12);
    box(58, SH - 98, 52, 54, 8, "#e8e4dc"); g.beginPath(); g.arc(57, SH - 72, 15, Math.PI * .5, Math.PI * 1.5); g.lineWidth = 8; g.strokeStyle = "#e8e4dc"; g.stroke();
    for (const k of [0, 1]) { const q = (u * .5 + k * .5) % 1, sx = 74 + k * 20; layer(Math.sin(q * Math.PI) * .6, () => path([0, 1, 2, 3, 4].map(i => [sx + Math.sin(i * 1.5 + u * 2) * 4, SH - 108 - q * 26 - i * 8]), C.ink2, 5)); }
  }

  function politician(u) {                // podium, rising chart, camera flashes
    const grow = i => pop(u, .35 + i * .17, .45), shine = ease(u, 1.15, 1.4);
    box(292, 34, 244, 300, 14, "#191b1d", "#8b8e91", 6);
    [70, 110, 158, 214].forEach((h, i) => { const q = h * Math.max(0, grow(i)); if (q > 2) box(318 + i * 51, 314 - q, 38, q, Math.min(8, q / 2), i === 3 ? C.good : C.goodDark); });
    const a = ease(u, .6, 1.2), L = [[322, 208], [376, 172], [426, 122], [486, 62]], n = a * 3, pts = L.slice(0, Math.floor(n) + 1);
    if (n < 3) { const i = Math.floor(n), f = n - i; pts.push([mix(L[i][0], L[i + 1][0], f), mix(L[i][1], L[i + 1][1], f)]); }
    if (a > 0) path(pts, C.warn, 11);
    layer(ease(u, 1.1, 1.2), () => path([[452, 64], [488, 60], [484, 97]], C.warn, 11));
    figure(160, SH - 10, .78, "#2c3a55", "#a9a6a1", -.04 + Math.sin(u * 2.6) * .04, 1.1); g.fillStyle = "#2c3a55"; g.fillRect(12, SH - 12, 296, 14);
    g.beginPath(); g.moveTo(122, 306); g.lineTo(160, 400); g.lineTo(198, 306); g.closePath(); g.fillStyle = "#f2f2f2"; g.fill();
    path([[120, 304], [160, 402], [200, 304]], "#1e2940", 13); disc(220, 352, 10, C.warn);
    arm([262, 385], [mix(300, 338, ease(u, .3, .8)), mix(430, 338, ease(u, .3, .8)) + Math.sin(u * 2.6) * 6], 68, "#24304a", 46, 1);
    g.beginPath(); g.moveTo(45, 392); g.lineTo(275, 392); g.lineTo(252, SH); g.lineTo(68, SH); g.closePath(); g.fillStyle = "#7a5a3e"; g.fill();
    box(32, 376, 256, 26, 8, "#97724f"); path([[78, 376], [104, 330]], "#8b8e91", 7); box(94, 300, 26, 38, 13, "#0b0c0d", "#8b8e91", 4);
    // two cameras in front, flashing in turn
    [[352, 432, .95], [468, 424, 1.5]].forEach(([x, y, first], i) => {
      box(x - 40, y - 6, 80, 60, 10, "#33373b", "#8b8e91", 4); box(x - 14, y - 20, 28, 16, 4, "#33373b", "#8b8e91", 4); disc(x, y + 24, 18, "#0b0c0d", "#8b8e91", 4);
      const k = u - first; if (k < 0) return; const q = (k % 1.3) / .4; if (q >= 1) return;
      layer(1 - q, () => { const l = g.createRadialGradient(x, y - 16, 0, x, y - 16, 120); l.addColorStop(0, "rgba(255,255,255,.75)"); l.addColorStop(1, "rgba(255,255,255,0)"); g.fillStyle = l; g.fillRect(x - 120, y - 136, 240, 240); star(x, y - 16, 62, "#fff"); });
    });
    star(514, 56, 26 * shine * (1 + .25 * Math.sin(u * 5)), "#fff");
  }
  function client(v) {                // a client, and the question what drives them
    figure(540, 1500, 1.75, "#5f7f7a", "#1d1b1a", Math.sin(v * 1.6) * .03, mix(.1, 1, ease(v, 4.1, 4.5)));
    layer(ease(v, 2.1, 2.4), () => { box(390, 1330, 300, 96, 48, C.page); text("Client", 540, 1397, 60, C.ink, "center"); });
    [[700, 725, 20], [735, 660, 30]].forEach(([x, y, r], i) => scaled(x, y, pop(v, 2.7 + i * .12), () => disc(x, y, r, "#26292c")));
    scaled(735, 620, pop(v, 2.95, .4), () => {
      box(110, 350, 860, 262, 110, "#26292c");
      const on = ease(v, 4.0, 4.2);
      layer(1 - on, () => { for (let i = 0; i < 3; i++) disc(460 + i * 80, 490 - Math.max(0, Math.sin(v * 8 - i * .9)) * 24, 22, C.ink2); });
      layer(on, () => text("What drives me?", 540, 510, 100, C.warn, "center"));
    });
  }
  CLIP({ n: 3, title: "Persona creation", voice: "Persona creation.m4a", from: .75, to: 12.05, draw(v) {
    if (v < 5.4) { client(v); cover(ease(v, 5.05, 5.3)); }
    layer(ease(v, 5.5, 5.75), () => text(v < 9.5 ? "Three personas" : "Each cares about something different", X, 345, 54, C.ink2, "left", 400));
    CARDS.forEach((c, i) => {
      const shell = ease(v, 5.45 + i * .18, 5.75 + i * .18), u = v - c.at, full = ease(u, 0, .22), next = CARDS[i + 1];
      const named = full * (1 - ease(v, next ? next.at - .05 : 9.2, next ? next.at + .2 : 9.45));
      const cared = ease(v, c.care, c.care + .15) * (next ? 1 - ease(v, next.care, next.care + .2) : 1);
      layer(shell, () => {
        box(X, c.y, CW, CH, 28, C.panel);
        g.save(); g.beginPath(); g.roundRect(X, c.y, W * K, CH, [28, 0, 0, 28]); g.clip(); g.fillStyle = "#23272b"; g.fillRect(X, c.y, W * K, CH);
        if (u > 0) layer(full, () => { g.translate(X, c.y); g.scale(K, K); c.scene(u); });
        else text("?", X + W * K / 2, c.y + 245, 160, "#44474a", "center", 700);
        g.restore();
        box(X, c.y, CW, CH, 28, null, "#44474a", 4); layer(Math.max(named, cared), () => box(X, c.y, CW, CH, 28, null, C.warn, 6));
      });
      layer(full, () => {
        const up = ease(v, c.care, c.care + .25);
        text(c.name, TX, c.y + mix(212, 130, up), 76, C.ink, "left", 700);
        layer(up, () => c.lines.forEach((l, j) => fitText(l, TX, c.y + 218 + j * 66, 50, 460, C.warn)));
      });
    });
  } });
}
