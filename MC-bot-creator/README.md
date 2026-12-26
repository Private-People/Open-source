# MC Bot Creator

[fixes](#v30-fixes) 

[usage](#usage) 

[help](#help) 

[source](#source)

`bot.py` — minimal-RAM Minecraft offline-mode swarm bot.

**Version:** v23

### v30 fixes
- Adds all bots before starting chat spam.

### Usage

**1 bot (debug):**
```bash
python bot.py --server "server.example.com" --name bot --bots 1 --v 26.3 --debug
```

**10 bots:**
```bash
python bot.py --server "server.example.com" --name bot --bots 10 --v 26.3
```

**With chat enabled:**
```bash
python bot.py --server "mawwrr.aternos.me" --name lo34l2 --v 26.3 --proto 777 --delay 0.5 --chat "Team PrP has hacked this server!" --chat-enable --bots 5 --chat-gap 0.2
```

### Help
```bash
python bot.py --help
```

### Source
https://github.com/Private-People/Open-source/tree/main/MC-bot-creator

Main repo: https://github.com/Private-People/Open-source/tree/main
