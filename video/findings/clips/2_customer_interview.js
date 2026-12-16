"use strict";
{
  // 0.0-2.6 the chat, 2.6-4.7 the 15-minute wait as a picture, 4.7-7.0 the finding and Adam's takeaway.
  // Same casting as video/index.html: the friend is the blue figure on the left, Adam the grey one on the right.
  const BUBBLE = "#26292c", SOFT = "#d2d3d5", FRIEND = [C.blue, "#4a3426"], ADAM = ["#55595e", "#1d1b1a"];
  const out3 = (t, a, b) => 1 - (1 - clamp((t - a) / (b - a))) ** 3;
  const talk = (t, a, b) => t > a && t < b ? Math.abs(Math.sin(t * 11)) : 0;

  function bubble(x, y, w, h, tail, fill = BUBBLE) {
    g.beginPath(); tail.forEach((p, i) => g[i ? "lineTo" : "moveTo"](...p)); g.closePath(); g.fillStyle = fill; g.fill();
    box(x, y, w, h, 48, fill);
  }
  function runs(parts, x, y, size) { // one line in several colours
    for (const [s, color] of parts) { text(s, x, y, size, color, "left", 600); x += g.measureText(s).width; }
  }

  function chat(t) {
    bust(1640, 1090, 1, ...ADAM, -1, talk(t, .3, 1.15));
    text("Adam", 1420, 1010, 54, C.ink, "right");
    scaled(1620, 600, pop(t, .15, .35), () => {
      bubble(650, 215, 1170, 250, [[1480, 440], [1600, 590], [1620, 440]]);
      text("“Can you describe a time", 710, 322, 74, SOFT); text("when a disruption occurred…?”", 710, 418, 74, SOFT);
    });
    layer(ease(t, .2, .5), () => text("a friend in Zurich", 520, 1010, 54, C.ink));
    const dots = ease(t, .75, .9) * (1 - ease(t, 1.1, 1.2));
    layer(dots, () => { for (let i = 0; i < 3; i++) disc(570 + i * 56, 720 - Math.max(0, Math.sin(t * 9 - i * .9)) * 16, 15, C.ink2); });
    scaled(450, 760, pop(t, 1.15, .35), () => {
      bubble(520, 545, 990, 190, [[560, 660], [440, 770], [680, 720]], "#1f5f9e");
      text("“It’s usually small stuff.”", 1015, 670, 84, "#fff", "center");
    });
    cover(ease(t, 2.5, 2.75)); // the friend and the heading are drawn on top, so they stay
  }

  function picture(t) {
    const scene = ease(t, 2.7, 3.0), GY = mix(985, 850, ease(t, 4.6, 5.0)); // ground line
    layer(scene, () => {
      g.fillStyle = "#44474a"; g.fillRect(60, GY, 1800, 8);
      const front = mix(-40, 610, out3(t, 2.7, 3.4)), nose = mix(1960, 1330, out3(t, 3.75, 4.45));
      const wait = clamp((t - 3.4) / .95), min = Math.min(15, Math.floor(wait * 15.01)), bar = mix(640, 1300, wait);
      // the gap between the two
      layer(ease(t, 3.4, 3.5), () => {
        layer(.16, () => { g.fillStyle = C.warn; g.fillRect(640, GY - 262, bar - 640, 262); });
        path([[640, GY - 262], [bar, GY - 262]], C.warn, 14);
        path([[640, GY - 282], [640, GY - 242]], C.warn, 14); path([[bar, GY - 282], [bar, GY - 242]], C.warn, 14);
        text(min + " min", 970, GY - 304, 120, C.warn, "center", 700);
      });
      layer(ease(t, 3.25, 3.45), () => person(970, GY, 232, C.blue, { tap: t > 3.5 ? Math.max(0, Math.sin(t * 11)) : 0, dir: 1 }));
      busSide(front - 620, GY, 620, "");
      scaled(nose, GY, .92, () => train(nose, GY));
    });
  }

  function quotes(t) {
    // the friend shrinks into the corner and keeps talking
    const m = ease(t, 2.5, 2.9), swap = ease(t, 4.78, 4.95);
    bust(mix(290, 245, m), mix(1090, 385, m), mix(1, .4, m), ...FRIEND, 1, Math.max(talk(t, 1.2, 2.2), talk(t, 2.9, 4.2), talk(t, 4.8, 5.8)));
    layer(ease(t, 2.88, 3.05), () => text("a friend in Zurich", 245, 435, 42, C.ink, "center"));
    scaled(440, 320, pop(t, 2.7, .35), () => {
      bubble(470, 212, 1270, 220, [[500, 270], [385, 325], [500, 350]], "#1f5f9e");
      layer(1 - ease(t, 4.65, 4.78), () => {
        runs([["“…", "#fff"], ["15 of those minutes", C.warn], [" were", "#fff"]], 540, 306, 88); text("just waiting at the station…”", 540, 400, 88, "#fff");
      });
      layer(swap, () => { text("“…the connections", 540, 306, 88, "#fff"); text("aren’t always optimized.”", 540, 400, 88, "#fff"); });
    });
  }

  function takeaway(t) {
    const a = ease(t, 4.95, 5.15), dx = (1 - out3(t, 4.95, 5.25)) * 60;
    layer(a, () => {
      bust(245 - dx, 1080, .42, ...ADAM, 1, 0);
      text("Adam’s takeaway", 470 + dx, 926, 46, C.ink2);
      text("Small delays, long waits", 466 + dx, 1030, 108, C.ink, "left", 700);
    });
  }

  CLIP({ n: 2, file: "2_customer_interview.mp4", title: "Customer interview", dur: 7, draw(t) {
    if (t < 2.8) chat(t);
    if (t > 2.65) picture(t);
    quotes(t);
    if (t > 4.9) takeaway(t);
    heading("Customer interview", t);
  } });
}
