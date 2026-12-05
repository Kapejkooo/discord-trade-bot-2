# Discord Trade Bot 2 – O:/F: matcher

Members post what they **offer** and what they want **for** it:

```
O: AK Redline, 2x gold bar
F: Karambit
```

The bot remembers every post and checks it against all other open posts on the server.
When something fits, **only the people involved get a private, silent message** – nobody else sees it
and phones don't buzz (Discord's `@silent` flag):

- the poster gets a list of everyone who offers what they want or wants what they offer
- every matching user gets a message with a link to the new post
- ⭐ **perfect match** = both sides have what the other wants

In the channel there is only a small reaction: ✅ (matches found) or 📝 (saved, waiting for a match).

## How posts are read

- In the channels listed in `TRADE_CHANNELS` every message with `O:` / `F:` lines is read.
- Anywhere else, ping the bot in the message: `@TradeBot O: sword F: 50 gems`.
- Also understood: `offer:`, `for:`, `want:`; items separated by `,` `/` `+` `and`.
- Items are compared after cleaning: `2x Gold Bars` = `gold bar x3` = `Gold bar`.
- Posts expire after 14 days (`MAX_AGE_DAYS`).

| Slash command | What it does (answer only you can see) |
| --- | --- |
| `/mytrades` | your open posts with their numbers |
| `/matches <id>` | search matches for one of your posts again |
| `/done <id>` | close a post when the trade is done |

## Tech

Python 3.12 · discord.py 2 · SQLite · pytest · Docker · GitHub Actions

```
tradebot/parser.py   reads O:/F: lines, cleans item names
tradebot/store.py    SQLite + matching (no Discord code, fully tested)
tradebot/bot.py      Discord events, private silent messages, slash commands
tests/               11 tests for parser and matching
```

## Run it

1. https://discord.com/developers/applications → your app → **Bot** → copy the token and turn on
   **Message Content Intent**.
2. `cp .env.example .env`, put the token in, optionally the trade channel ids.
3. Invite with the scopes `bot applications.commands` and the permissions *Send Messages, Add Reactions, Read Message History*.
4. `pip install -r requirements.txt && python -m tradebot.bot` – or `docker build -t trade-bot-2 . && docker run --env-file .env -v $PWD/data:/app/data trade-bot-2`

Tests: `pip install -r requirements-dev.txt && python -m pytest`

Members need to allow direct messages from server members, otherwise they can still use `/matches`.

MIT licence – Kacper Nowochodzki
