"""Discord Trade Bot 2 – matches O: (offer) and F: (for) posts and tells only the matching users.

Start:  python -m tradebot.bot   (token in .env)
"""
import logging
import os
from pathlib import Path

import discord
from discord import app_commands
from discord.ext import tasks
from dotenv import load_dotenv

from tradebot.parser import parse
from tradebot.store import Match, Store

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("tradebot")

# Channel ids where O:/F: posts are read without pinging the bot (comma separated). Empty = only when the bot is pinged.
TRADE_CHANNELS = {int(c) for c in os.getenv("TRADE_CHANNELS", "").replace(" ", "").split(",") if c}
MAX_AGE_DAYS = int(os.getenv("MAX_AGE_DAYS", "14"))
MAX_NOTIFY = 10   # never message more than 10 people for one post


def fmt(items: list[str]) -> str:
    return ", ".join(f"**{i}**" for i in items)


class TradeBot(discord.Client):
    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = True   # needed to read O:/F: lines (turn it on in the Developer Portal)
        super().__init__(intents=intents, allowed_mentions=discord.AllowedMentions.none())
        self.tree = app_commands.CommandTree(self)
        Path("data").mkdir(exist_ok=True)
        self.store = Store(os.getenv("DB_PATH", "data/trades.sqlite"), MAX_AGE_DAYS)

    async def setup_hook(self):
        register_commands(self)
        guild_id = os.getenv("GUILD_ID")
        if guild_id:
            g = discord.Object(id=int(guild_id))
            self.tree.copy_global_to(guild=g)
            await self.tree.sync(guild=g)
        else:
            await self.tree.sync()
        self.cleanup.start()

    @tasks.loop(hours=6)
    async def cleanup(self):
        n = self.store.expire_old()
        if n:
            log.info("expired %d old listings", n)

    async def on_ready(self):
        log.info("Logged in as %s", self.user)

    async def on_message(self, msg: discord.Message):
        if msg.author.bot or not msg.guild:
            return
        pinged = self.user in msg.mentions
        if not pinged and msg.channel.id not in TRADE_CHANNELS:
            return
        offers, wants = parse(msg.content)
        if not offers and not wants:
            if pinged:
                await self.dm(msg.author, "Write your trade like this:\n```O: what you offer\nF: what you want for it```")
            return
        lid = self.store.add(msg.guild.id, msg.author.id, offers, wants, msg.jump_url)
        matches = self.store.find_matches(lid)[:MAX_NOTIFY]
        await msg.add_reaction("✅" if matches else "📝")   # small public sign, no names
        if matches:
            await self.notify(msg, lid, matches)

    async def notify(self, msg: discord.Message, lid: int, matches: list[Match]):
        poster = msg.author
        lines = []
        for m in matches:
            other = msg.guild.get_member(m.user_id) or await self.fetch_user(m.user_id)
            tag = "⭐ perfect match" if m.perfect else "match"
            text = f"**{tag}** in **{msg.guild.name}** – {poster.mention} just posted a trade:\n"
            if m.they_want:
                text += f"• they offer {fmt(m.they_want)}, which you are looking for\n"
            if m.they_give:
                text += f"• they want {fmt(m.they_give)}, which you offer\n"
            text += f"Post: {msg.jump_url}"
            await self.dm(other, text)
            part = []
            if m.they_give:
                part.append(f"offers {fmt(m.they_give)}")
            if m.they_want:
                part.append(f"wants {fmt(m.they_want)}")
            lines.append(f"• {other.mention} {' and '.join(part)}" + (" ⭐" if m.perfect else "") + (f" – {m.jump_url}" if m.jump_url else ""))
        await self.dm(poster, f"Your trade #{lid} fits {len(matches)} other post(s) in **{msg.guild.name}**:\n" + "\n".join(lines))

    async def dm(self, user: discord.abc.User, text: str):
        """Private message with the @silent flag: only that user sees it, and it does not buzz their phone."""
        try:
            await user.send(text[:1990], silent=True)
        except discord.HTTPException:
            log.info("cannot DM %s (DMs closed)", user)


def register_commands(bot: TradeBot):
    @bot.tree.command(description="Show your open trade posts")
    async def mytrades(interaction: discord.Interaction):
        rows = bot.store.user_listings(interaction.guild_id, interaction.user.id)
        if not rows:
            await interaction.response.send_message("You have no open trades. Post one with `O:` and `F:`.", ephemeral=True)
            return
        text = "\n".join(f"**#{lid}** O: {', '.join(o) or '–'} | F: {', '.join(w) or '–'}" for lid, o, w in rows[:20])
        await interaction.response.send_message(text, ephemeral=True)

    @bot.tree.command(description="Close one of your trade posts (traded or no longer wanted)")
    async def done(interaction: discord.Interaction, trade_id: int):
        ok = bot.store.close(trade_id, interaction.user.id)
        await interaction.response.send_message(f"Trade #{trade_id} closed." if ok else "That is not one of your open trades.", ephemeral=True)

    @bot.tree.command(description="Find matches for one of your open trades again")
    async def matches(interaction: discord.Interaction, trade_id: int):
        mine = [r for r in bot.store.user_listings(interaction.guild_id, interaction.user.id) if r[0] == trade_id]
        if not mine:
            await interaction.response.send_message("That is not one of your open trades.", ephemeral=True)
            return
        found = bot.store.find_matches(trade_id)[:MAX_NOTIFY]
        if not found:
            await interaction.response.send_message("No matches yet – you get a private message as soon as someone fits.", ephemeral=True)
            return
        text = "\n".join(f"• <@{m.user_id}> offers {', '.join(m.they_give) or '–'} / wants {', '.join(m.they_want) or '–'}"
                         + (" ⭐" if m.perfect else "") for m in found)
        await interaction.response.send_message(text, ephemeral=True)   # ephemeral = only you see it


def main():
    token = os.getenv("DISCORD_TOKEN")
    if not token:
        raise SystemExit("DISCORD_TOKEN is missing. Copy .env.example to .env and put your bot token in it.")
    TradeBot().run(token, log_handler=None)


if __name__ == "__main__":
    main()
