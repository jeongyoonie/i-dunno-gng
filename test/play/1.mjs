// Chapter 1 as somebody plays it the first time.
export default async (h, { shots } = {}) => {
  const pic = n => shots && h.shot('1_' + n), { page } = h;
  // it rings; they decline once
  await h.run(4, "document.querySelector('.calls .red')");
  await pic('ring');
  await page.click('.calls .red');
  await h.run(6, "document.querySelector('.calls .red')");
  await page.click('.calls .green');
  await h.reply(0);
  await h.run(30, "document.querySelector('#who')");
  await page.fill('#who', 'Sam');
  await page.click('.name button');
  await h.reply(1);
  await h.reply(0);
  await h.run(20, "G.save.cp === 'hall' && !G.player.frozen");
  await pic('hall_dark');
  await h.press('KeyF');
  await h.run(1);
  await pic('hall');
  await h.use(/chain/);
  // the spyhole
  for (let i = 0; i < 3; i++) {
    await h.use(/spyhole/, { secs: 60 });
    await h.run(3, 'G.shot && G.view.fx.fade < 0.02');
    await h.run(i === 2 ? 3.4 : 1.4);
    await pic('spyhole_' + (i + 1));
    if (i < 2) await h.reply(1);
  }
  // on hold
  await h.reply(0);
  await h.run(20, 'G.ui.msgT > 0');
  await h.key('KeyQ');
  await h.run(20, "G.save.cp === 'hiding'");
  await h.key('KeyQ', false);
  // the wardrobe
  await h.use(/wardrobe/);
  if (await h.run(90, 'G.level.officer?.clip === "listen" && G.level.officer.pos.x > 2') < 0) throw new Error('he never came to the wardrobe');
  await pic('slats');
  if (await h.run(40, 'G.level.officer.close') < 0) throw new Error('he never listened');
  await h.key('Space');
  await h.run(3);
  await pic('ear_to_the_slats');
  await h.run(12, '!G.level.officer.close');
  await h.key('Space', false);
  await h.run(60, "G.save.cp === 'breathing'");
  // the other one
  await h.run(40, "G.lines.some(l => l.id === 'op_1_holdagain')");
  await h.key('Space');
  await h.run(20, "G.lines.some(l => l.id === 'op_1_getout')");
  await h.key('Space', false);
  await h.js(() => { G.player.light = true; const n = G.level.actors.find(a => a.name === 'neighbour_a'); BOT.face(n.headAt); });
  await pic('company');
  await h.js(() => { G.player.light = false; });
  await h.press('KeyE');
  await h.run(20, "G.save.cp === 'leaving'");
  if (!await h.js(() => G.player.light)) await h.press('KeyF');
  await h.run(2);
  await pic('out');
  await h.walk(0.6, -1.6);
  await h.next(2);
};
