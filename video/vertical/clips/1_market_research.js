"use strict";
{
  /* "I started with the people, not the data. Online, riders complained about prices, punctuality and not being told what's going on." */
  const X = 60, W = 960, H = 376, PW = 350, PH = 328, GREY = "#6a6f75", SLEEVE = "#55595e";
  const CARDS = [ // at = second in the recording when the theme is spoken; quotes are from market_research.txt
    { y: 392, at: 6.1, title: "Price", lines: ["“It’s very pricey", "to use”"], pic: price },
    { y: 792, at: 6.85, title: "Punctuality", lines: ["“they just pass by", "earlier and you", "miss it”"], pic: missed },
    { y: 1192, at: 7.9, title: "No information", lines: ["“people don’t get", "any information”"], pic: silent },
  ];
  const PACE = .9; // the pictures run at this speed
  const out3 = (t, a, b) => 1 - (1 - clamp((t - a) / (b - a))) ** 3;

  function ticket(x, y, w, h, fill) { // centred on x, y, with a notch on each side
    const l = x - w / 2, r = x + w / 2, n = h * .13;
    g.beginPath(); g.moveTo(l, y - h / 2); g.lineTo(r, y - h / 2); g.lineTo(r, y - n); g.arc(r, y, n, -Math.PI / 2, Math.PI / 2, true);
    g.lineTo(r, y + h / 2); g.lineTo(l, y + h / 2); g.lineTo(l, y + n); g.arc(l, y, n, Math.PI / 2, -Math.PI / 2, true); g.closePath();
    g.fillStyle = fill; g.fill();
    path([[r - w * .24, y - h * .36], [r - w * .24, y + h * .4]], "#8b8e91", 4, [3, 11]);
  }
  // each picture gets k = seconds since its card appeared, and the top left corner of its frame
  function price(k, x, y) {           // coins pile up and lift the ticket
    const base = y + PH - 34, N = 7, up = clamp((k - .3) / 1.1) * N;
    for (const cx of [x + 88, x + 192]) for (let i = 0; i < N; i++) {
      const a = clamp(up - i); if (a <= 0) continue;
      const cy = base - i * 22 - (1 - a) * 22;
      layer(a, () => { box(cx - 46, cy - 20, 92, 20, 8, C.warn); box(cx - 46, cy - 20, 92, 20, 8, null, "#8a5f08", 3); });
    }
    const ty = base - 48 - Math.max(up, .2) * 22;
    ticket(x + 140, ty, 224, 88, "#f2f2f2"); text("CHF", x + 112, ty + 17, 48, "#191919", "center", 700);
    const a = ease(k, .3, .5), tip = mix(base - 60, y + 60, ease(k, .3, 1.4)) + Math.sin(Math.max(0, k - 1.4) * 4) * 8;
    layer(a, () => { path([[x + 304, base - 6], [x + 304, tip]], C.warn, 13); path([[x + 276, tip + 30], [x + 304, tip], [x + 332, tip + 30]], C.warn, 13); });
  }
  function missed(k, x, y) {          // the bus pulls away just before the rider gets there
    const ground = y + PH - 44, go = clamp((k - .3) / 1.1), run = out3(k, .45, 1.45), still = k > 1.4;
    g.fillStyle = "#26292c"; g.fillRect(x, ground, PW, 44);
    const bx = x + mix(-60, 232, go * go * (3 - 2 * go)) + Math.max(0, k - 1.4) * 3;
    path([[x + 176, ground], [x + 176, ground - 218]], "#8b8e91", 8); box(x + 147, ground - 262, 58, 58, 10, C.ink); text("H", x + 176, ground - 217, 44, "#191919", "center", 700);
    busSide(bx, ground, 440, "");
    layer(ease(k, .6, .8) * (1 - ease(k, 1.5, 1.9)), () => [60, 95, 130].forEach((d, i) => path([[bx - 22 - i * 8, ground - d], [bx - 66 - i * 8, ground - d]], C.ink3, 6)));
    person(x + mix(-60, 92, run), ground, 184, GREY, { sleeve: SLEEVE, step: still ? 0 : Math.sin(k * 20) * 1.3 });
    scaled(x + 92, y + 52, pop(k, 1.45, .3), () => text("!", x + 92, y + 72, 74, C.warn, "center", 700));
  }
  function silent(k, x, y) {          // the message arrives empty
    const px = x + 18, py = y + 26, look = ease(k, .9, 1.1);
    bust(x + 260, y + PH, .44, GREY, "#4a3426", -1, 0);
    box(px, py, 148, 276, 22, "#0b0c0d", "#8b8e91", 5); box(px + 12, py + 14, 124, 248, 12, "#26292c");
    const b = pop(k, .3);
    scaled(px + 24, py + 120, b, () => {
      g.beginPath(); g.moveTo(px + 34, py + 110); g.lineTo(px + 28, py + 158); g.lineTo(px + 72, py + 110); g.closePath(); g.fillStyle = "#f2f2f2"; g.fill();
      box(px + 22, py + 44, 104, 80, 16, "#f2f2f2");
    });
    layer(ease(k, .4, .5) * (1 - look), () => { for (let i = 0; i < 3; i++) disc(px + 50 + i * 24, py + 86 - Math.max(0, Math.sin(k * 12 - i * .9)) * 10, 8, C.ink3); });
    scaled(x + 264, y + 80, pop(k, 1.0), () => text("?", x + 264, y + 84, 92, C.warn, "center", 700));
  }
  const CROWD = [[170, 470, "#6a6f75", "#1d1b1a", "#55595e"], [355, 510, C.blue, "#4a3426", "#1f6ab8"], [545, 480, "#7d7365", "#8a8580", "#675e52"], [735, 520, "#4f6d62", "#2b211c", "#405a51"], [915, 465, "#8a5a5a", "#6b3f22", "#6f4747"]];
  function people(v) {                // people in front, then the data table below them is crossed out
    const no = ease(v, 3.0, 3.35);
    layer(1 - no * .72, () => {
      box(X, 1070, W, 430, 24, C.panel, "#44474a", 4);
      for (let r = 0; r < 5; r++) for (let c = 0; c < 5; c++) {
        const a = ease(v, 1.2 + (r + c) * .07, 1.4 + (r + c) * .07), w = [120, 92, 132, 80, 108][(r * 2 + c) % 5];
        layer(a, () => box(X + 36 + c * 184, 1106 + r * 78, w, 34, 8, r ? "#55595e" : C.blue));
      }
    });
    if (no > 0) for (const [w, col] of [[36, C.page], [16, C.warn]]) path([[X + 60, 1450], [X + 60 + 840 * no, 1450 - 330 * no]], col, w);
    g.fillStyle = "#44474a"; g.fillRect(X, 1000, W, 8);
    CROWD.forEach(([x, h, coat, hair, sleeve], i) => {
      const q = pop(v, 1.5 + i * .16, .4), hop = Math.max(0, Math.sin((v - 2.4 - i * .07) * 9)) * 16 * (1 - ease(v, 2.85, 3.0)) * ease(v, 2.4, 2.5);
      scaled(x, 1000, q, () => person(x, 1000 - hop, h, coat, { hair, sleeve, dir: i > 2 ? -1 : 1 }));
    });
    layer(ease(v, 1.9, 2.15), () => text("I started with people,", 540, 385, 84, C.ink, "center"));
    layer(no, () => text("not the data", 540, 478, 84, C.warn, "center"));
  }
  CLIP({ n: 1, title: "Market research", voice: "Market research.m4a", from: .8, to: 10.2, draw(v) {
    if (v < 4.6) { people(v); cover(ease(v, 4.25, 4.5)); }
    layer(ease(v, 4.5, 4.75), () => text("What riders say online", X, 345, 54, C.ink2, "left", 400));
    CARDS.forEach((c, i) => {
      const shell = ease(v, 4.6 + i * .16, 4.9 + i * .16), k = v - c.at, full = ease(k, 0, .22);
      const next = CARDS[i + 1] ? CARDS[i + 1].at : 99, fresh = full * (1 - ease(v, next - .05, next + .2)); // outlined while it is being said
      layer(shell, () => {
        box(X, c.y, W, H, 28, C.panel, C.line); box(X + 24, c.y + 24, PW, PH, 16, C.page);
        layer(fresh, () => box(X, c.y, W, H, 28, null, C.warn, 6));
      });
      if (k > 0) layer(full, () => {
        const x = X + 24, y = c.y + 24, tx = x + PW + 36;
        g.save(); g.beginPath(); g.roundRect(x, y, PW, PH, 16); g.clip(); c.pic(k * PACE, x, y); g.restore();
        fitText(c.title, tx, c.y + 96, 66, 510, C.warn);
        c.lines.forEach((s, j) => fitText(s, tx, c.y + 178 + j * 66, 56, 510));
      });
    });
  } });
}
