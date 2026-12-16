"use strict";
{
  /* "After the data analysis, I trained a model which predicts delays in real time, and when something looks wrong,
     an AI agent finds the likely cause and suggests a fix."
     Demo of the real application: second 33 to 45 of simulation/monitoring_simulation.mp4. build.py renders that part again from
     simulation/index.html in double resolution (parts/demo/*.jpg), so the close-up stays sharp. Nothing in the picture is redrawn here:
     the window shows the whole dashboard, the close-up below enlarges the framed part of the same frame. */
  const SW = 1920, SH = 1080, WX = 60, WW = 960, BAR = 58, WY = 425, WH = WW * SH / SW, LY = WY + BAR + WH + 34, LH = 530;
  // [second in the voice recording, second in the simulation video]: the recording is slowed down where the agent works
  const PACE = [[.4, 33], [2.75, 36.6], [3.5, 38.4], [5.9, 40.6], [6.3, 41.0], [8.0, 42.1], [9.3, 43.3], [13.2, 45]];
  const simAt = v => { let i = 1; while (i < PACE.length - 1 && PACE[i][0] < v) i++; const [a, b] = [PACE[i - 1], PACE[i]]; return mix(a[1], b[1], clamp((v - a[0]) / (b[0] - a[0]))); };
  // close-up: second it starts, centre and width in dashboard pixels, frame colour
  const SHOTS = [
    { at: 0, x: 569, y: 538, w: 1090, color: C.ink2 },                 // the map
    { at: 3.1, x: 1434, y: 248, w: 590, color: C.good },                // predictions per bus
    { at: 6.15, x: 500, y: 425, w: 420, color: C.warn },                // blocked road
    { at: 7.95, x: 1513, y: 812, w: 766, color: C.blue },               // the agent's 13 steps
    { at: 9.3, x: 1614, y: 762, w: 560, color: C.warn, row: [1343, 771, 541, 24] },  // step 5: root cause
    { at: 11.2, x: 1614, y: 838, w: 560, color: C.good, row: [1343, 867, 541, 24] }, // step 9: recommended action
  ];
  const TITLES = [
    { at: .5, s: "12 recorded Zurich buses" }, { at: 2.85, s: "Predicts delays in real time" }, { at: 6.25, s: "Something looks wrong", color: C.warn },
    { at: 8.05, s: "An AI agent investigates" }, { at: 9.4, s: "Likely cause: road blocked", color: C.warn }, { at: 11.35, s: "Fix: notify passengers", color: "#35c74b" },
  ];
  const frames = {};
  function frameFor(v) { // one picture per video frame
    const n = clamp(Math.round((v - .4) * 30), 0, 383), f = frames[n] || (frames[n] = Object.assign(new Image(), { src: `parts/demo/${String(n).padStart(4, "0")}.jpg` }));
    delete frames[n - 40]; return f;
  }
  window.demo = { times: Array.from({ length: 384 }, (_, n) => simAt(n / 30 + .4)), load: async v => { await frameFor(v).decode(); } };

  function camera(v) {
    let i = SHOTS.length - 1; while (SHOTS[i].at > v) i--;
    const b = SHOTS[i], a = SHOTS[i - 1] || b, p = ease(v, b.at, b.at + .5), w = a.w * (b.w / a.w) ** p; // even zoom speed
    return { x: mix(a.x, b.x, p), y: mix(a.y, b.y, p), w, h: w * LH / WW, color: p > .5 ? b.color : a.color, shot: b, p };
  }
  function pointer(x, y, press) {
    scaled(x, y, 1 - press * .18, () => {
      g.beginPath(); [[0, 0], [0, 43], [10, 34], [17, 50], [25, 47], [18, 31], [32, 31]].forEach(([a, b], i) => g[i ? "lineTo" : "moveTo"](x + a, y + b)); g.closePath();
      g.fillStyle = "#fff"; g.strokeStyle = "#101112"; g.lineWidth = 5; g.lineJoin = "round"; g.stroke(); g.fill();
    });
  }
  CLIP({ n: 5, title: "Anomaly detection", voice: "Anomaly detection.m4a", from: .4, to: 13.2, draw(v) {
    const img = frameFor(v), ready = img.complete && img.naturalWidth, k = ready ? img.naturalWidth / SW : 1, c = camera(v), s = WW / SW;
    g.imageSmoothingQuality = "high";
    TITLES.forEach((t, i) => layer(ease(v, t.at, t.at + .18) * (TITLES[i + 1] ? 1 - ease(v, TITLES[i + 1].at - .18, TITLES[i + 1].at) : 1), () => fitText(t.s, 540, 370, 76, 960, t.color || C.ink, "center")));
    // the application window
    const wy = WY + BAR;
    box(WX, WY, WW, BAR + WH, 20, "#2a2d30"); ["#ff5f57", "#febc2e", "#28c840"].forEach((col, i) => disc(WX + 32 + i * 32, WY + BAR / 2, 10, col));
    text("Bus monitoring demo", 540, WY + 41, 34, C.ink2, "center");
    g.save(); g.beginPath(); g.roundRect(WX, wy, WW, WH, [0, 0, 20, 20]); g.clip(); g.fillStyle = C.page; g.fillRect(WX, wy, WW, WH); if (ready) g.drawImage(img, WX, wy, WW, WH);
    // everything outside the framed part steps back
    const r = [WX + (c.x - c.w / 2) * s, wy + (c.y - c.h / 2) * s, c.w * s, c.h * s];
    layer(.22, () => { g.beginPath(); g.rect(WX, wy, WW, WH); g.roundRect(...r, 8); g.fillStyle = "#000"; g.fill("evenodd"); });
    g.restore(); box(WX, WY, WW, BAR + WH, 20, null, "#55595e", 3); box(...r, 8, null, c.color, 5);
    // the close-up
    g.save(); g.beginPath(); g.roundRect(WX, LY, WW, LH, 24); g.clip(); g.fillStyle = C.page; g.fillRect(WX, LY, WW, LH);
    if (ready) g.drawImage(img, (c.x - c.w / 2) * k, (c.y - c.h / 2) * k, c.w * k, c.h * k, WX, LY, WW, LH);
    if (c.shot.row) { // the step that is being spoken about
      const z = WW / c.w, [x, y, w, h] = c.shot.row, q = ease(c.p, .7, 1), R = [WX + (x - 8 - c.x + c.w / 2) * z, LY + (y - 5 - c.y + c.h / 2) * z, (w + 10) * z, (h + 10) * z];
      layer(q * .62, () => { g.beginPath(); g.rect(WX, LY, WW, LH); g.roundRect(...R, 12); g.fillStyle = "#000"; g.fill("evenodd"); });
      layer(q, () => box(...R, 12, null, c.color, 5));
    }
    g.restore(); box(WX, LY, WW, LH, 24, null, c.color, 6);
    // the cursor opens each close-up with a click
    const next = SHOTS.findIndex(q => q.at > v), to = SHOTS[next < 0 ? SHOTS.length - 1 : next], from = SHOTS[(next < 0 ? SHOTS.length : next) - 1], m = next < 0 ? 0 : ease(v, to.at - .7, to.at - .12);
    const spot = q => q.row ? [q.row[0] + 330, q.row[1] + 14] : [q.x + 40, q.y + 20], A = spot(from), B = spot(to), click = clamp(1 - Math.abs(v - (v - from.at < .3 ? from.at : to.at) + .02) / .12);
    const px = WX + mix(A[0], B[0], m) * s, py = wy + mix(A[1], B[1], m) * s, since = v - from.at;
    if (from.at > 0 && since < .45) layer(1 - since / .45, () => disc(px, py, 12 + since * 110, null, "#fff", 5));
    layer(ease(v, 1.6, 1.9), () => pointer(px, py, click));
  } });
}
