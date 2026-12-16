"use strict";
{
  /* "And the opportunity: early warning for passengers, and live insights for transport agencies."  Illustrative, no measured data. */
  const PX = 60, PW = 960, PH = 430, Y1 = 660, Y2 = 1130;
  function signal(pts, p, v, color) { // line from the bus to a panel
    const len = [0]; for (let i = 1; i < pts.length; i++) len.push(len[i - 1] + Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]));
    const at = q => { const d = q * len.at(-1); let i = 1; while (i < pts.length - 1 && len[i] < d) i++; const k = (d - len[i - 1]) / (len[i] - len[i - 1] || 1); return [mix(pts[i - 1][0], pts[i][0], k), mix(pts[i - 1][1], pts[i][1], k)]; };
    const line = []; for (let i = 0; i <= 80; i++) line.push(at(i / 80 * p)); path(line, color, 10);
    if (p === 1) for (let i = 0; i < 2; i++) { const q = (v * .9 + i * .5) % 1; layer(Math.sin(q * Math.PI), () => disc(...at(q), 12, "#fff")); }
  }
  function panel(v, at, y, color, title, who, whoAt, art) {
    const k = v - at; if (k <= 0) return;
    layer(ease(k, 0, .2), () => scaled(540, y + PH / 2, mix(.92, 1, pop(k, 0, .35)), () => {
      box(PX, y, PW, PH, 30, C.panel, color, 6);
      g.save(); g.beginPath(); g.roundRect(PX + 24, y + 24, 430, PH - 48, 18); g.fillStyle = "#23272b"; g.fill(); g.clip(); art(PX + 24, y + 24, k); g.restore();
      title.forEach((s, i) => text(s, 550, y + 140 + i * 84, 80, color, "left", 700));
      layer(ease(v, whoAt, whoAt + .2), () => who.forEach((s, i) => fitText(s, 550, y + 308 + i * 62, 54, 440)));
    }));
  }
  function passenger(x, y, k) {       // the warning reaches the phone while there is still time
    g.fillStyle = "#3a3f44"; g.fillRect(x, y + 342, 430, 40);
    person(x + 100, y + 342, 270, C.blue, { phone: 1, lit: k > .45 });
    scaled(x + 170, y + 150, pop(k, .45), () => {
      g.beginPath(); g.moveTo(x + 200, y + 130); g.lineTo(x + 172, y + 176); g.lineTo(x + 260, y + 140); g.closePath(); g.fillStyle = "#f2f2f2"; g.fill();
      box(x + 168, y + 22, 248, 128, 22, "#f2f2f2"); box(x + 184, y + 38, 66, 42, 20, C.warn); text("83", x + 217, y + 70, 32, "#191919", "center", 700);
      text("Delay", x + 262, y + 74, 42, "#191919", "left", 700); text("in 10 min", x + 184, y + 130, 44, "#3a3d40");
    });
  }
  function agency(x, y, k) {          // a control-room screen: live lines and delay bars
    box(x + 30, y + 26, 370, 270, 18, "#0b0c0d", "#8b8e91", 6); path([[x + 215, y + 308], [x + 215, y + 342]], "#8b8e91", 22); path([[x + 140, y + 350], [x + 290, y + 350]], "#8b8e91", 16);
    const R = [[[60, 90], [120, 130], [130, 200], [200, 255]], [[60, 220], [130, 200], [190, 120], [215, 60]]];
    R.forEach((r, i) => {
      path(r.map(([a, b]) => [x + a, y + b]), "#55595e", 8);
      const u = (k * .28 + i * .4) % 1 * 3, j = Math.min(2, Math.floor(u)), q = u - j; disc(x + mix(r[j][0], r[j + 1][0], q), y + mix(r[j][1], r[j + 1][1], q), 15, i ? C.warn : C.good, "#0b0c0d", 4);
    });
    for (let i = 0; i < 4; i++) { const h = (70 + 110 * Math.abs(Math.sin(k * 1.1 + i * 1.3))) * ease(k, .1 + i * .1, .5 + i * .1); if (h > 1) box(x + 248 + i * 36, y + 270 - h, 26, h, Math.min(6, h / 2), i === 2 ? C.warn : C.good); }
  }
  CLIP({ n: 6, title: "Market opportunity", voice: "Market opportunity.m4a", from: .7, to: 8.1, draw(v) {
    // one bus, big at first, then it makes room for the two customers
    const m = ease(v, 2.5, 2.95), s = mix(1.75, 1, m), cy = mix(960, 470, m), bw = 400, a = ease(v, 2.8, 3.0), b = ease(v, 4.65, 4.9);
    if (b > 0) signal([[540, 560], [540, 612], [1048, 612], [1048, Y2 + PH / 2], [1020, Y2 + PH / 2]], b, v, C.good);
    if (a > 0) signal([[540, 560], [540, Y1]], a, v, C.warn);
    const bx = mix(-900, 540, 1 - (1 - clamp((v - .7) / .8)) ** 3);
    g.save(); g.translate(bx, cy); g.scale(s, s);
    for (let i = 0; i < 3; i++) { const u = (v * .7 + i / 3) % 1; layer((1 - u) * .8 * ease(v, 1.3, 1.5), () => { g.beginPath(); g.arc(90, -85, 24 + u * 80, -Math.PI * .85, -Math.PI * .15); g.lineWidth = 8; g.strokeStyle = C.good; g.lineCap = "round"; g.stroke(); }); }
    busSide(-bw / 2, 90, bw, "83"); g.restore();
    layer(ease(v, 1.5, 1.75) * (1 - ease(v, 2.4, 2.6)), () => text("One signal, two customers", 540, 1330, 76, C.ink, "center"));
    panel(v, 2.9, Y1, C.warn, ["Early", "warning"], ["for passengers"], 3.75, passenger);
    panel(v, 4.8, Y2, C.good, ["Live", "insights"], ["for transport", "agencies"], 5.8, agency);
  } });
}
