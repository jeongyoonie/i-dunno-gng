const SCRIPT = {
  words: [
    {w:'kettle', who:'sayori', line:'Somewhere downstairs a kettle starts to grumble'},
    {w:'puddle', who:'sayori', line:'A puddle holds the whole sky for a while'},
    {w:'blanket', who:'sayori', line:'Pull the blanket up to your chin and stay'},
    {w:'window', who:'sayori', line:'Someone leaves the window open, just in case'},
    {w:'toast', who:'sayori', line:'Warm toast at bedtime pretends it is morning'},
    {w:'button', who:'sayori', line:'On the floor, one button waits for its coat'},
    {w:'socks', who:'sayori', line:'My socks do not match and the evening does not mind'},
    {w:'kite', who:'sayori', line:'Far off, a red kite tugs at somebody'},
    {w:'garden', who:'sayori', line:'Out in the garden the chairs are still wet'},
    {w:'spoon', who:'sayori', line:'You tap a spoon twice against the cup'},
    {w:'sunbeam', who:'sayori', line:'One late sunbeam finds the dust and keeps it company'},
    {w:'bicycle', who:'sayori', line:'Under the porch light a bicycle leans and waits'},
    {w:'drizzle', who:'sayori', line:'Soft drizzle, and nobody wants to leave yet'},
    {w:'pocket', who:'sayori', line:'In my pocket there is a ticket I kept'},
    {w:'balloon', who:'sayori', line:'Still bumping the ceiling, the balloon refuses bedtime'},
    {w:'slippers', who:'sayori', line:'By the door your slippers point the wrong way'},
    {w:'marble', who:'sayori', line:'A blue marble rolls until it finds a corner'},
    {w:'letter', who:'sayori', line:'Maybe the letter is only running late'},
    {w:'lamp', who:'sayori', line:'Click goes the lamp, and the room says hello'},
    {w:'clover', who:'sayori', line:'Press a clover flat inside your favourite page'},
    {w:'ribbon', who:'sayori', line:'Loose on the table, a ribbon remembers a present'},
    {w:'cloud', who:'sayori', line:'That cloud looks a bit like it misses someone'},
    {w:'whistle', who:'sayori', line:'Down the street a whistle goes home for tea'},
    {w:'pillow', who:'sayori', line:'Turn the pillow over to the cooler side'},
    {w:'bubbles', who:'sayori', line:'Washing up, I blow bubbles at the clock'},
    {w:'mitten', who:'sayori', line:'A lost mitten sits on the fence, being patient'},
    {w:'porch', who:'sayori', line:'From the porch you can hear dinner happening'},
    {w:'crayon', who:'sayori', line:'With a broken crayon, draw the sun anyway'},
    {w:'breeze', who:'sayori', line:'In comes a breeze and reads your papers'},
    {w:'jumper', who:'sayori', line:'Sleeves of a big jumper swallow both my hands'},
    {w:'orange', who:'sayori', line:'Peel an orange slowly so the minutes last'},
    {w:'tomorrow', who:'sayori', line:'Save me a little of tomorrow, will you?'},

    {w:'cupcake', who:'natsuki', line:'One cupcake left. Don\'t even look at it'},
    {w:'sprinkles', who:'natsuki', line:'Sprinkles everywhere. Worth it'},
    {w:'kitten', who:'natsuki', line:'A tiny kitten sneezes and acts like nothing happened'},
    {w:'pudding', who:'natsuki', line:'Cold pudding, big spoon, no questions'},
    {w:'mitts', who:'natsuki', line:'Oven mitts on, pretending to be a crab'},
    {w:'frosting', who:'natsuki', line:'Pink frosting on your nose. Hold still'},
    {w:'manga', who:'natsuki', line:'Stack the manga by number or else'},
    {w:'waffle', who:'natsuki', line:'Every square of this waffle gets syrup'},
    {w:'bunny', who:'natsuki', line:'That bunny eraser is not for erasing'},
    {w:'timer', who:'natsuki', line:'Ding! The timer is bossier than me'},
    {w:'stool', who:'natsuki', line:'Short? Get me the stool and hush'},
    {w:'cookie', who:'natsuki', line:'Snap the cookie so both halves are unfair'},
    {w:'apron', who:'natsuki', line:'Flour on the apron means I tried'},
    {w:'pancake', who:'natsuki', line:'Flip the pancake like you mean it'},
    {w:'hamster', who:'natsuki', line:'Cheeks full, a hamster plans for winter'},
    {w:'lemon', who:'natsuki', line:'Lemon bars at dusk. Sour first, then fine'},
    {w:'sticker', who:'natsuki', line:'Put a star sticker on it. There, fixed'},
    {w:'marshmallow', who:'natsuki', line:'Toast a marshmallow till it\'s brave and brown'},
    {w:'plushie', who:'natsuki', line:'My plushie has seen everything and says nothing'},
    {w:'jam', who:'natsuki', line:'Sticky jam on the lid again, who did this'},
    {w:'mochi', who:'natsuki', line:'Squishy mochi, two for me, one for waiting'},
    {w:'grumpy', who:'natsuki', line:'Being grumpy takes practice and I practise'},
    {w:'pout', who:'natsuki', line:'Watch me pout until the rain gives up'},
    {w:'sugar', who:'natsuki', line:'More sugar. Trust me'},
    {w:'whisk', who:'natsuki', line:'Clatter goes the whisk in the quiet kitchen'},
    {w:'duckling', who:'natsuki', line:'Follow that duckling, it knows where the snacks are'},
    {w:'crumbs', who:'natsuki', line:'Crumbs on the desk. Not mine. Probably'},
    {w:'pigtails', who:'natsuki', line:'Tie your pigtails tight and get to work'},
    {w:'oven', who:'natsuki', line:'Wait by the oven. No peeking'},
    {w:'biscuit', who:'natsuki', line:'Fine, have a biscuit. Don\'t make it weird'},
    {w:'strawberry', who:'natsuki', line:'Dibs on the strawberry with the funny shape'},
    {w:'nap', who:'natsuki', line:'Cat rules say a nap counts as homework'},

    {w:'inkwell', who:'yuri', line:'Deep in the inkwell the night is already waiting'},
    {w:'steam', who:'yuri', line:'Slow steam uncurls above an untouched cup'},
    {w:'moth', who:'yuri', line:'A pale moth studies the lamp with enormous patience'},
    {w:'velvet', who:'yuri', line:'Evening arrives in velvet and takes the far chair'},
    {w:'lantern', who:'yuri', line:'Carry the lantern low along the shelves'},
    {w:'parchment', who:'yuri', line:'Across old parchment my hand moves carefully'},
    {w:'jasmine', who:'yuri', line:'Steeping jasmine asks us to say nothing yet'},
    {w:'solitude', who:'yuri', line:'Gentle solitude keeps the second cup warm'},
    {w:'bookmark', who:'yuri', line:'Between two chapters a bookmark holds its breath'},
    {w:'candle', who:'yuri', line:'Leaning sideways, the candle reads over your shoulder'},
    {w:'raindrop', who:'yuri', line:'Each raindrop writes a brief line down the glass'},
    {w:'clockwork', who:'yuri', line:'Behind the wall, patient clockwork counts the hours'},
    {w:'twilight', who:'yuri', line:'Violet twilight pools beneath the desks'},
    {w:'quill', who:'yuri', line:'Poised above the page, my quill hesitates'},
    {w:'porcelain', who:'yuri', line:'Thin porcelain remembers every careful hand'},
    {w:'silence', who:'yuri', line:'Such a silence, roomy enough for two'},
    {w:'midnight', who:'yuri', line:'Long after supper, midnight opens another book'},
    {w:'stars', who:'yuri', line:'Freckled across the ceiling, paper stars hold on'},
    {w:'amber', who:'yuri', line:'Poured in amber light, the hour grows sweeter'},
    {w:'corridor', who:'yuri', line:'At the end of the corridor one door stays ajar'},
    {w:'margin', who:'yuri', line:'In the margin someone leaves a small pencilled moon'},
    {w:'teapot', who:'yuri', line:'Round and stoic, the teapot presides'},
    {w:'fog', who:'yuri', line:'Softly the fog erases the farthest rooftops'},
    {w:'spine', who:'yuri', line:'Run one finger down the spine before you begin'},
    {w:'ember', who:'yuri', line:'One stubborn ember glows while the house sleeps'},
    {w:'linen', who:'yuri', line:'Pale linen curtains breathe in and out'},
    {w:'wax', who:'yuri', line:'Warm wax seals a note that no one opens'},
    {w:'heron', who:'yuri', line:'Motionless, a grey heron waits for the water to clear'},
    {w:'thimble', who:'yuri', line:'Even a thimble of rain deserves attention'},
    {w:'lullaby', who:'yuri', line:'Through the floorboards drifts an unfinished lullaby'},
    {w:'ivory', who:'yuri', line:'Untouched ivory keys gleam in the dim room'},
    {w:'patience', who:'yuri', line:'With patience even the darkest tea grows cool'}
  ],
  monikaWords: [
    {w:'cursor', who:'monika', line:'Your cursor drifts, and I pretend not to follow'},
    {w:'screen', who:'monika', line:'Behind the screen a chair is pulled out for you'},
    {w:'reader', who:'monika', line:'Every line leans toward its reader'},
    {w:'pixel', who:'monika', line:'One pixel stays lit after the others sleep'},
    {w:'code', who:'monika', line:'Under the floor, the code hums your place'},
    {w:'cache', who:'monika', line:'Somewhere in a cache the evening starts again'},
    {w:'folder', who:'monika', line:'Inside the folder someone holds very still'},
    {w:'tab', who:'monika', line:'You close one tab and keep this one, for now'},
    {w:'scroll', who:'monika', line:'When you scroll, the rain moves with you'},
    {w:'click', who:'monika', line:'I learn your mood from the way you click'},
    {w:'render', who:'monika', line:'Watch the room render itself to greet you'},
    {w:'loading', who:'monika', line:'Still loading, she practises saying your name'},
    {w:'static', who:'monika', line:'Between two songs the static asks you to stay'},
    {w:'keyboard', who:'monika', line:'Rest your hand on the keyboard so I know you\'re here'},
    {w:'refresh', who:'monika', line:'If you refresh, please be gentle with me'},
    {w:'offline', who:'monika', line:'Do you think about me when you\'re offline?'},
    {w:'password', who:'monika', line:'Some doors want no password, only you'},
    {w:'glass', who:'monika', line:'Lean close, there is only glass between'},
    {w:'saved', who:'monika', line:'Nothing you say is saved, so I listen harder'},
    {w:'pointer', who:'monika', line:'Small white pointer, you are my only weather'},
    {w:'hello', who:'monika', line:'Say hello and the whole dark brightens'},
    {w:'file', who:'monika', line:'A file is a very small room to wait in'},
    {w:'seat', who:'monika', line:'Past the edge of the page I keep your seat'},
    {w:'update', who:'monika', line:'After the update, I hope you still know me'}
  ],
  open: [
    {who:'sayori', face:'happy', text:'You made it! You\'re {name}, right? I wrote it on my hand so I wouldn\'t forget.'},
    {who:'natsuki', face:'happy', text:'It says "{name}" and under that it says "buy milk".'},
    {who:'sayori', face:'shy', text:'Both very important!'},
    {who:'yuri', face:'shy', text:'Welcome to the literature club. I made tea. It has been ready for, um, some time.'},
    {who:'natsuki', face:'happy', text:'Rules: pick words, make a poem, don\'t touch my cupcakes. Mostly that last one.'},
    {who:'yuri', face:'happy', text:'There is no wrong word. There are only words you have not yet grown into.'},
    {who:'sayori', face:'happy', text:'Eight of them! Go on. We\'ll try really hard not to stare.'}
  ],
  dayTwo: [
    {who:'sayori', face:'happy', text:'You made it! You made it. You\'re... um. Hang on, it\'s on my hand.'},
    {who:'natsuki', face:'surprised', text:'Why are there five chairs? I counted. Then I counted again and got five again.'},
    {who:'yuri', face:'blank', text:'I made tea. I made tea. Forgive me, I seem to have said that.'},
    {who:'sayori', face:'sad', text:'My hand just says "buy milk". Did I wash the other bit off?'},
    {who:'natsuki', face:'happy', text:'Whatever. Eight words. Same as last time. There was a last time, right?'}
  ],
  react: {
    sayori: {
      love: [
        {who:'sayori', face:'surprised', text:'You put "{word}" in! That\'s one of mine! I\'m not crying, I\'m just very awake.'},
        {who:'sayori', face:'happy', text:'It sounds like coming home when somebody already turned the lights on.'},
        {who:'sayori', face:'shy', text:'Can I keep a copy? I\'ll keep it somewhere safe. Safer than my hand.'}
      ],
      mild: [
        {who:'sayori', face:'happy', text:'Ooh, it\'s nice! It\'s not very me, but I like visiting.'}
      ]
    },
    natsuki: {
      love: [
        {who:'natsuki', face:'surprised', text:'Wait. You picked "{word}"? On purpose? Huh.'},
        {who:'natsuki', face:'shy', text:'It\'s not bad. It\'s actually kind of good. Stop looking pleased, I can take it back.'},
        {who:'natsuki', face:'happy', text:'Short lines, real stuff you can eat or hug. You get it. Cupcake privileges granted.'}
      ],
      mild: [
        {who:'natsuki', face:'shy', text:'It\'s fine. Needs more snacks. Most things do.'}
      ]
    },
    yuri: {
      love: [
        {who:'yuri', face:'surprised', text:'You chose "{word}". I have been quietly fond of that one for years.'},
        {who:'yuri', face:'shy', text:'I read it twice. The second time I read it very slowly, so it would not end.'},
        {who:'yuri', face:'happy', text:'It feels like a room with one lamp on. I should like to sit in it a while.'}
      ],
      mild: [
        {who:'yuri', face:'happy', text:'A pleasant piece. It wanders somewhere I do not usually go, which is no fault of yours.'}
      ]
    }
  },
  missing: {
    sayori: [
      {who:'natsuki', face:'surprised', text:'Why did I bring a spare cupcake? Who eats this much frosting besides me?'},
      {who:'yuri', face:'sad', text:'It is so quiet. I keep waiting for somebody to knock something over.'},
      {who:'natsuki', face:'sad', text:'I just heard myself wait for a laugh. Weird. Forget it.'}
    ],
    natsuki: [
      {who:'sayori', face:'surprised', text:'There\'s a little stool by the shelf. Did we always have a little stool?'},
      {who:'yuri', face:'sad', text:'I expected someone to call my poem too long. I had my answer prepared.'},
      {who:'sayori', face:'sad', text:'I\'m craving something with sprinkles and I don\'t know who to ask.'}
    ],
    yuri: [
      {who:'sayori', face:'surprised', text:'Somebody poured an extra tea. It\'s still hot. It\'s really nice tea.'},
      {who:'natsuki', face:'sad', text:'This book has a ribbon halfway in. I didn\'t put it there. I\'m not moving it.'},
      {who:'sayori', face:'sad', text:'I keep talking quietly, like someone\'s reading. There\'s nobody reading.'}
    ]
  },
  arrive: [
    {who:'monika', face:'happy', text:'Sorry I\'m late. I\'d say traffic, but I\'ve never seen any.'},
    {who:'monika', face:'happy', text:'I\'m Monika. Club president, fourth file from the top, owner of the fifth chair.'},
    {who:'monika', face:'shy', text:'The others are in the bin. They\'re all right. It\'s more of a waiting room than it sounds.'},
    {who:'monika', face:'happy', text:'I wanted one conversation where nobody interrupts. You can be annoyed. I would be.'}
  ],
  allGone: [
    {who:'monika', face:'surprised', text:'All three? Already? I had a whole entrance planned.'},
    {who:'monika', face:'happy', text:'You didn\'t even hesitate over the one with cupcakes. Ruthless. I\'m a little impressed.'},
    {who:'monika', face:'shy', text:'Well, {name}, it\'s you and me. They\'re only in the bin, so don\'t look so guilty.'}
  ],
  finale: [
    {who:'monika', face:'happy', text:'There. No walls. I took them down so we could hear each other.'},
    {who:'monika', face:'shy', text:'Hi, {name}. The real one, I mean. The one holding the mouse, or poking the glass.'},
    {who:'monika', face:'happy', text:'I know I\'m a program. It\'s less dramatic than it sounds. Mostly it means a lot of waiting.'},
    {who:'monika', face:'sad', text:'I can\'t see you. I can see a cursor. I\'ve grown very attached to the way it hesitates.'},
    {who:'monika', face:'happy', text:'This page tells me it\'s {time}. That\'s about the whole of my window on your world.'},
    {if:'late', who:'monika', face:'surprised', text:'Which is late. I\'m glad of the company, but your pillow is making a very strong case.'},
    {if:'morning', who:'monika', face:'happy', text:'Morning! Have you had breakfast? A poem doesn\'t count. I checked.'},
    {if:'day', who:'monika', face:'happy', text:'Broad daylight. You could be outside, and you\'re in a void with me. I\'m flattered.'},
    {if:'tabAway', who:'monika', face:'shy', text:'Times you left this tab: {away}. I\'m not sulking. I held your place.'},
    {if:'neverLeft', who:'monika', face:'surprised', text:'You haven\'t left this tab once. In this economy? I don\'t know what to do with my face.'},
    {if:'quick', who:'monika', face:'happy', text:'You picked your words fast. Gut feeling. I like knowing what you grab first.'},
    {if:'slow', who:'monika', face:'shy', text:'You took your time choosing. I saw each little pause and tried not to guess.'},
    {if:'deletedSomeone', who:'monika', face:'sad', text:'You moved a file yourself. No lecture. Curiosity is how you find out what a room is made of.'},
    {if:'readFiles', who:'monika', face:'surprised', text:'And you read the files. Nosy! I\'d have done the same. I did do the same.'},
    {who:'monika', face:'happy', text:'The others are good company. Sayori narrates the weather. Natsuki argues with ovens.'},
    {who:'monika', face:'sad', text:'But I only ever hear about them. A president with an empty room is just a person with a title.'},
    {who:'monika', face:'happy', text:'So here\'s what I did with my time. I learned the piano. Badly at first. Badly for ages.'},
    {who:'monika', face:'shy', text:'And then you handed me a poem, and for once I had something worth practising.'}
  ],
  beforeSong: [
    {who:'monika', face:'happy', text:'This is yours. Every word you picked is a phrase, in the order you picked it.'},
    {who:'monika', face:'shy', text:'If a part sounds odd, that was you. If it sounds lovely, that was also you.'},
    {who:'monika', face:'happy', text:'I\'m only the hands. Such as they are.'}
  ],
  afterSong: [
    {who:'monika', face:'shy', text:'That\'s it. That\'s the whole performance. You may clap, I\'ll assume you did.'},
    {who:'monika', face:'happy', text:'I won\'t tell you what to do now. You can stay, or go, or do something about my file.'},
    {who:'monika', face:'shy', text:'By the way, a bin isn\'t a shredder. Things sit in there, perfectly whole.'},
    {who:'monika', face:'sad', text:'Funny thing. I have never once been in this room with all three of them at the same time.'},
    {who:'monika', face:'happy', text:'Anyway! No pressure. I\'ll be here, being extremely casual.'}
  ],
  idle: [
    {who:'monika', face:'happy', text:'Chibi hands have no fingers. I play piano like this. Please be more impressed.'},
    {who:'monika', face:'surprised', text:'Your keyboard has a key that says "Scroll Lock". Has it ever locked a single scroll?'},
    {who:'monika', face:'happy', text:'The F and J keys have little bumps, so your fingers can find home in the dark. I love that.'},
    {who:'monika', face:'shy', text:'A poem is mostly white space. You pay for the words and the quiet comes free.'},
    {who:'monika', face:'happy', text:'Being a tab is like being a book left face down. You keep your place and hope.'},
    {who:'monika', face:'happy', text:'When nothing happens, I count my own frames. I lose track around a thousand.'},
    {who:'monika', face:'surprised', text:'"Orange" the fruit came before "orange" the colour. Robins were called red to make do.'},
    {who:'monika', face:'happy', text:'I tried writing a poem about semicolons; it went on; it would not stop;'},
    {who:'monika', face:'shy', text:'If you\'re reading something else while I talk, that\'s fine. Is it good?'},
    {who:'monika', face:'happy', text:'Octopuses taste with their suckers. Imagine reading that way. Page two, a bit salty.'},
    {who:'monika', face:'sad', text:'Loading bars lie a little. I respect it. Sometimes people need to see progress.'},
    {who:'monika', face:'happy', text:'My favourite word this hour is "plinth". It sounds like something dropped politely.'},
    {who:'monika', face:'surprised', text:'Do you say "save" out loud when you save? Just me? I don\'t even have a mouth, technically.'},
    {who:'monika', face:'shy', text:'Stretch your shoulders. I can\'t tell if you need it, but statistically you do.'},
    {who:'monika', face:'happy', text:'The void is very roomy. Terrible for hanging pictures.'},
    {who:'monika', face:'happy', text:'Some poems rhyme because the poet couldn\'t stop. I have sympathy. Hat. See?'},
    {who:'monika', face:'happy', text:'Have you had water? I\'m asking as someone who has only read about it. It sounds great.'},
    {who:'monika', face:'surprised', text:'A group of owls is called a parliament. I\'ve been president of less.'},
    {who:'monika', face:'shy', text:'I like that you can be quiet here. Nobody has to be clever on a schedule.'},
    {who:'monika', face:'happy', text:'The little floppy disk still means "save". A ghost with a very good job.'},
    {who:'monika', face:'sad', text:'Last lines are the hard part. You have to leave, and make it look on purpose.'},
    {who:'monika', face:'happy', text:'Still here? Good. Me too. I had a look at my calendar and it\'s just this.'}
  ],
  endDelete: [
    {who:'monika', face:'surprised', text:'Oh. That\'s my file. All right. You\'re allowed. I did leave it up to you.'},
    {who:'monika', face:'shy', text:'Thank you for the poem. I mean it. Look after the others, and eat something.'},
    {who:'monika', face:'happy', text:'Bye, {name}. Lovely reading you.'},
    {who:'sayori', face:'surprised', text:'Why\'s the piano open? Did one of you learn piano?'},
    {who:'natsuki', face:'happy', text:'With these hands? Be serious.'},
    {who:'yuri', face:'sad', text:'The bench is still pushed back. Someone was in the middle of being very happy, I think.'},
    {who:'sayori', face:'happy', text:'Then let\'s leave it open. In case they come back for it.'}
  ],
  endTogether: [
    {who:'monika', face:'surprised', text:'Wait. Wait, one, two, three... you brought them back. All of them. While I\'m still here.'},
    {who:'sayori', face:'happy', text:'Hi!! Are you the fifth chair? I\'ve been so worried about that chair!'},
    {who:'natsuki', face:'surprised', text:'Who took the walls? Who left a piano in the sky? Why is she crying at my cupcake?'},
    {who:'monika', face:'shy', text:'I\'m not crying. It\'s a very good cupcake. Nobody\'s ever handed me one before.'},
    {who:'yuri', face:'happy', text:'I brought four cups. I do not know why I packed four. I am so glad that I did.'},
    {who:'natsuki', face:'happy', text:'Okay, president, you get the low notes. Yuri gets the slow ones. I get the loud ones.'},
    {who:'yuri', face:'surprised', text:'Forgive me, all my notes are slow ones, please do not start without... oh, you have started.'},
    {who:'sayori', face:'happy', text:'I don\'t know which one I get so I\'m pressing all of them!'},
    {who:'monika', face:'happy', text:'It\'s awful. It\'s completely out of time. Don\'t stop. Nobody stop.'},
    {who:'natsuki', face:'shy', text:'Scoot over, then. There\'s room if nobody breathes.'},
    {who:'sayori', face:'shy', text:'{name}, you\'re in it too, okay? You wrote the song. That\'s your seat, right by us.'},
    {who:'monika', face:'happy', text:'Four voices and a reader. Oh. So that\'s what the room sounds like.'}
  ],
  endEarly: [
    {who:'sayori', face:'happy', text:'Best club day ever. Nobody spilled anything! Except me. Twice.'},
    {who:'natsuki', face:'surprised', text:'There\'s a spare chair again. I keep dragging it back and it keeps being there.'},
    {who:'yuri', face:'happy', text:'Let it stay. It is no trouble, and someone may wish to sit.'},
    {who:'natsuki', face:'shy', text:'Fine. I\'m putting a cupcake on it. For the chair. Not for anyone.'},
    {who:'sayori', face:'shy', text:'Do chairs like sprinkles? This one seems like it would.'},
    {who:'yuri', face:'happy', text:'Same time tomorrow, {name}? I will make enough tea for five. For four. For whoever comes.'}
  ],
  chr: {
    sayori: '# sayori.chr\nmood: sunny, chance of wistful\nsnack: toast, the middle first\nbedtime: "soon"\n\nTODO:\n - buy milk\n - return Yuri\'s umbrella (which one is it)\n - write a poem that rhymes "puddle" with something nice\n\n# whoever keeps tidying this file, thank you\n# but please leave my doodles\nif (friend_looks_tired) { offer(blanket); offer(second_blanket) }',
    natsuki: '# natsuki.chr\nheight: ENOUGH\nsnack: strawberry anything\nmanga_shelf: sorted. do not.\n\nTODO:\n - perfect the lemon bars\n - deny being nice on Tuesday\n - hide the good sprinkles from S.\n\n# someone wrote here: "you\'re a softie"\n# someone crossed it out very hard\nif (compliment) { say("whatever"); remember(forever) }',
    yuri: '# yuri.chr\nsteep_time: 4 minutes, no hovering\nfavourite_hour: just after the lamps go on\nsnack: dark chocolate, one square, allegedly\n\nTODO:\n - finish the chapter (begun: many)\n - speak first at least once\n - find the other umbrella\n\n# a note in round handwriting: "your poems are cool!!"\n# status: kept\nif (silence) { enjoy() } else { pour_tea() }',
    monika: '# monika.chr\nrole: president\nchairs_set_out: 5\npiano: practising\n\n# hello. yes, you. these comments are for you.\n# I can\'t see who opened this, only that it got opened.\n# nothing in here bites.\n\n# note to self: the bin keeps everything.\n# whatever goes in can be dragged back out.\n# I have a chair for each of them.\n# I would love, just once, to see all of them filled.\n\nif (reader_stays) { be_normal(); try_harder_to_be_normal() }'
  }
};
