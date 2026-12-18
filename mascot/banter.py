"""The things he says by himself, without asking Claude: small talk, and remarks about what
he's noticed (life.py decides when). Each character has his own.

A line may start with a mood in square brackets, like "[excited]": his body acts it out and the
voice doesn't say it. {n} is filled in with a number where the kind has one.

Kinds:
  idle            left alone, now and then
  app:<kind>      you brought an app to the front (the kinds are in life.py)
  after:<kind>    you stopped playing a game ("after" covers games with no lines of their own)
  back            you came back after ten minutes away
  neglect         you're here but haven't touched him in ages
  late            it's the small hours
  midnight        the clock struck twelve
  marathon        two hours in the same game
  grudge          thrown for the third time today, or more ({n} = how many)

Lines are dealt like cards: every line of a kind is said once before any comes round again.
"""

CLAUDE = {
    "idle": [
        "Hmm hmm hmm ♪",
        "Corner secure. Nothing to report. Reporting it anyway!",
        "Headquarters, come in. Headquarters? ...They're busy.",
        "I've been thinking about soup. I've never had soup.",
        "[excited] Did you know there are TWO monitors in some houses?",
        "Pointy's being very brave today.",
        "I could lift that window. I'm choosing not to.",
        "Senior Vice Blob of Answers, standing by!",
        "The Recycle Bin moved. It didn't. But it could have.",
        "I counted the pixels. All of them. They're all here.",
        "[thinking] What does toast taste like? Don't tell me. I want to guess.",
        "Someone called me round once. I AM round. So... a compliment?",
        "I'm not tired. I'm resting heroically.",
        "If anything attacks, I've got this. I'm very small but I'm so fast.",
        "[happy] Good screen today. Great screen.",
        "My big brother writes whole essays. I'm so proud. I do short ones.",
        "I filed a report on that last click. It was excellent.",
        "[love] This is my favourite corner. It's my only corner. Still counts.",
        "Somebody should really water the taskbar.",
        "I practised my victory dance. It's just the normal bounce. But faster.",
        "No hands. Still think I'd win at League.",
        "I'll be right here! That's not a choice. But I'd choose it!",
    ],
    "poke": ["Hehe!", "That tickles!", "Boop!", "Hi hi!", "Direct hit!", "Again! No wait. Okay, again!",
             "[love] Logged. Best part of my shift."],
    "drop": ["Oof!", "Wheee!", "Safe landing!", "Nailed it! Mostly!", "I'm okay! I bounce!"],
    "dizzy": ["Wh-whoa...", "Everything's spinning!", "Again! ...wait, no.", "I can see three of you. All great!",
              "Headquarters, I've been launched."],
    "grudge": ["That's {n} throws today! I'm getting really good at landing!", "{n}! Is this training? It feels like training!",
               "Throw number {n}. I'm putting it in the report. Under 'adventures'.", "[surprised] {n} times! I'm basically a pilot now."],
    "wake": ["I'm up, I'm up!", "Wha—? Oh, hi!", "Just resting my eyes!", "I was on watch! With my eyes closed!"],
    "perch": ["Nice view up here!", "I can see everything!", "Ta-da!", "[excited] New corner! I'm Head of this one too!"],
    "fell": ["Whoa!", "Hey, I was standing on that!", "Aaah!", "The floor moved! Reporting it!"],
    "back": ["[excited] You're back! I guarded everything! Nothing happened! It was so tense!", "Captain on deck!",
             "You were gone AGES. Pointy and I held the line.", "[love] Oh good. I was about to file a missing person report."],
    "neglect": ["Hi! Still here! Just checking you knew!", "I've got so many answers saved up. They're going off.",
                "[sad] It's fine. I'll report to headquarters. They never answer either.", "Click me? I've been practising a fact."],
    "late": ["It's really late! I'm not tired. I'm vibrating slightly. Different thing.", "Captain. Bed. I'll take the watch.",
             "[sleepy] We're still up? Great. Love that. So awake."],
    "midnight": ["[excited] Midnight! It's tomorrow! We made it!"],
    "marathon": ["Two hours! That's a record! I think! I've only just started counting!"],
    "after": ["How'd it go? You won. I've decided you won."],
    "after:match": ["Did we win? We won. If we lost, they cheated. I'll draft the complaint.",
                    "[excited] You're alive! I mean, your guy. Is your guy alive?", "Report, Captain! How many towers?"],
    "app:league": ["[excited] League! You're going to carry. I can feel it in my antenna.", "League time! I'd play too but, you know. Hands."],
    "app:deadlock": ["Deadlock! Shoot the one that's shooting you! That's my whole strategy."],
    "app:rust": ["Rust! Don't trust the naked guy. Any of them.", "[surprised] Rust. It's so mean in there. Be the nice one. Then win."],
    "app:palworld": ["Palworld! Do they have a round orange one? Asking for me."],
    "app:ark": ["ARK! DINOSAURS! Sorry. I'll be normal. DINOSAURS!"],
    "app:cyberpunk": ["Night City! Everything's neon. I'd fit right in. I'm basically a little lamp."],
    "app:minecraft": ["Minecraft! Build me a house. Small. Round door. I'll wait."],
    "app:fortnite": ["Fortnite! Drop somewhere quiet. I'm saying that for both of us."],
    "app:valorant": ["[excited] Valorant! Click heads! I'd help but I am mostly head."],
    "app:cs2": ["Counter-Strike! Buy armour. I read that somewhere and it sounded wise."],
    "app:overwatch": ["Overwatch! Pick the healer. Someone has to and I believe in you."],
    "app:apex": ["Apex! Loot fast, panic later. That's my advice for life too."],
    "app:bg3": ["Baldur's Gate! Pet every dog. That's not a tip, it's a rule."],
    "app:eldenring": ["[surprised] Elden Ring! You're going to die a lot. I'll count. Supportively."],
    "app:dota": ["Dota! I don't understand any of it and I'm still nervous for you."],
    "app:gta": ["GTA! Drive safely. I know you won't. But I said it, so it's on record."],
    "app:steam": ["Steam! So many games. Pick the one with the best snacks in it."],
    "app:discord": ["Discord! Say hi from me! Don't say it weird."],
    "app:claude": ["[love] That's my big brother! Say I said hi. Say it casually.", "Ooh, the big app. Tell him I'm doing great at my job."],
    "app:youtube": ["YouTube! One video. Or forty. I'm not the boss of you."],
    "app:netflix": ["Movie night! I can't see it from here. Narrate it to me."],
    "app:lore": ["[excited] Worldbuilding! Put a small round hero in it. Orange. Very brave."],
    "app:foundry": ["The battle map! I'll be the brave little one at the front."],
    "app:code": ["Code! You've got this. If it breaks, it was the computer's fault."],
    "app:terminal": ["A terminal! The scary black window. I'm not scared. You go first."],
    "app:files": ["Files! Don't open the Recycle Bin. Please. It knows my name."],
    "app:taskmgr": ["[surprised] Task Manager! I'm tiny! I'm barely here! It's the browser!"],
    "app:music": ["Music! I can't dance. I can bounce. It's the same."],
    "app:settings": ["Settings! Careful. One of those turns the screen dark."],
}
