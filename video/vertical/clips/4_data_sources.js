"use strict";
{
  /* "But GPS alone wasn't enough, so I added timetables, holidays and weather."  The picture around the bus gains something from each
     source. scene() and pings() keep the coordinates of the 16:9 clip; draw() moves them into place. */
  const CX = 960, CY = 595, R = 340, GROUND = 745, RED = "#d93a3a", DX = 540 - CX, DY = 790 - CY, W = 304, H = 330, TOP = 1225;
  const SOURCES = [ // at = second in the recording when the source is spoken
    { label: "Timetables", x: 60, at: 4.7, art: board },
    { label: "Holidays", x: 388, at: 5.5, art: calendar },
    { label: "Weather", x: 716, at: 6.6, art: weather },
  ];
  const joined = s => s.at + .3;          // moment the link reaches the bus picture
  /* ---------- the four illustrations, centred on x, y (about 280 x 200) ---------- */
  function board(x, y, t) {
    path([[x - 95, y - 120], [x - 95, y - 80]], "#8b8e91", 10); path([[x + 95, y - 120], [x + 95, y - 80]], "#8b8e91", 10);
    box(x - 165, y - 92, 330, 196, 16, "#0b0c0d", "#8b8e91", 6);
    ["08:00", "08:15", "08:30"].forEach((s, i) => layer(ease(t, .2 + i * .1, .35 + i * .1), () => {
      const ry = y - 52 + i * 60;
      box(x - 145, ry - 20, 52, 40, 10, C.blue); box(x - 78, ry - 8, [92, 70, 84][i], 16, 8, "#6b6f73"); text(s, x + 146, ry + 15, 42, C.warn, "right");
    }));
  }
  function calendar(x, y, t) {
    box(x - 130, y - 100, 260, 206, 18, "#f2f2f2");
    g.beginPath(); g.roundRect(x - 130, y - 100, 260, 54, [18, 18, 0, 0]); g.fillStyle = RED; g.fill();
    for (const k of [-70, 70]) path([[x + k, y - 116], [x + k, y - 84]], "#8b8e91", 12);
    for (let i = 0; i < 15; i++) if (i !== 8) box(x - 111 + (i % 5) * 46, y - 32 + Math.floor(i / 5) * 44, 36, 34, 6, "#c4c7ca");
    scaled(x + 45, y + 29, pop(t, .4), () => { disc(x + 45, y + 29, 38, C.warn, "#f2f2f2", 6); star(x + 45, y + 30, 24, "#191919"); });
  }
  function star(x, y, r, color) {
    g.beginPath(); for (let i = 0; i < 10; i++) { const a = i * Math.PI / 5 - Math.PI / 2, q = i % 2 ? r * .45 : r; g.lineTo(x + Math.cos(a) * q, y + Math.sin(a) * q); } g.closePath(); g.fillStyle = color; g.fill();
  }
  function bag(x, y, t) {
    const bx = x - 55, ball = [x + 100, y + 54 - Math.abs(Math.sin(clamp((t - .35) / .7) * Math.PI * 2)) * 34 * (1 - clamp((t - .35) / .7))];
    g.beginPath(); g.arc(bx, y - 88, 26, Math.PI, 0); g.lineWidth = 12; g.strokeStyle = "#8b8e91"; g.stroke();
    box(bx - 98, y - 10, 40, 88, 16, "#1f6ab8"); box(bx + 58, y - 10, 40, 88, 16, "#1f6ab8");
    g.beginPath(); g.roundRect(bx - 78, y - 92, 156, 196, [70, 70, 22, 22]); g.fillStyle = C.blue; g.fill();
    box(bx - 54, y + 8, 108, 74, 14, "#1f6ab8"); path([[bx - 38, y + 30], [bx + 38, y + 30]], C.warn, 8); path([[bx - 46, y - 32], [bx + 46, y - 32]], "#12202e", 7);
    // beach ball: no school today
    disc(...ball, 50, "#f2f2f2");
    for (let i = 0; i < 3; i++) { const a = i * Math.PI * 2 / 3 + .4; g.beginPath(); g.moveTo(...ball); g.arc(...ball, 50, a, a + Math.PI / 3); g.closePath(); g.fillStyle = [RED, C.warn, C.blue][i]; g.fill(); }
    disc(...ball, 10, "#f2f2f2");
  }
  function cloud(x, y, s, color) { for (const [dx, dy, r] of [[-62, 8, 40], [-14, -22, 56], [48, -2, 46]]) disc(x + dx * s, y + dy * s, r * s, color); box(x - 100 * s, y + 2 * s, 194 * s, 46 * s, 23 * s, color); }
  function sun(x, y, r, t) { for (let i = 0; i < 8; i++) { const a = i * Math.PI / 4 + t * .5; path([[x + Math.cos(a) * r * 1.3, y + Math.sin(a) * r * 1.3], [x + Math.cos(a) * r * 1.62, y + Math.sin(a) * r * 1.62]], C.warn, r * .18); } disc(x, y, r, C.warn); }
  function weather(x, y, t) {
    sun(x + 70, y - 50, 44, t);
    cloud(x - 18, y - 4, 1.12, "#d2d5d8");
    for (let i = 0; i < 5; i++) { const u = (t * 1.5 + i * .37) % 1, rx = x - 98 + i * 40 - u * 10, ry = y + 60 + u * 24; layer(Math.sin(u * Math.PI), () => path([[rx, ry], [rx - 6, ry + 20]], C.blue, 8)); }
  }

  /* ---------- the picture around the bus, which gains something from every source ---------- */
  function scene(t) {
    const [stop, flags, rain] = SOURCES.map(s => joined(s)), kid = flags + .15, full = SOURCES.reduce((a, s) => a + ease(t, joined(s), joined(s) + .3), 0) / 3;
    g.save(); g.beginPath(); g.arc(CX, CY, R, 0, 7); g.clip();
    g.fillStyle = C.panel; g.fillRect(CX - R, CY - R, 2 * R, 2 * R);
    layer(full, () => { g.fillStyle = "#24435f"; g.fillRect(CX - R, CY - R, 2 * R, GROUND - CY + R); });
    layer(ease(t, rain, rain + .3), () => {
      for (let i = 0; i < 26; i++) { const u = (t * 1.1 + i * .618) % 1, x = 660 + (i * 173 % 600), y = 440 + u * 290; layer(.6 * Math.sin(u * Math.PI), () => path([[x, y], [x - 6, y + 22]], "#8cc2f5", 5)); }
    });
    g.fillStyle = "#1c1e20"; g.fillRect(CX - R, GROUND, 2 * R, R); g.fillStyle = "#55595e"; g.fillRect(CX - R, GROUND, 2 * R, 6);
    const p = pop(t, stop), f = pop(t, flags), k = pop(t, kid), c = pop(t, rain);
    scaled(1010, 372, c, () => { sun(1068, 345, 34, t); cloud(1000, 372, .8, "#d2d5d8"); }); scaled(790, 408, c, () => cloud(790, 408, .62, "#aeb3b8"));
    scaled(1222, GROUND, p, () => { path([[1222, GROUND], [1222, 560]], "#8b8e91", 10); box(1190, 530, 64, 64, 12, C.blue, "#f2f2f2", 5); box(1200, 625, 44, 60, 6, "#f2f2f2"); for (let i = 0; i < 3; i++) path([[1209, 640 + i * 15], [1235, 640 + i * 15]], "#6b6f73", 5); });
    scaled(698, GROUND, k, () => { box(664, 655, 34, 52, 12, C.warn); person(700, GROUND, 150, RED, { sleeve: "#a82c2c" }); });
    for (const fx of [1074, 1144]) scaled(fx, 576, f, () => {
      const w = Math.sin(t * 9 + fx) * 4; path([[fx, 576], [fx, 506]], "#d2d5d8", 6);
      g.beginPath(); g.moveTo(fx, 504); g.lineTo(fx - 50, 504 + w); g.lineTo(fx - 50, 548 + w); g.lineTo(fx, 548); g.closePath(); g.fillStyle = RED; g.fill();
      path([[fx - 25, 514 + w / 2], [fx - 25, 538 + w / 2]], "#fff", 8); path([[fx - 37, 526 + w / 2], [fx - 13, 526 + w / 2]], "#fff", 8);
    });
    g.restore();
  }
  function pings(t) {                     // GPS pin on the bus roof with rings going out
    const x = 950, y = 462;
    for (let i = 0; i < 2; i++) { const u = (t + .35 + i * .5) % 1; layer((1 - u) * .9, () => disc(x, y, 34 + u * 58, null, C.good, 7)); }
    g.beginPath(); g.moveTo(x, y + 92); g.quadraticCurveTo(x - 46, y + 34, x - 46, y); g.arc(x, y, 46, Math.PI, 0); g.quadraticCurveTo(x + 46, y + 34, x, y + 92); g.closePath(); g.fillStyle = C.good; g.fill();
    disc(x, y, 18, "#fff");
  }
  CLIP({ n: 4, title: "Additional data sources", voice: "Additional data sources.m4a", from: .9, to: 7.8, draw(v) {
    layer(ease(v, 2.35, 2.6) * (1 - ease(v, 4.2, 4.35)), () => text("GPS alone wasn’t enough", 540, 385, 76, C.ink, "center"));
    layer(ease(v, 4.35, 4.55), () => text("So I added more data", 540, 385, 76, C.ink, "center"));
    SOURCES.forEach(s => {
      const a = [s.x + W / 2, TOP], d = Math.hypot(a[0] - 540, a[1] - 790), b = [mix(540, a[0], R / d), mix(790, a[1], R / d)];
      const u = ease(v, s.at + .1, joined(s)); if (!u) return;
      path([a, [mix(a[0], b[0], u), mix(a[1], b[1], u)]], C.good, 11);
      if (v > joined(s)) for (let j = 0; j < 2; j++) { const q = ((v - joined(s)) * 1.2 + j * .5) % 1; layer(Math.sin(q * Math.PI), () => disc(mix(a[0], b[0], q), mix(a[1], b[1], q), 13, "#fff")); }
    });
    g.save(); g.translate(DX, DY); scene(v); pings(v); busSide(740, GROUND, 420, ""); text("Bus GPS", CX, 845, 76, C.ink, "center");
    // ring: one third lights up per source
    const third = Math.PI * 2 / 3;
    SOURCES.forEach((s, i) => {
      const mid = [Math.PI * 5 / 6, Math.PI * 1.5, Math.PI / 6][i], u = ease(v, joined(s) - .04, joined(s) + .24);
      g.lineWidth = 8; g.strokeStyle = "#55595e"; g.lineCap = "butt"; g.setLineDash([18, 16]); g.beginPath(); g.arc(CX, CY, R, mid - third / 2, mid + third / 2); g.stroke(); g.setLineDash([]);
      if (u > 0) { g.lineWidth = 12; g.strokeStyle = C.good; g.beginPath(); g.arc(CX, CY, R, mid - u * third / 2, mid + u * third / 2); g.stroke(); }
    });
    g.restore();
    SOURCES.forEach((s, i) => {
      const k = v - s.at, cx = s.x + W / 2;
      layer(ease(v, 4.2 + i * .06, 4.4 + i * .06), () => { box(s.x, TOP, W, H, 28, C.panel, "#44474a", 4); if (k <= 0) text("+", cx, TOP + 200, 120, "#55595e", "center", 400); });
      if (k > 0) layer(ease(k, 0, .12), () => scaled(cx, TOP + H / 2, .8 + .2 * pop(k, 0, .3), () => {
        box(s.x, TOP, W, H, 28, C.panel, v > joined(s) ? C.good : "#44474a", 5);
        scaled(cx, TOP + 140, .8, () => s.art(cx, TOP + 140, k)); text(s.label, cx, TOP + 290, 52, C.ink, "center");
      }));
    });
  } });
}
