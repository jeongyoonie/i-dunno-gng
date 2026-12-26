// Chapter 6: past the neighbours, into the flat, and out of it by one of three ways. o.ending: unit31, nfa, stay, caller.
export default async (h, o = {}) => {
  const { shots, ending = 'nfa' } = o, pic = n => shots && h.shot('6_' + n), step = async (what, secs, until) => { if (await h.run(secs, until) < 0) throw new Error(what); };
  await step('the lift never opened', 12, "G.phone.task === 'Open the door'");
  await h.run(0.5);
  await pic('lift');
  await h.walk(0.8, -19.2, { straight: true });
  await h.walk(0.6, -12);
  await pic('neighbours');
  await h.face(0.6, 1.4, -20);
  await h.run(0.6);
  await pic('behind_you');
  await h.walk(0.6, -1.3);
  await step('the last of them said nothing', 20, "G.lines.some(l => l.id === 'n5_seventeen')");
  await h.use(/front door/);
  await h.walk(0.6, 1.6);
  await step('the door never shut', 10, "G.save.cp === 'flat'");
  await pic('hall');
  await step('nothing rang', 40, 'G.onHang');
  await pic('three_ways');
  if (ending === 'nfa') {
    await h.key('KeyH');
    await h.run(0.7);
    await pic('hanging_up');
    await h.page.waitForFunction(() => { if (!G.over && !G.level?.quiet) G.tick(1 / 30); return !G.over && G.level?.quiet; }, null, { timeout: 30000 });
    await h.key('KeyH', false);
    await step('it never was morning', 30, 'G.view.fx.fade < 0.02');
    await h.walk(-2, 0);
    await pic('morning');
    await h.walk(3.8, 0);
    await h.use(/notice/);
    await pic('notice');
    await h.page.click('.put');
    await h.walk(12, 0);
    await h.run(6);
    await h.page.waitForFunction(() => { G.tick(1 / 30); return document.querySelector('.calls .red'); }, null, { timeout: 20000 });
    await pic('it_rings');
    await h.page.click('.calls .green');
  } else if (ending === 'unit31') {
    await h.use(/Open the front door/);
    await step('the door never opened', 12, "G.level.officer.clip === 'stand_listen'");
    await pic('open_door');
    await step('he never looked', 12, 'G.level.officer.awake');
    await h.run(1);
    await pic('he_looks');
    await step('no corridor', 30, 'G.player.stoop && G.view.fx.fade < 0.02');
    await pic('unit31');
    await h.walk(0.6, -0.6, { until: 'G.player.frozen' });
    await h.run(1);
    await pic('knock');
    await h.press('KeyE');
    await h.run(0.9);
    await pic('knocking');
  } else {
    await h.use(/Answer/);
    await h.page.waitForFunction(() => { if (!G.over) G.tick(1 / 30); return G.save?.cp === 'lastcall' && !G.over; }, null, { timeout: 30000 });
    await (await import('./last.mjs')).default(h, o);
  }
  await step('it did not end', 60, 'G.over');
  await pic('review_' + ending);
};
