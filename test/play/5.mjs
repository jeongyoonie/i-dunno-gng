// Chapter 5: down the corridor to where the voice is, past the queue, to the desk, and out by the lift.
export default async (h, { shots } = {}) => {
  const pic = n => shots && h.shot('5_' + n), step = async (what, secs, until) => { if (await h.run(secs, until) < 0) throw new Error(what); };
  // the phone dies
  await h.run(3);
  await pic('phone');
  await h.walk(0, -5.6);
  await step('the phone never died', 10, 'G.phone.dead');
  await step('nobody called', 12, "G.lines.some(l => l.id === 'of_5_inhere')");
  await h.run(2.5);
  await pic('in_here');
  await h.walk(-1.6, -14.8);
  await pic('staff_room');
  await h.use(/locker/);
  await h.run(1);
  await pic('locker');
  await h.page.click('.put');
  await h.use(/notice/);
  await h.run(0.5);
  await pic('league');
  await h.page.click('.put');
  await h.walk(-5, -17);
  // past his door, on tiptoe
  await h.walk(-5.6, -21, { crouch: true });
  await h.face(-3, 1.5, -23.2);
  await pic('his_door');
  await h.walk(-5.65, -23.2, { crouch: true });
  await h.face(-2.9, 1.6, -23.2);
  await pic('him_saying_it');
  await h.walk(-5, -28, { crouch: true });
  await h.use(/^Open the door/);
  // the queue
  await h.walk(-5, -29.8, { straight: true });
  await step('no queue', 5, "G.save.cp === 'queue'");
  await h.walk(-4.2, -29.7);
  await h.face(-2.6, 1.5, -30.65);
  await pic('end_of_the_line');
  await h.walk(0.5, -31.5);
  await h.face(-0.2, 1.3, -40);
  await pic('queue');
  await h.walk(0.5, -36);
  await h.face(-0.4, 1.5, -37.5);
  await pic('heads');
  await h.walk(0.5, -42.6);
  await h.face(-0.4, 1.5, -36);
  await pic('look_back');
  await h.face(0, 0.9, -45);
  await step('they are still there', 60, "G.save.cp === 'desk'");
  await h.face(-0.4, 1.5, -36);
  await pic('empty');
  // the call, once more
  await h.use(/headset/);
  await step('it did not begin', 20, 'G.asking');
  await pic('call');
  for (let n = 0; n < 10; n++) await h.reply(0, 90);
  await step('she never asked', 60, "G.asking && G.lines.every(l => l.id !== 'le_c_isthat')");
  if (await h.run(150, '!G.asking') >= 0) throw new Error('it did not wait');
  await pic('is_that_them');
  await h.reply(0);
  await h.reply(0, 90);
  // the log
  await step('no log', 30, "G.save.cp === 'log'");
  await step('the log never ended', 90, 'G.asking');
  await pic('log');
  await h.reply(0);
  await h.use(/form/);
  await h.run(0.5);
  await pic('form');
  await h.page.click('.put');
  // every phone; a pause that is none; the lift
  await step('it did not ring', 30, 'G.falsePause');
  await h.run(3);
  await pic('every_phone');
  await h.js(() => G.pause());
  await h.run(6);
  await pic('on_hold');
  await h.page.click('.held button');
  await h.run(0.4);
  await h.walk(15.8, -43, { run: true, near: 0.5, until: 'G.player.frozen' });
  await h.run(1.5);
  await pic('lift');
  await h.next(6, 40);
};
