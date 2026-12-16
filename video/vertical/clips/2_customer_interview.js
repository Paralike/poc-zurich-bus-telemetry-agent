"use strict";
{
  /* "Then, I interviewed a friend in Zurich. On one 35-minute trip, 15 minutes went on waiting for the train." */
  const X = 60, BW = 22, STEP = (960 - BW) / 34, GY = 1480;
  const out3 = (t, a, b) => 1 - (1 - clamp((t - a) / (b - a))) ** 3;
  const talk = (t, a, b) => t > a && t < b ? Math.abs(Math.sin(t * 11)) : 0;

  function chat(v) {                  // Adam asks, the friend answers
    bust(800, 1570, 1.15, "#55595e", "#1d1b1a", -1, talk(v, 2.0, 2.8));
    bust(290, 1570 + Math.sin(v * 5) * 5, 1.15, C.blue, "#4a3426", 1, talk(v, 3.2, 4.1));
    scaled(800, 1030, pop(v, 1.95, .35), () => {
      g.beginPath(); g.moveTo(700, 560); g.lineTo(800, 1010); g.lineTo(840, 560); g.closePath(); g.fillStyle = "#26292c"; g.fill();
      box(140, 350, 880, 260, 56, "#26292c"); text("What have you noticed", 580, 462, 74, C.ink, "center"); text("about punctuality?", 580, 556, 74, C.ink, "center");
    });
    scaled(290, 1030, pop(v, 3.15, .35), () => {
      g.beginPath(); g.moveTo(230, 840); g.lineTo(290, 1010); g.lineTo(370, 840); g.closePath(); g.fillStyle = "#1f5f9e"; g.fill();
      box(60, 690, 590, 180, 56, "#1f5f9e"); for (let i = 0; i < 3; i++) disc(275 + i * 80, 785 - Math.max(0, Math.sin(v * 9 - i * .9)) * 22, 21, "#fff");
    });
    layer(ease(v, 3.15, 3.4), () => { box(80, 1470, 420, 84, 42, C.page); text("friend in Zurich", 290, 1529, 52, C.ink, "center"); });
    layer(ease(v, 2.6, 2.8), () => { box(700, 1470, 200, 84, 42, C.page); text("me", 800, 1529, 52, C.ink, "center"); });
  }
  function trip(v) {                  // 35 blocks, one per minute; the last 15 turn amber while the friend waits
    const waiting = v < 6.5 ? 0 : Math.min(15, 1 + Math.floor((v - 6.5) / .055));
    layer(ease(v, 5.05, 5.3), () => text("35-minute trip", X, 420, 120, C.ink, "left", 700));
    for (let i = 0; i < 35; i++) {
      const a = pop(v, 5.1 + i * .02, .25), x = X + i * STEP, on = i >= 20 && i - 20 < waiting;
      scaled(x + BW / 2, 545, a, () => box(x, 480, BW, 130, 6, on ? C.warn : waiting ? "#4b4f53" : "#b9bcbf"));
    }
    if (waiting) layer(ease(v, 6.45, 6.6), () => { path([[X + 20 * STEP, 650], [X + 960, 650]], C.warn, 8); text(`${waiting} min waiting`, 1020, 775, 120, C.warn, "right", 700); });
    // the platform
    g.fillStyle = "#1c1e20"; g.fillRect(0, GY, VW, VH - GY); g.fillStyle = "#44474a"; g.fillRect(0, GY, VW, 8);
    const bx = mix(-620, -190, out3(v, 4.75, 5.6)), walk = ease(v, 5.6, 6.4), turn = ease(v, 6.5, 8.1), still = v > 6.4, cx = 560, cy = 990;
    g.fillStyle = "#6b6f73"; g.fillRect(cx - 9, cy + 120, 18, GY - cy - 120);
    disc(cx, cy, 128, "#f2f2f2", "#6b6f73", 11);
    if (turn > 0) { g.beginPath(); g.moveTo(cx, cy); g.arc(cx, cy, 114, -Math.PI / 2, -Math.PI / 2 + turn * Math.PI / 2); g.closePath(); g.fillStyle = C.warn; g.fill(); }
    for (let i = 0; i < 12; i++) { const a = i * Math.PI / 6; path([[cx + Math.cos(a) * 96, cy + Math.sin(a) * 96], [cx + Math.cos(a) * 111, cy + Math.sin(a) * 111]], "#191919", 7); }
    const ma = turn * Math.PI / 2 - Math.PI / 2, ha = (8 + turn * .25) * Math.PI / 6 - Math.PI / 2;
    path([[cx, cy], [cx + Math.cos(ha) * 60, cy + Math.sin(ha) * 60]], "#191919", 13); path([[cx, cy], [cx + Math.cos(ma) * 92, cy + Math.sin(ma) * 92]], "#191919", 9);
    layer(ease(v, 5.5, 5.65), () => person(mix(240, 560, walk), GY, 340, C.blue, { step: still ? 0 : Math.sin(v * 16), tap: still && v < 8.1 ? Math.max(0, Math.sin(v * 11)) : 0, watch: v > 6.9 && v < 8.0, dir: 1 }));
    busSide(bx, GY, 600, "");
    const tr = out3(v, 7.95, 8.6); if (tr > 0) train(mix(1120, 730, tr), GY);
  }
  CLIP({ n: 2, title: "Customer interview", voice: "Customer interview.m4a", from: 1.1, to: 9.1, draw(v) {
    if (v < 4.7) { chat(v); cover(ease(v, 4.4, 4.65)); } else { trip(v); cover(1 - ease(v, 4.7, 4.9)); }
  } });
}
