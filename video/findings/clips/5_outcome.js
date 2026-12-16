"use strict";
{
  // Illustrative signal, not data: steady waves, one odd pattern at HX spotted early, and (dashed) what it could have grown into.
  const LY = 660, HX = 820, R = 88, ROAD = 934, CARD = { x: 1160, w: 700, h: 236, y: [290, 547, 804] };
  const ARRIVE = [3.4, 3.6, 3.8];
  const wave = (x, t, odd) => LY + 9 * Math.sin(x / 34 - t * 3) - odd * 46 * Math.exp(-(((x - HX) / 34) ** 2)) * Math.cos((x - HX) / 11);
  const strip = (a, b, f, step = 4) => { const pts = []; for (let x = a; x < b; x += step) pts.push([x, f(x)]); pts.push([b, f(b)]); return pts; };
  const branch = (i, p) => { // from the ring to card i
    const a = [HX + R, LY], b = [CARD.x, CARD.y[i] + CARD.h / 2], m = (a[0] + b[0]) / 2, q = 1 - p;
    return [q ** 3 * a[0] + 3 * q * q * p * m + 3 * q * p * p * m + p ** 3 * b[0], (q ** 3 + 3 * q * q * p) * a[1] + (3 * q * p * p + p ** 3) * b[1]];
  };

  function ambulance(x, y, t) { // centre x, ground y
    const blink = Math.sin(t * 12) > 0;
    box(x - 34, y - 148, 44, 20, 8, blink ? C.blue : "#1d4d7c");
    if (blink) for (const [dx, dy] of [[-62, -14], [-12, -34], [38, -14]]) path([[x - 12 + dx * .65, y - 146 + dy * .65], [x - 12 + dx, y - 146 + dy]], C.blue, 6);
    g.beginPath(); g.moveTo(x + 36, y - 100); g.lineTo(x + 70, y - 100); g.lineTo(x + 94, y - 60); g.lineTo(x + 100, y - 22); g.lineTo(x + 36, y - 22); g.closePath(); g.fillStyle = "#d6d8da"; g.fill();
    box(x - 100, y - 130, 144, 110, 12, "#f2f2f2");
    g.beginPath(); g.moveTo(x + 52, y - 90); g.lineTo(x + 66, y - 90); g.lineTo(x + 82, y - 60); g.lineTo(x + 52, y - 60); g.closePath(); g.fillStyle = "#12202e"; g.fill();
    g.fillStyle = C.warn; g.fillRect(x - 100, y - 48, 198, 13);
    g.fillStyle = C.blue; g.fillRect(x - 37, y - 116, 18, 54); g.fillRect(x - 55, y - 98, 54, 18);
    for (const k of [-58, 58]) { disc(x + k, y - 18, 22, "#0b0c0d", "#6b6f73", 3); disc(x + k, y - 18, 8, "#8b8e91"); }
  }
  function offices(x, y, t, at) {
    box(x - 92, y - 112, 88, 112, 6, "#55595e"); box(x - 10, y - 172, 102, 172, 6, "#7b8187");
    const pane = (px, py, i) => box(px, py, 18, 20, 3, t > at + .25 + i * .05 ? C.warn : "#12202e");
    for (let r = 0; r < 3; r++) for (let c = 0; c < 2; c++) pane(x - 74 + c * 34, y - 94 + r * 32, r * 2 + c);
    for (let r = 0; r < 4; r++) for (let c = 0; c < 3; c++) if (r < 3 || c !== 1) pane(x + 4 + c * 29, y - 154 + r * 32, 3 + r * 2 + c);
    box(x + 29, y - 52, 26, 52, 3, "#12202e");
    path([[x - 102, y], [x + 102, y]], "#8b8e91", 6);
  }
  function phone(x, y, t, at) {
    const k = t - at - .3, sw = k > 0 && k < 1 ? Math.sin(k * 34) * .22 * (1 - k) : 0;
    box(x - 56, y - 186, 112, 190, 20, "#0b0c0d", "#8b8e91", 5); box(x - 43, y - 166, 86, 150, 8, "#22272c");
    g.save(); g.translate(x, y - 124); g.rotate(sw); // bell
    disc(0, 64, 10, C.warn); disc(0, -2, 7, C.warn);
    g.beginPath(); g.moveTo(-34, 54); g.quadraticCurveTo(-24, 44, -24, 22); g.arc(0, 22, 24, Math.PI, 0); g.quadraticCurveTo(24, 44, 34, 54); g.closePath(); g.fillStyle = C.warn; g.fill();
    g.restore();
    for (const s of [-1, 1]) for (const r of [0, 1]) layer(ease(t, at + .25 + r * .1, at + .4 + r * .1), () => {
      g.beginPath(); const mid = s > 0 ? 0 : Math.PI; g.arc(x + s * 46, y - 92, 28 + r * 20, mid - .6, mid + .6); g.lineWidth = 7; g.lineCap = "round"; g.strokeStyle = C.warn; g.stroke();
    });
  }
  const GROUPS = [
    [["First", "responders"], (x, y, t) => ambulance(x, y, t)],
    [["Third-party", "companies"], (x, y, t) => offices(x, y, t, ARRIVE[1])],
    [["Passenger", "notification", "systems"], (x, y, t) => phone(x, y, t, ARRIVE[2])],
  ];

  CLIP({ n: 5, file: "5_outcome.mp4", title: "Outcome", dur: 6, draw(t) {
    heading("Outcome", t);
    const odd = ease(t, 1.85, 2.25), right = 1 - ease(t, 2.9, 3.2), drawn = mix(60, 1860, ease(t, .3, 1.35));

    // the two statements
    layer(ease(t, .3, .55) * (1 - ease(t, 1.6, 1.75)), () => text("Every bus is a probe", 120, 360, 128));
    layer(ease(t, 1.75, 2.0), () => ["Recognize patterns", "before they become", "a bigger problem"].forEach((s, i) => text(s, 120, 290 + i * 94, 80)));

    // road and buses; those on the right make room for the three groups
    path([[60, ROAD + 6], [1080, ROAD + 6]], "#4b4f53", 10); layer(right, () => path([[1080, ROAD + 6], [1860, ROAD + 6]], "#4b4f53", 10));
    for (let i = 0; i < 6; i++) {
      const cx = 220 + i * 297 + (t - 2) * 12, hot = i === 2 ? odd : 0, on = .35 + i * .13, color = hot > .5 ? C.warn : C.good;
      layer(ease(t, on - .15, on + .1) * (i > 2 ? right : 1), () => {
        busSide(cx - 120, ROAD, 240, "", hot > .5 ? "#c98c0c" : C.blue);
        // signals rise from the roof to the line
        for (let k = 0; k < 3; k++) { const u = (((t - on) * .9 + k / 3) % 1 + 1) % 1; if (t > on + k * .37) layer(Math.sin(u * Math.PI) * (i > 2 ? 1 - odd : 1), () => disc(cx, mix(ROAD - 104, LY + mix(14, R + 12, hot), u), 9, color)); }
      });
    }

    // the signal: steady, one odd pattern, and what it could grow into
    const stop = mix(1860, HX + R, ease(t, 1.95, 2.3)), end = Math.min(drawn, stop);
    if (end > 64) path(strip(60, end, x => wave(x, t, odd)), C.good, 9);
    if (drawn < 1858 && drawn > 64) disc(drawn, wave(drawn, t, 0), 15, C.good);
    if (odd > 0) layer(odd, () => path(strip(HX - 66, HX + 66, x => wave(x, t, odd), 2), C.warn, 12));
    const ghost = mix(HX + R + 20, 1850, ease(t, 2.2, 2.85)), growth = x => LY - 20 * Math.exp((x - 940) / 460) * Math.sin((x - 928) / 34);
    if (t > 2.2) layer(right, () => path(strip(HX + R + 20, ghost, growth), C.ink2, 7, [3, 19]));
    const ring = pop(t, 2.05, .4);
    if (t > 2.4) { const u = ((t - 2.4) % 1.2) / 1.2; layer((1 - u) * .6, () => disc(HX, LY, R + u * 34, null, C.warn, 6)); }
    scaled(HX, LY, ring, () => disc(HX, LY, R, null, C.warn, 9));

    // early warning splits into three paths
    layer(ease(t, 3.0, 3.3), () => text("Who it could help", CARD.x, 250, 66));
    GROUPS.forEach(([label, icon], i) => {
      const at = ARRIVE[i], p = ease(t, at - .35, at + .05), y = CARD.y[i], cy = y + CARD.h / 2;
      if (p > 0) { const pts = []; for (let k = 0; k <= 30; k++) pts.push(branch(i, k / 30 * p)); path(pts, C.warn, 8); if (p < 1) disc(...branch(i, p), 15, C.warn); }
      if (t > at + .1) { const u = ((t - at - .1) % 1) / 1; layer(Math.sin(u * Math.PI), () => disc(...branch(i, u), 13, "#ffe0a0")); }
      const s = pop(t, at, .35);
      layer(clamp(s * 2), () => scaled(CARD.x + CARD.w / 2, cy, mix(.85, 1, s), () => {
        box(CARD.x, y, CARD.w, CARD.h, 26, C.panel, C.warn, 5);
        icon(CARD.x + 142, cy + (i === 0 ? 84 : 88), t);
        label.forEach((l, k) => text(l, CARD.x + 292, cy + 20 + (k - (label.length - 1) / 2) * 68, 60));
      }));
    });

    layer(ease(t, .3, .6), () => { box(120, 974, 190, 64, 32, null, C.ink3, 3); text("concept", 215, 1018, 40, C.ink2, "center", 400); });
  } });
}
