"""sopel-UnoBot constants"""
from __future__ import annotations

import threading


# very bad smell: global lock constant
# TODO: refactor this nonsense
LOCK = threading.Lock()

# Boolean constants
YES = WIN = STOP = True
NO = False

# Card-related stuff
HAND_SIZE = 7
MINIMUM_HAND_FOR_JOIN = 5
# nb: don't sort card values to ensure 0 is ALWAYS first
COLORED_CARD_NUMS = ['0', '1', '2', '3', '4', '5', '6', '7', '8', '9', 'R', 'S', 'D2']
CARD_COLORS = 'RGBY'
SPECIAL_CARDS = ['W', 'WD4']

# Color modes
COLORS_ON = 1
COLORS_OFF = 0

# Display themes
THEME_NONE = 0
THEME_DARK = 1
THEME_LIGHT = 2
THEMES = {
    'default': THEME_NONE,
    'dark':    THEME_DARK,
    'light':   THEME_LIGHT,
}
THEME_NAMES = dict((v, n) for (n, v) in THEMES.items())

STRINGS = {
    'GAME_STARTED':    "IRC-UNO started by %s - Type join to join!",
    'GAME_STOPPED':    "Game stopped.",
    'REMOTE_STOP':     "Game stopped in %s by %s.",
    'CANT_STOP':       "%s is the game owner, you can't stop it!",
    'DEALING_IN':      "Dealing %s into the game as player #%s!",
    'DEALING_BACK':    "Here, %s, I saved your cards. You're back in the game as player #%s.",
    'JOINED':          "Dealing %s into the game as player #%s!",
    'CANT_JOIN':       "Can't join you to this game, %s. Wait for the next one.",
    'NICK_CHANGED':    "Followed your nick change from %s to %s. You're still in the %s UNO game!",
    'NOT_PLAYING':     "You aren't a player in this UNO game!",
    'ENOUGH':          "There are enough players to deal now.",
    'NOT_STARTED':     "Game not started.",
    'NOT_IN_CHANNEL':  "I'm not in %s, so I can't move the game there.",
    'NEED_CHANNEL':    "I need a channel name to move to.",
    'CANT_MOVE':       "Only %s can move the game.",
    'CHANNEL_IN_USE':  "Channel %s already has an UNO game in progress.",
    'GAME_MOVED':      "%s UNO game moved to %s.",
    'MOVED_FROM':      "Note: %s moved an UNO game here from %s.",
    'NOT_ENOUGH':      "Not enough players to deal yet.",
    'NEEDS_TO_DEAL':   "%s needs to deal.",
    'ALREADY_DEALT':   "Already dealt.",
    'ON_TURN':         "It's %s's turn.",
    'DONT_HAVE':       "You don't have that card!",
    'DOESNT_PLAY':     "That card can't be played now.",
    'NO_RENEGING':     "Reneging is not allowed: You may only play the drawn card after drawing.",
    'UNO':             "UNO! %s has ONE card left!",
    'WIN':             "We have a winner: %s!!! This game took %s",
    'DRAWN_ALREADY':   "You've already drawn, either play or pass.",
    'DRAWN_CARD':      "You drew: %s",
    'DRAW_FIRST':      "You have to draw first.",
    'PASSED':          "%s passed!",
    'NO_SCORES':       "No scores yet",
    'YOUR_RANK':       "%s is ranked #%d in UNO, having accumulated %d %s from %d %s.",
    'NOT_RANKED':      "%s hasn't finished an UNO game, and thus has no rank yet.",
    'SCORE_ROW':       "#%s %s (%d %s in %d %s (%d won), %s wasted)",
    'TOP_CARD':        "%s's turn. Top Card: %s",
    'YOUR_CARDS':      "Your cards (%d): %s",
    'NEXT_START':      "Next: ",
    'SB_START':        "Standings: ",
    'SB_PLAYER':       "%s (%d %s)",
    'D2':              "%s draws two and is skipped!",
    'CARDS':           "Cards: %s",
    'WD4':             "%s draws four and is skipped!",
    'SKIPPED':         "%s is skipped!",
    'REVERSED':        "Order reversed!",
    'GAINS':           "%s gains %s %s!",
    'PLAYER_QUIT':     "Removing %s (player #%d) from the current UNO game.",
    'PLAYER_KICK':     "Kicking %s (player #%d) from the game at %s's request.",
    'OWNER_LEFT':      "Game owner left! New owner: %s",
    'CANT_KICK':       "Only %s or a bot admin can kick players from the game.",
    'CANT_CONTINUE':   "You need at least two people to play UNO. RIP.",
    'BAD_COLOR_OPT':   "You must specify on or off for card colors.",
    'COLOR_SET_ON':    "Will use color codes on your UNO turn.",
    'COLOR_SET_OFF':   "Will print colors on your UNO turn.",
    'COLOR_SET_CUR':   "Current UNO card color code setting: %s.",
    'THEME_CURRENT':   "You are currently using the %s card theme.",
    'THEME_NEEDED':    "You must specify one of the available themes: %s",
    'THEME_SET':       "Will use the %s card theme on your UNO turn.",
    'HELP_INTRO':      "I am sending you UNO help privately. If you do not see it, configure your client to show "
                       "non-server notices in the current channel. Cards are sent the same way during game-play.",
    'HELP_LINES':      ["UNO is played using the %pplay, %pdraw, and %ppass commands.",
                        "To play a card, say %pplay c f (where c = r/g/b/y and f = the card's face value). e.g. "
                        "%pplay r 2 to play a red 2 or %pplay b d2 to play a blue D2.",
                        "Wild (W) and Wild Draw 4 (WD4) cards are played as %pplay w[d4] c (where c = the color you "
                        "wish to change the discard pile to).",
                        "If you cannot play a card on your turn, you must %pdraw. If that card is not playable, you "
                        "must %ppass (forfeiting your turn).",
                        "Use %punotheme (dark|light) if you are having trouble reading your cards to give them a "
                        "dark/light background color, respectively. Use %punotheme default to reset it.",
                        "Alternatively, do %punocolors off to use an alternate presentation format that doesn't "
                        "use color codes at all."],
    'PLAY_SYNTAX':     "Command syntax error. You must use e.g. %pplay r 3 or %pplay w y.",
}
