// Chapter 3 as somebody plays it the first time: out of the tower, past the telephone, to the garages and back, and under the road.
const him = "G.level.actors.find(a => a.name === 'officer')";

export default async (h, { shots } = {}) => {
  const pic = n => shots && h.shot('3_' + n), is = js => h.js(c => new Function('return ' + c)(), js);
  const must = async (js, why) => { if (!(await is(js))) throw Error(why); };
  // out into the fog
  await h.run(8, 'G.asking');
  await pic('gate');
  await h.reply(0);
  await h.walk(0, -6);
  await pic('fog');
  await h.run(2);
  await h.walk(0.4, -13.8);
  await h.run(1);
  await must('G.view.heroes[0].intensity > 200', 'the tower is still dark');
  await pic('shadow');
  await h.face(0, 7, 0);
  await h.run(1.2);
  await pic('tower');
  // the telephone
  await h.walk(0.3, -20.8);
  await h.walk(3.2, -32.1);
  await h.use(/Answer the phone/, { secs: 20 });
  await pic('box');
  if (await h.run(60, "G.save.cp === 'box' && !G.player.frozen") < 0) throw Error('she never lets go of you');
  await h.walk(0.8, -33);
  await h.walk(0, -43.8);
  await h.run(1.5);
  await h.face(0.8, 1.4, -33.2);
  await h.run(0.6);
  await pic('queue');
  await h.run(2);
  await h.run(12, '!G.opTalking');              // her voice carries seven metres: wait for the end of it
  // the playground, on tiptoe
  await h.walk(-2.4, -48.5, { crouch: true });
  await pic('playground');
  await h.walk(-2.4, -56, { crouch: true });
  await must('G.player.health === 1', 'creeping past them was not enough');
  await h.walk(0, -67.4);
  await must("G.save.cp === 'garages'", 'the chain was never seen');
  await h.walk(0, -68.6);
  await h.use(/Open the gate/);
  await h.run(8);
  await pic('chain');
  // the garages
  await h.walk(5, -62.5);
  await h.walk(14, -59.4);
  await pic('garages');
  await h.walk(24.4, -58.7, { crouch: true });
  await h.walk(27.6, -62.4);
  await pic('twelve');
  await h.walk(27.2, -68.5);
  await pic('sheet');
  await h.use(/Take the bolt cutters/);
  if (await h.run(5, 'G.lightHealth === 0') < 0) throw Error('the door never came down');
  await h.run(1);
  await h.walk(27.7, -65.4);
  await h.face(27.9, 0.75, -64.6);
  await pic('shut');
  await h.key('KeyE', true);
  if (await h.run(6, "G.phone.task.startsWith('Go through')") < 0) throw Error('the door does not lift');
  await h.key('KeyE', false);
  await h.run(0.4);
  // back to the chain, between open doors
  await h.walk(27.4, -61.5, { run: true, straight: true });
  await h.walk(23, -60);
  await pic('open');
  await h.walk(13.6, -60, { run: true });
  await h.run(1.5);
  await h.walk(0, -68.6);
  await h.face(0, 1.1, -70.2);
  await h.key('KeyE', true);
  await h.run(2.2);
  await h.key('KeyE', false);
  await h.run(3);
  await pic('open_gate');
  await h.walk(0, -73.2, { straight: true });
  if (await h.run(3, "G.save.cp === 'underpass'") < 0) throw Error('not in the underpass');
  // forty metres
  await h.run(4);
  await pic('dark');
  await h.walk(0, -82.3, { straight: true });
  await pic('one');
  await h.walk(0, -86.6, { straight: true });
  await h.run(1);
  await must(`${him}.obj.visible`, 'nobody got up');
  await pic('two');
  await h.run(3);
  await pic('listen');
  await h.face(0, 0.8, -78);
  await h.run(1);
  await must(`!${him}.obj.visible && G.stats.turnsSomebody === 1`, 'he can be seen, or it did not count');
  await pic('round');
  await h.face(0, 0.8, -100);
  await h.run(1);
  await must(`${him}.obj.visible`, 'he did not come back');
  await h.walk(0, -96, { straight: true });
  await pic('near');
  await h.walk(0, -104.6, { straight: true });
  await pic('his');
  await h.walk(0, -108.7, { straight: true });
  await h.next(4);
};
