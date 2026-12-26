// The last call, from her “Hello?” to the review. Which way it ends depends on how many units were stood down.
export default async (h, { ending, shots } = {}) => {
  const pic = n => shots && h.shot('last_' + n), look = (yaw, pitch) => h.js(([y, p]) => { G.player.yaw = y * Math.PI / 180; G.player.pitch = p * Math.PI / 180; }, [yaw, pitch]);
  const tell = async (want, n = 0) => {
    if (await h.run(90, 'G.asking') < 0) throw new Error(`nobody waited for ${want}`);
    const said = await h.js(n => G.asking.options[n], n);
    if (!want.test(said)) throw new Error(`"${said}" was on offer, not ${want}`);
    if (!await h.js(() => !!G.onHang) && !/headset/.test(said)) throw new Error('there is no way to hang up at ' + want);
    await h.reply(n);
  };
  await h.run(20, 'G.asking');
  await pic('hello');
  if (await h.run(70, '!G.asking') >= 0) throw new Error('she did not wait for you');
  await tell(/here/);
  await tell(/know/, 1);
  await tell(ending === 'stay' ? /sent them away/ : /They are now/);
  await h.run(90, 'G.asking');
  await look(180, -3); await h.run(1); await pic('queue'); await look(0, -7);
  await tell(/stay on/);
  await tell(/Sam/);
  await h.run(90, 'G.asking');
  await pic('he_listens');
  await look(-45, 5); await h.run(0.5); await pic('his_ear'); await look(0, -7);
  await tell(/won't/);
  await h.run(90, 'G.asking');
  await pic('dark');
  await tell(/still here/);
  await h.run(6);
  await pic('all_of_them');
  await tell(/with you/);
  await tell(/isn't/);
  await tell(/see it/);
  if (ending === 'stay') {
    await h.run(8); await pic('light');
    await tell(/still here/);
    await tell(/still here/);
    await look(180, -5); await h.run(1); await pic('they_go');
    await look(-118, -38); await h.run(1); await pic('coat'); await look(0, 3);
    await tell(/still here/);
    await h.run(4); await pic('morning');
  } else {
    await h.run(60, "G.level.actors.some(q => q.clip === 'snap')");
    await h.run(2); await pic('blue');
    await look(-50, 35); await h.run(1); await pic('he_looks_up'); await look(0, 3);
    await tell(/open the door/);
    await h.run(90, 'G.asking');
    await pic('morning_after');
    await tell(/headset/);
  }
  if (await h.run(60, 'G.over') < 0) throw new Error('the call never ended');
  await pic('review');
};
