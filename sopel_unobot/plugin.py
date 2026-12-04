"""sopel-UnoBot

Play UNO on IRC with the help of your Sopel bot!

This file is covered under the project license, located in LICENSE.md
"""
from __future__ import annotations

import os

from sopel import plugin

from .constants import (
    YES,
    NO,
    STRINGS,
    LOCK,
)
from .game import UnoBot


def setup(bot):
    bot.memory['UnoBot'] = UnoBot(os.path.join(bot.config.core.homedir, 'unoscores.txt'))


def shutdown(bot):
    del bot.memory['UnoBot']


@plugin.commands('uno')
@plugin.example(".uno")
@plugin.priority('high')
@plugin.require_chanmsg
def unostart(bot, trigger):
    """
    Start UNO in the current channel.
    """
    bot.memory['UnoBot'].start(bot, trigger)


@plugin.commands('unostop')
@plugin.example(".unostop")
@plugin.priority('high')
@plugin.require_chanmsg
def unostop(bot, trigger):
    """
    Stops an UNO game in progress.
    """
    bot.memory['UnoBot'].stop(bot, trigger)


@plugin.rule('^join$')
@plugin.priority('high')
@plugin.require_chanmsg
def unojoin(bot, trigger):
    bot.memory['UnoBot'].join(bot, trigger)


@plugin.rule('^quit$')
@plugin.priority('high')
@plugin.require_chanmsg
def unoquit(bot, trigger):
    bot.memory['UnoBot'].quit(bot, trigger)


@plugin.commands('unokick')
@plugin.priority('high')
@plugin.require_chanmsg
def unokick(bot, trigger):
    bot.memory['UnoBot'].kick(bot, trigger)


@plugin.commands('deal')
@plugin.priority('medium')
@plugin.require_chanmsg
def unodeal(bot, trigger):
    bot.memory['UnoBot'].deal(bot, trigger)


@plugin.commands('play')
@plugin.priority('medium')
@plugin.require_chanmsg
def unoplay(bot, trigger):
    bot.memory['UnoBot'].play(bot, trigger)


@plugin.commands('draw')
@plugin.priority('medium')
@plugin.require_chanmsg
def unodraw(bot, trigger):
    bot.memory['UnoBot'].draw(bot, trigger)


@plugin.commands('pass')
@plugin.priority('medium')
@plugin.require_chanmsg
def unopass(bot, trigger):
    bot.memory['UnoBot'].pass_(bot, trigger)


@plugin.commands('fuck')
@plugin.rule('fuck')
@plugin.priority('medium')
@plugin.require_chanmsg
def fml(bot, trigger):
    bot.memory['UnoBot'].fml(bot, trigger)


@plugin.commands('cards')
@plugin.example(".cards")
@plugin.priority('medium')
@plugin.require_chanmsg
def unocards(bot, trigger):
    """
    Retrieve your current UNO hand for the current channel's game.
    """
    bot.memory['UnoBot'].send_cards(bot, trigger)


@plugin.commands('counts')
@plugin.example(".counts")
@plugin.priority('medium')
@plugin.require_chanmsg
def unocounts(bot, trigger):
    """
    Sends current UNO card counts to the channel, if a game is in progress.
    """
    bot.memory['UnoBot'].send_counts(bot, trigger)


@plugin.commands('unocolor', 'unocolour', 'unocolors', 'unocolours')
@plugin.example(".unocolor off")
@plugin.priority('low')
def unocolor(bot, trigger):
    """
    Set colored cards on or off. Disabling color will present cards in an alternate format.
    """
    bot.memory['UnoBot'].set_card_colors(bot, trigger)


@plugin.commands('unotheme')
@plugin.example(".unotheme dark")
@plugin.priority('low')
def unotheme(bot, trigger):
    """
    Sets your UNO card theme to have a dark/light background. Clear your theme setting with "default".
    """
    UnoBot.set_card_theme(bot, trigger)


@plugin.commands('unohelp')
@plugin.example(".unohelp")
@plugin.priority('low')
def unohelp(bot, trigger):
    """
    Shows some basic help for UNO game-play.
    """
    p = bot.config.core.help_prefix
    bot.reply(STRINGS['HELP_INTRO'])
    for line in STRINGS['HELP_LINES']:
        bot.notice(line.replace('%p', p), trigger.nick)


@plugin.commands('unotop')
@plugin.example(".unotop")
@plugin.priority('low')
@plugin.rate(900)
def unotop(bot, trigger):
    """
    Shows the top 5 players by score. Unlike most UNO commands, can be sent in a PM.
    """
    bot.memory['UnoBot'].rankings(bot, trigger, YES)


@plugin.commands('unorank')
@plugin.example(".unorank")
@plugin.example(".unorank UnoAddict")
@plugin.priority('low')
def unorank(bot, trigger):
    """
    Shows the ranking, by accumulated UNO points, of the calling player or the specified nick.
    """
    bot.memory['UnoBot'].rankings(bot, trigger, NO)


@plugin.commands('unogames')
@plugin.priority('high')
@plugin.require_admin
def unogames(bot, trigger):
    chans = []
    active = 0
    pending = 0
    with LOCK:
        for chan, game in bot.memory['UnoBot'].games.items():
            if game.startTime:
                chans.append(chan)
                active += 1
            else:
                chans.append(chan + " (pending)")
                pending += 1
    if not len(chans):
        bot.say('No UNO games in progress, %s.' % trigger.nick)
        return
    g_active = "channel" if active == 1 else "channels"
    g_pending = "channel" if pending == 1 else "channels"
    chanlist = ", ".join(chans[:-2] + [" and ".join(chans[-2:])])
    bot.reply(
        "UNO is pending deal in %d %s and in progress in %d %s: %s."
        % (pending, g_pending, active, g_active, chanlist))


@plugin.commands('unomove')
@plugin.priority('high')
@plugin.example('.unomove #anotherchannel')
def unomove(bot, trigger):
    """
    Lets the game owner or a bot admin move an UNO game from one channel to another,
    assuming there's no game happening in that channel.
    """
    bot.memory['UnoBot'].move_game(bot, trigger)


# Track nick changes
@plugin.event('NICK')
@plugin.rule('.*')
@plugin.priority('high')
def uno_glue(bot, trigger):
    bot.memory['UnoBot'].nick_change(bot, trigger)
