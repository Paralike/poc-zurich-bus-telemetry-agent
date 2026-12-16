"use strict";
{
  // four cards in a 2 x 2 grid: a small animated picture on the left, the theme and a short phrase on the right
  const W = 887, H = 376, PW = 350, PH = 328, GREY = "#6a6f75", SLEEVE = "#55595e";
  const CARDS = [
    { x: 60, y: 262, at: .4, title: "Price", lines: ["“It’s very pricey", "to use”"], pic: price },
    { x: 973, y: 262, at: 2.3, title: "Punctuality", lines: ["“they just pass by", "earlier and you", "miss it”"], pic: missed },
    { x: 60, y: 664, at: 4.4, title: "Fare dodging", pic: dodging, count: 1 },
    { x: 973, y: 664, at: 6.4, title: "Customer notification", lines: ["“people don’t get", "any information”"], pic: silent },
  ];
  const PACE = .8; // the pictures and the counter run at this speed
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
  function dodging(k, x, y) {         // riders keep walking past, none with a ticket
    const ground = y + PH - 30, s = pop(k, .3);
    g.fillStyle = "#26292c"; g.fillRect(x, ground, PW, 30);
    for (let i = 0; i < 4; i++) {
      const u = (i * 115 + k * 62) % 460 - 55;
      person(x + u, ground, 156, ["#6a6f75", C.blue, "#7d7365", "#4f6d62"][i], { hair: ["#1d1b1a", "#4a3426", "#8a8580", "#2b211c"][i], sleeve: ["#55595e", "#1f6ab8", "#675e52", "#405a51"][i], step: Math.sin(k * 8 + i * 1.7) * .8 });
    }
    scaled(x + PW / 2, y + 72, s, () => ticket(x + PW / 2, y + 72, 190, 84, "#d2d3d5"));
    const c = ease(k, .55, .8);
    if (c > 0) for (const [w, col] of [[26, C.page], [13, C.warn]]) path([[x + 88, y + 124], [x + mix(88, 262, c), y + mix(124, 20, c)]], col, w);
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

  CLIP({ n: 1, file: "1_market_research.mp4", title: "Market research", dur: 10, draw(t) {
    heading("Market research", t);
    layer(ease(t, .2, .5), () => text("What I found online about Swiss public transport", 164, 232, 46, C.ink2, "left", 400));
    CARDS.forEach((c, i) => {
      const k = t - c.at; if (k <= 0) return;
      const next = CARDS[i + 1] ? CARDS[i + 1].at : 8.4, fresh = 1 - ease(t, next - .1, next + .2); // outlined until the next card arrives
      g.save(); g.translate(0, (1 - out3(k, 0, .35)) * 40);
      layer(ease(k, 0, .25), () => {
        box(c.x, c.y, W, H, 28, C.panel, C.line); layer(fresh, () => box(c.x, c.y, W, H, 28, null, C.warn, 5));
        const x = c.x + 24, y = c.y + 24, tx = x + PW + 34;
        g.save(); g.beginPath(); g.roundRect(x, y, PW, PH, 16); g.fillStyle = C.page; g.fill(); g.clip(); c.pic(k * PACE, x, y); g.restore();
        fitText(c.title, tx, c.y + 78, 46, 450, C.warn);
        if (c.count) {
          const p = ease(k * PACE, .3, 1.5), n = Math.round(1e6 * p);
          text(n.toLocaleString("en-US") + (p === 1 ? "+" : ""), tx, c.y + 182, 88, C.ink);
          text("cases in 2024", tx, c.y + 254, 54, C.ink);
          text("Source: Le News", tx, c.y + 326, 42, C.ink2, "left", 400);
        } else c.lines.forEach((s, i) => fitText(s, tx, c.y + 162 + i * 68, 54, 450));
      });
      g.restore();
    });
  } });
}
