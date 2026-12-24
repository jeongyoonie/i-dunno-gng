// Hand-built SVG art: ART.girl(name, face) and ART.room(mood).
const ART = (() => {
  const INK = '#3d1f3f';
  const p = (d, fill, extra = '') => `<path d="${d}" fill="${fill}"${extra}/>`;
  const line = (d, color = INK, w) => `<path d="${d}" fill="none" stroke="${color}"${w ? ` stroke-width="${w}"` : ''}/>`;
  const flat = (d, fill) => p(d, fill, ' stroke="none"');
  // fill, one shadow, then the outline again so the shadow never spills over it
  const form = (d, fill, shadow, shade) => flat(d, fill) + (shadow ? flat(shadow, shade) : '') + line(d);
  const dot = (x, y, rx, ry, fill, extra = ' stroke="none"') => `<ellipse cx="${x}" cy="${y}" rx="${rx}" ry="${ry}" fill="${fill}"${extra}/>`;

  const SKIN = '#ffe4d6', SKIN_S = '#f5bfb3';
  const BLAZER = '#a08a82', BLAZER_S = '#7e6a68';
  const SKIRT = '#34436f', SKIRT_S = '#27325a';
  const SOCK = '#3a3350', SOCK_S = '#2b2540';

  // sleeve as a fat round stroke, so the hand is always attached
  const arm = d => line(d, INK, 24) + line(d, BLAZER, 16);
  const hand = (x, y) => dot(x, y, 9.5, 9.5, SKIN, '');
  const palm = (x, y) => // open waving hand
    `<g transform="translate(${x} ${y}) rotate(18)">` +
    p('M-8 8C-13 2-19-2-17-7C-14-10-11-6-9-4L-9-15C-9-20-3-20-3-15L-2-19C0-23 5-22 4-17L5-18C9-20 12-17 10-13L11-12C15-13 16-10 14-6C13 2 11 8 6 11Z', SKIN) + '</g>';

  function body(open) {
    const legs =
      form('M77 250H97L95 298H81Z', SOCK, 'M90 250H97L95 298H89Z', SOCK_S) +
      form('M103 250H123L119 298H105Z', SOCK, 'M116 250H123L119 298H113Z', SOCK_S) +
      [['M80 294C70 296 66 303 68 310Q69 312 73 312H94Q97 312 97 308L96 294Z', 'M68 307H97V308Q97 312 94 312H73Q69 312 68 308Z'],
       ['M120 294C130 296 134 303 132 310Q131 312 127 312H106Q103 312 103 308L104 294Z', 'M132 307H103V308Q103 312 106 312H127Q131 312 132 308Z']]
        .map(([d, sole]) => form(d, '#fff8f8', sole, '#f08cae')).join('') +
      line('M75 301Q85 297 95 301M105 301Q115 297 125 301', '#f08cae', 4);
    const skirt =
      form('M74 208H126L142 256Q121 264 100 260Q79 264 58 256Z', SKIRT, 'M112 208H126L142 256Q132 260 121 261Z', SKIRT_S) +
      line('M84 218L74 258M96 220L92 261M108 220L112 261M118 218L130 259', '#1f2848', 2.5);
    const coat = 'M84 146Q72 148 70 160L68 216Q84 221 100 219Q116 221 132 216L130 160Q128 148 116 146Z';
    const torso = form(coat, BLAZER, 'M118 147Q129 150 130 162L132 216Q124 218 116 219Q122 190 118 147Z', BLAZER_S) +
      (open
        ? form('M87 146L84 217Q100 221 116 217L113 146Z', '#fffdfb', 'M107 160L113 150L116 217L109 219Z', '#dcd3e6')
        : form('M87 146L100 184L113 146Z', '#fffdfb') + line('M100 184V218', INK, 3) + dot(106, 196, 2.5, 2.5, INK) + dot(106, 209, 2.5, 2.5, INK)) +
      form('M97 156L84 150Q80 158 85 166L97 162ZM103 156L116 150Q120 158 115 166L103 162Z', '#dc3f55') +
      form('M97 162L91 178L97 176L101 164ZM103 162L109 178L103 176L99 164Z', '#dc3f55') +
      dot(100, 159, 5, 5.5, '#dc3f55', '');
    const neck = flat('M91 132H109V147L100 153L91 147Z', SKIN) + flat('M91 138H109V143Q100 149 91 143Z', SKIN_S) + line('M91 136V147M109 136V147');
    return legs + skirt + neck + torso;
  }

  const FACE = 'M48 84C48 46 70 34 100 34S152 46 152 84C154 122 132 144 100 144S46 122 48 84Z';
  const head = () =>
    dot(49, 104, 8, 11, SKIN, '') + dot(151, 104, 8, 11, SKIN, '') +
    form(FACE, SKIN, 'M140 58C152 72 154 96 147 115C137 136 119 144 100 144C130 134 145 110 140 58Z', SKIN_S);

  function face(f, eye, dark) {
    const blush = (o) => dot(65, 120, 10, 5.5, '#ff7f96', ` stroke="none" opacity="${o}"`) + dot(135, 120, 10, 5.5, '#ff7f96', ` stroke="none" opacity="${o}"`);
    if (f === 'blank')
      return [78, 122].map(x => dot(x, 104, 10.5, 13, dark, '') + line(`M${x - 13} 90H${x + 13}`, INK, 5)).join('') +
        line('M94 126H106', INK, 3.5);
    const open = (x, dx, rx, ry, ir) => {
      const left = x < 100 ? -1 : 1;
      return dot(x, 104, rx, ry, '#fff') +
        dot(x + dx, 105, ir, ir * 1.3, eye) + dot(x + dx, 108, ir * .55, ir * .75, dark) +
        dot(x + dx - 3, 99, ir * .42, ir * .48, '#fff') + dot(x + dx + 3.5, 111, ir * .2, ir * .22, '#fff') +
        line(`M${x + left * (rx + 4)} ${104 - ry * .55}Q${x + left * rx * .7} ${103 - ry * 1.15} ${x} ${103 - ry}Q${x - left * rx * .7} ${104 - ry} ${x - left * rx} ${104 - ry * .5}`, INK, 5);
    };
    const eyes = (...a) => open(78, ...a) + open(122, ...a);
    switch (f) {
      case 'shy': return blush(.85) + line('M58 123L62 116M65 124L69 117M72 123L76 116M124 123L128 116M131 124L135 117M138 123L142 116', '#d9486a', 2) +
        eyes(-4.5, 11, 12, 7.5) +
        line('M91 125Q95 120 99 124T108 123', INK, 3.5);
      case 'sad': return blush(.3) + eyes(0, 11, 12, 8.5) +
        flat('M65 90H92V93L65 103ZM135 90H108V93L135 103Z', SKIN) + line('M65 102Q77 94 91 93M135 102Q123 94 109 93', INK, 5) +
        line('M90 129Q100 119 110 129', INK, 4) +
        p('M66 116Q59 126 63 130Q67 133 70 129Q72 124 66 116Z', '#a9e1ff', ' stroke-width="2"');
      case 'surprised': return blush(.35) + eyes(0, 12, 16, 6) +
        dot(100, 126, 6, 8, '#9c3150', ' stroke-width="3"');
      default: return blush(.55) + eyes(0, 11, 14, 8.5) +
        p('M88 120Q100 124 112 120Q110 134 100 134Q90 134 88 120Z', '#9c3150', ' stroke-width="3.5"') +
        flat('M94 131Q100 126 106 131Q100 134 94 131Z', '#ff8fa0');
    }
  }

  // drawn over the fringe, so the expression survives small sizes
  const BROWS = {
    happy: 'M70 81Q78 77 86 80M114 80Q122 77 130 81',
    shy: 'M69 82Q77 79 87 76M113 76Q123 79 131 82',
    sad: 'M68 85Q79 83 87 75M132 85Q121 83 113 75',
    surprised: 'M69 76Q76 68 87 73M113 73Q124 68 131 76',
  };

  const shine = d => line(d, '#fff', 6).replace('/>', ' opacity=".5"/>');

  const GIRLS = {
    sayori: {
      scale: .93, hair: '#ff9c8c', shade: '#e47275', eye: '#4aa8f0', dark: '#1d4f9c', open: true,
      back: (c, s) => form('M100 24C52 24 32 58 34 100C35 124 30 134 24 144Q40 152 52 143Q56 154 70 150L130 150Q144 154 148 143Q160 152 176 144C170 134 165 124 166 100C168 58 148 24 100 24Z', c,
        'M150 50C172 80 162 120 170 140Q156 144 148 136Q140 148 128 148C150 120 156 80 150 50Z', s),
      front: (c, s) => form('M44 108C32 56 58 23 98 23Q100 12 116 10Q108 16 109 24C146 26 168 56 156 108Q150 122 140 126Q149 100 140 76Q136 88 126 91Q129 80 124 71Q116 86 100 89Q107 78 105 69Q94 86 74 90Q80 80 80 70Q72 84 62 86Q56 104 62 128Q50 122 44 108Z', c,
        'M132 36C158 50 166 82 156 108Q150 122 140 126Q149 100 140 76Q146 60 132 36Z', s) +
        shine('M62 56Q74 38 96 35'),
      extra: () => // big bow on her left (viewer's right)
        form('M141 46L122 24Q117 40 125 56ZM147 46L173 30Q180 46 169 64Z', '#e63950', 'M147 49L169 64Q174 55 175 47Z', '#b82642') +
        form('M141 49L131 72L141 68L147 52ZM148 49L158 70L149 68L142 53Z', '#e63950') +
        dot(144, 47, 8, 8.5, '#e63950', ''),
      arms: () => arm('M77 160Q64 180 66 204') + hand(66, 207) +
        arm('M123 160Q148 178 166 148') + palm(170, 136) + line('M184 110Q193 117 195 128M180 122Q185 126 186 133', INK, 3),
    },
    natsuki: {
      scale: .84, hair: '#ff8fc4', shade: '#e2649f', eye: '#f25287', dark: '#99204f',
      back: (c, s) => form('M100 28C58 28 40 56 42 96Q42 122 36 134Q56 140 66 130L134 130Q144 140 164 134Q158 122 158 96C160 56 142 28 100 28Z', c) +
        form('M48 58C20 46 4 68 10 92Q12 108 6 120Q28 122 36 108Q50 96 52 76Z', c, 'M46 74C40 96 28 112 8 119Q28 122 36 108Q50 96 52 76Z', s) +
        form('M152 58C180 46 196 68 190 92Q188 108 194 120Q172 122 164 108Q150 96 148 76Z', c, 'M186 66Q196 80 190 92Q188 108 194 120Q180 120 174 114Q190 94 186 66Z', s),
      front: (c, s) => form('M46 110C34 56 62 24 100 24S166 56 154 110Q148 104 141 80Q138 90 128 92L130 76Q122 90 108 92L112 76Q102 90 88 91L94 76Q84 88 70 92L74 78Q68 88 60 88Q56 100 46 110Z', c,
        'M134 36C158 52 164 82 154 110Q148 104 141 80Q146 58 134 36Z', s) + shine('M64 56Q76 40 98 37'),
      extra: () => [[46, 62, 1], [154, 62, -1]].map(([x, y, m]) =>
        `<g transform="translate(${x} ${y}) scale(${m} 1) rotate(-25)">` +
        form('M0 0L-17-11Q-21 0-17 11ZM0 0L13-13Q20-4 15 8Z', '#e63950') + form('M-1 3L-9 22L0 17L4 3Z', '#e63950') + dot(0, 0, 5.5, 5.5, '#e63950', '') + '</g>').join('') +
        line('M63 62L82 74', INK, 10) + line('M63 62L82 74', '#ffe36e', 5),
      mouth: () => p('M105 123L110 122L108 128Z', '#fff', ' stroke-width="2"'),
      arms: () => // fists on hips
        arm('M76 162L46 186L70 210') + hand(73, 211) + arm('M124 162L154 186L130 210') + hand(127, 211),
    },
    yuri: {
      scale: 1, hair: '#6d479c', shade: '#4d2f78', eye: '#a368e8', dark: '#48217e',
      back: (c, s) => form('M100 18C48 18 34 58 38 104C42 150 26 200 24 264Q36 262 44 252Q46 268 62 274Q64 260 74 254Q86 268 100 262Q114 268 126 254Q136 260 138 274Q154 268 156 252Q164 262 176 264C174 200 158 150 162 104C166 58 152 18 100 18Z', c,
        'M154 48C170 90 152 130 166 190Q172 230 176 264Q164 262 156 252Q154 268 138 274Q140 220 132 190Q150 130 154 48Z', s) +
        line('M50 150Q52 200 40 240M150 160Q148 210 158 246', '#4d2f78', 3),
      front: (c, s) => form('M46 100C36 46 66 18 100 18S164 46 154 100Q156 134 150 176Q138 160 140 130Q146 102 138 76Q130 86 116 87Q120 76 114 64Q104 86 82 89Q74 90 64 87Q58 108 62 134Q64 160 52 178Q42 140 46 100Z', c,
        'M132 28C154 44 160 72 154 100Q156 134 150 176Q138 160 140 130Q148 98 141 70Q142 46 132 28Z', s) + shine('M64 50Q76 33 98 30'),
      extra: () => `<g transform="translate(62 64) rotate(-35)">` + form('M-13-6H13Q18 0 13 6H-13Q-18 0-13-6Z', '#d6bcff') + line('M-9 0H9', '#8b62cf', 2.5) + '</g>',
      arms: () => // closed book held against the chest
        arm('M76 160Q56 192 76 208') +
        form('M76 166H124Q129 166 129 171V212Q129 217 124 217H76Z', '#2f7d7a', 'M115 166H124Q129 166 129 171V212Q129 217 124 217H115Z', '#226260') +
        line('M86 167V216', '#f3e7c9', 5) + line('M98 180H117M102 190H113', '#f3e7c9', 3.5) +
        hand(79, 205) + arm('M124 160Q148 196 122 210') + hand(116, 209),
    },
    monika: {
      scale: .97, hair: '#b56b3e', shade: '#8b472f', eye: '#3fbf78', dark: '#14663d',
      back: (c, s) => form('M128 34C178 14 196 60 186 104C178 144 200 168 190 214Q182 238 156 244Q172 220 164 196Q146 164 156 122Q160 80 136 66Z', c,
        'M186 104C178 144 200 168 190 214Q182 238 156 244Q190 212 178 176Q170 148 186 104Z', s) +
        form('M100 24C56 24 42 56 44 98Q44 122 52 134L148 134Q156 122 156 98C158 56 144 24 100 24Z', c),
      front: (c, s) => form('M46 106C36 52 64 23 100 23S164 52 154 106Q154 130 146 148Q140 128 142 108Q144 92 138 74Q122 66 114 46Q104 70 84 80Q72 86 60 87Q56 108 58 128Q58 140 62 148Q46 134 46 106Z', c,
        'M132 32C156 50 164 80 154 106Q154 130 146 148Q140 128 142 108Q146 84 138 70Q142 50 132 32Z', s) +
        line('M114 46Q116 56 126 66', '#8b472f', 3) + shine('M62 56Q74 37 96 34'),
      extra: () => `<g transform="translate(140 33) rotate(20)">` +
        form('M0 0L-27-17Q-35 0-27 15ZM0 0L27-17Q35 0 27 15Z', '#fff', 'M-27 15L0 0L-12 1ZM27 15L0 0L22 2Z', '#d9d3ea') +
        form('M-6 6L-15 30L-6 25L0 9ZM6 6L15 30L6 25L0 9Z', '#fff') + dot(0, 1, 8, 9, '#fff', '') + '</g>',
      arms: () => arm('M77 160L48 186L72 208') + hand(75, 209) +
        arm('M123 160Q142 196 158 170') +
        p('M151 171Q148 158 154 154V136Q154 130 159 130T164 136V153Q172 157 170 167Q167 177 158 176Z', SKIN) + line('M156 162H165', INK, 2.5),
    },
  };

  function girl(name, f = 'happy') {
    const g = GIRLS[name], s = g.scale;
    const top = head() + `<g transform="translate(0 4)">${face(f, g.eye, g.dark)}${f === 'happy' && g.mouth ? g.mouth() : ''}</g>` + g.front(g.hair, g.shade) + (BROWS[f] ? `<g opacity=".8">${line(BROWS[f], INK, 3)}</g>` : '') + g.extra();
    let art = g.back(g.hair, g.shade) + body(g.open) + top + g.arms();
    if (f === 'blank') { // shifted slices of the head, plus dropped blocks
      const slice = (y, h, dx) => `<svg x="${dx}" y="${y}" width="200" height="${h}" viewBox="0 ${y} 200 ${h}">${top}</svg>`;
      const block = (x, y, w, h, c) => `<path d="M${x} ${y}h${w}v${h}h-${w}z" fill="${c}" stroke="none"/>`;
      art += slice(70, 13, -11) + slice(108, 9, 13) +
        block(132, 108, 30, 9, INK) + block(34, 70, 17, 13, '#ff4fd8') + block(51, 70, 8, 6, '#46f0e6') +
        block(112, 133, 26, 5, '#fff') + block(56, 192, 36, 7, INK) + block(108, 236, 22, 5, '#ff4fd8') + block(64, 276, 28, 4, '#46f0e6');
    }
    return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 320" aria-hidden="true">` +
      `<g stroke="${INK}" stroke-width="${+(4 / s).toFixed(2)}" stroke-linejoin="round" stroke-linecap="round" transform="translate(100 312) scale(${s}) translate(-100 -312)">${art}</g></svg>`;
  }

  // ---------- room ----------
  const rect = (x, y, w, h, fill, extra = '') => `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${fill}"${extra}/>`;
  const poly = (pts, fill, extra = '') => `<path d="M${pts}Z" fill="${fill}"${extra}/>`;

  const MOODS = {
    day: { wall: '#ffe6e8', wall2: '#f7d0da', trim: '#fffaf6', sky: ['#9fd4fb', '#e6f5ff'], floor: '#e8bd92', seam: '#d3a176', wood: '#d9a06c', woodD: '#b57c55', light: '#fff6d8', lo: .55, board: '#4d7a68', piano: '#4a3350', line: '#7a4a66' },
    dusk: { wall: '#d9959a', wall2: '#b9738f', trim: '#ffd9b8', sky: ['#7a58a8', '#ffb066'], floor: '#b4705f', seam: '#96545a', wood: '#a8604f', woodD: '#7d4049', light: '#ffc06a', lo: .5, board: '#3f4f5c', piano: '#2f1d3a', line: '#4f2a4c' },
    void: { wall: '#76607f', wall2: '#614d6e', trim: '#b9a6c4', sky: ['#1b0a2a', '#3c1650'], floor: '#5d4862', seam: '#4b3852', wood: '#6d5268', woodD: '#4d3850', light: '#c78ce8', lo: .2, board: '#32303f', piano: '#1f1229', line: '#2a1638' },
  };

  function desk(x, y, m, k = 1) { // desk with a tucked chair
    return `<g transform="translate(${x} ${y}) scale(${k})" stroke="${m.line}" stroke-width="4" stroke-linejoin="round">` +
      rect(86, -150, 62, 78, m.wood, ' rx="8"') + rect(92, -74, 8, 74, m.woodD) + rect(134, -74, 8, 74, m.woodD) +
      rect(80, -78, 72, 14, m.wood) + rect(8, -96, 10, 96, m.woodD) + rect(110, -96, 10, 96, m.woodD) +
      rect(14, -96, 100, 26, m.woodD) + rect(-4, -112, 136, 18, m.wood, ' rx="4"') + '</g>';
  }

  function blossoms() {
    const branch = (x, y, flip) => {
      let s = `<g transform="translate(${x} ${y}) scale(${flip} 1)">` +
        `<path d="M0 40Q60 30 100 60T190 72M60 38Q80 10 120 6M104 62Q110 100 140 112" fill="none" stroke="#9a6070" stroke-width="7" stroke-linecap="round"/>`;
      for (const [cx, cy, r] of [[14, 34, 30], [48, 22, 24], [76, 50, 34], [120, 8, 26], [112, 74, 24], [160, 72, 30], [140, 112, 22], [190, 76, 18], [30, 66, 18], [94, 22, 18]])
        s += `<circle cx="${cx}" cy="${cy}" r="${r}" fill="#ffc1d8"/><circle cx="${cx - r * .25}" cy="${cy - r * .25}" r="${r * .6}" fill="#ffdbe9"/><circle cx="${cx}" cy="${cy}" r="4" fill="#f58ab0"/>`;
      return s + `<path d="M0 40Q60 30 100 60T190 72M60 38Q80 10 120 6M104 62Q110 100 140 112" fill="none" stroke="#9a6070" stroke-width="3" stroke-linecap="round"/></g>`;
    };
    return branch(605, 150, 1) + branch(995, 250, -1) + branch(285, 260, 1) + branch(1315, 150, -1) +
      [[700, 330], [756, 250], [842, 402], [905, 210], [880, 345], [665, 420], [938, 455], [450, 390], [1150, 360]]
        .map(([x, y], i) => `<ellipse cx="${x}" cy="${y}" rx="9" ry="5" fill="#ffadcb" transform="rotate(${i * 47} ${x} ${y})"/>`).join('');
  }

  function room(mood = 'day') {
    const m = MOODS[mood] || MOODS.day, isVoid = mood === 'void';
    const wins = [[250, 290], [620, 360], [1060, 290]];
    let s = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1600 900" preserveAspectRatio="xMidYMax slice" aria-hidden="true">` +
      `<defs><linearGradient id="sky-${mood}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${m.sky[0]}"/><stop offset="1" stop-color="${m.sky[1]}"/></linearGradient></defs>` +
      rect(-10, -10, 1620, 660, m.wall) + rect(-10, -10, 1620, 80, m.wall2) + rect(0, 555, 1600, 85, m.wall2) + rect(0, 550, 1600, 10, m.trim);
    for (const [x, w] of wins) s += rect(x, 120, w, 390, `url(#sky-${mood})`);
    if (mood === 'day') {
      s += `<g fill="#fff"><ellipse cx="760" cy="215" rx="62" ry="22"/><ellipse cx="795" cy="197" rx="38" ry="28"/><ellipse cx="1180" cy="250" rx="70" ry="20"/><ellipse cx="380" cy="190" rx="55" ry="18"/></g>` +
        `<path d="M250 510V450Q330 400 420 450T620 440Q700 400 800 455T980 440Q1100 390 1200 450T1350 430V510Z" fill="#b8dfae"/>` + blossoms();
    } else if (mood === 'dusk') {
      s += `<circle cx="862" cy="428" r="52" fill="#ffe2a0"/><g fill="#e98aa0"><ellipse cx="730" cy="262" rx="90" ry="12"/><ellipse cx="910" cy="325" rx="76" ry="10"/><ellipse cx="380" cy="230" rx="80" ry="11"/><ellipse cx="1190" cy="290" rx="95" ry="12"/></g>` +
        `<path d="M250 510V455h60v-30h50v40h90v-22h70v30h100v-48h40v38h80v22h90v-20h60v-30h56v50h90v-38h70v24h80v-40h60v40h104v44Z" fill="#59335f"/>`;
    } else {
      for (const [x, y, a, r, c] of [[700, 210, 14, 26, '#8d4fa8'], [884, 172, -20, 14, '#c99be0'], [905, 345, 32, 40, '#5e2a78'], [735, 410, -8, 11, '#c99be0'], [340, 250, 24, 30, '#6d3488'], [455, 390, -30, 14, '#8d4fa8'], [1180, 220, -14, 34, '#6d3488'], [1265, 420, 40, 13, '#c99be0'], [808, 278, 45, 7, '#e8c8f5']])
        s += rect(x, y, r, r, c, ` transform="rotate(${a} ${x + r / 2} ${y + r / 2})"`);
    }
    for (const [x, w] of wins) {
      // open casements in the void, mullions otherwise
      s += rect(x, 120, w, 390, 'none', ` stroke="${m.trim}" stroke-width="18"`);
      s += isVoid
        ? [[x, 1], [x + w, -1]].map(([e, d]) => poly(`${e} 120L${e + d * 56} 144V486L${e} 510`, '#e8d8ff', ` fill-opacity=".12" stroke="${m.trim}" stroke-width="9"`) + `<path d="M${e} 260L${e + d * 56} 268" stroke="${m.trim}" stroke-width="6"/>`).join('')
        : `<path d="M${x + w / 2} 120V510M${x} 230H${x + w}" stroke="${m.trim}" stroke-width="10"/>` +
          poly(`${x + 24} 500L${x + 24} 440L${x + w / 2 - 20} 250H${x + w / 2 - 8}`, '#fff', ' opacity=".22"');
      s += rect(x - 16, 510, w + 32, 18, m.trim, ` stroke="${m.line}" stroke-width="3"`);
      // curtains
      const curtain = (e, d) => `<path d="M${e - d * 30} 100H${e + d * 34}Q${e + d * 40} 230 ${e + d * 12} 330Q${e + d * 36} 420 ${e + d * 30} 530L${e - d * 30} 530Z" fill="${mood === 'day' ? '#ffb9cf' : mood === 'dusk' ? '#c0567c' : '#4a2b60'}" stroke="${m.line}" stroke-width="3"/>` +
        `<path d="M${e - d * 8} 112Q${e + d * 6} 240 ${e - d * 6} 330T${e} 522" fill="none" stroke="${m.line}" stroke-width="3" opacity=".4"/>`;
      s += curtain(x, 1) + curtain(x + w, -1) + rect(x - 40, 92, w + 80, 12, m.woodD, ' rx="6"');
    }
    // floor, seams, window light
    s += rect(-10, 640, 1620, 270, m.floor) + rect(-10, 634, 1620, 12, m.woodD);
    s += `<path d="M0 684H1600M0 742H1600M0 818H1600M170 646V684M620 646V684M1100 646V684M400 684V742M900 684V742M1380 684V742M230 742V818M740 742V818M1210 742V818M520 818V900M1040 818V900" stroke="${m.seam}" stroke-width="4" fill="none"/>`;
    const dx = mood === 'dusk' ? -190 : -70, len = mood === 'dusk' ? 900 : 850;
    for (const [x, w] of wins) {
      const q = (a, b) => `${x + a * w} 646L${x + b * w} 646L${x + b * w * 1.12 + dx} ${len}L${x + a * w * 1.12 + dx - 20} ${len}`;
      s += poly(q(.02, .47), m.light, ` opacity="${m.lo}"`) + poly(q(.53, .98), m.light, ` opacity="${m.lo}"`);
    }
    if (mood === 'dusk') s += poly('620 646L980 646L720 900L230 900', '#ffb457', ' opacity=".13"');
    // chalkboard edge, far left
    s += rect(-20, 150, 190, 350, m.board, ` stroke="${m.woodD}" stroke-width="18"`) + rect(-20, 505, 205, 16, m.wood, ` stroke="${m.line}" stroke-width="3"`) + rect(90, 494, 34, 11, '#fff8ee');
    if (!isVoid) s += desk(30, 700, m, .9) + desk(215, 668, m, .75) + desk(20, 850, m, 1.2) + desk(1190, 668, m, .75);
    // upright piano, far right
    s += `<g stroke="${m.line}" stroke-width="5" stroke-linejoin="round">` +
      rect(1352, 420, 236, 330, m.piano, ' rx="8"') + rect(1340, 402, 260, 30, m.piano, ' rx="6"') +
      rect(1378, 456, 184, 98, 'none', ' opacity=".6" rx="6"') +
      rect(1326, 572, 270, 24, m.piano, ' rx="4"') + rect(1334, 594, 254, 26, '#fff7ec') +
      rect(1340, 620, 248, 18, m.piano) + rect(1344, 638, 22, 116, m.piano) +
      `</g><path d="${Array.from({ length: 17 }, (_, i) => `M${1348 + i * 14} 596v${i % 7 === 2 || i % 7 === 6 ? 22 : 0}`).join('')}" stroke="${m.line}" stroke-width="2"/>` +
      Array.from({ length: 16 }, (_, i) => (i % 7 === 2 || i % 7 === 6) ? '' : rect(1344 + i * 14, 596, 8, 14, '#2a1a30')).join('') +
      `<path d="M1366 430H1570" stroke="#fff" stroke-width="5" opacity=".25"/><path d="M1446 710v34M1470 710v34" stroke="#d8b25a" stroke-width="7"/>`;
    return s + '</svg>';
  }

  return { girl, room };
})();
