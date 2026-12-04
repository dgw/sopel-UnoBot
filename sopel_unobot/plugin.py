"""sopel-UnoBot

Play UNO on IRC with the help of your Sopel bot!

This file is covered under the project license, located in LICENSE.md
"""
from __future__ import annotations

from datetime import datetime, timedelta
import json
import os
import random
import threading

from sopel import plugin, tools
from sopel.formatting import colors, CONTROL_BOLD, CONTROL_COLOR, CONTROL_NORMAL

from .constants import (
    YES,
    WIN,
    STOP,
    NO,
    HAND_SIZE,
    MINIMUM_HAND_FOR_JOIN,
    COLORED_CARD_NUMS,
    CARD_COLORS,
    SPECIAL_CARDS,
    COLORS_ON,
    COLORS_OFF,
    THEME_NONE,
    THEME_DARK,
    THEME_LIGHT,
    THEMES,
    THEME_NAMES,
    STRINGS,
)

lock = threading.RLock()


class UnoGame:
    def __init__(self, trigger):
        self.owner = trigger.nick
        self.channel = trigger.sender
        self.deck = []
        self.players = {self.owner: []}
        self.deadPlayers = {}
        self.playerOrder = [self.owner]
        self.currentPlayer = 0
        self.previousPlayer = None
        self.topCard = None
        self.way = 1
        self.drawn = NO
        self.smallestHand = HAND_SIZE
        self.deck = []
        self.startTime = None
        self.dealt = NO

    def join(self, bot, trigger):
        with lock:
            if trigger.nick not in self.players:
                if self.smallestHand < MINIMUM_HAND_FOR_JOIN and trigger.nick not in self.deadPlayers:
                    bot.say(STRINGS['CANT_JOIN'] % trigger.nick)
                    return
                self.players[trigger.nick] = []
                self.playerOrder.append(trigger.nick)
                if self.deck:
                    if trigger.nick in self.deadPlayers:
                        self.players[trigger.nick] = self.deadPlayers.pop(trigger.nick)
                        bot.say(STRINGS['DEALING_BACK'] % (
                            trigger.nick, self.playerOrder.index(trigger.nick) + 1
                        ))
                        return
                    for i in range(0, HAND_SIZE):
                        self.players[trigger.nick].append(self.get_card())
                    bot.say(STRINGS['DEALING_IN'] % (
                        trigger.nick, self.playerOrder.index(trigger.nick) + 1
                    ))
                else:
                    bot.say(STRINGS['JOINED'] % (
                        trigger.nick, self.playerOrder.index(trigger.nick) + 1
                    ))
                    if len(self.players) > 1:
                        bot.notice(STRINGS['ENOUGH'], self.owner)

    def quit(self, bot, trigger):
        player = trigger.nick
        if player not in self.players:
            return
        with lock:
            playernum = self.playerOrder.index(player) + 1
            bot.say(STRINGS['PLAYER_QUIT'] % (player, playernum))
            return self.remove_player(bot, player)

    def kick(self, bot, trigger):
        if trigger.nick != self.owner and not trigger.admin:
            bot.say(STRINGS['CANT_KICK'] % self.owner)
            return
        player = tools.Identifier(trigger.group(3))
        with lock:
            if player not in self.players:
                return
            if player == trigger.nick:
                return self.quit(bot, trigger)
            playernum = self.playerOrder.index(player) + 1
            bot.say(STRINGS['PLAYER_KICK'] % (player, playernum, trigger.nick))
            return self.remove_player(bot, player)

    def deal(self, bot, trigger):
        if len(self.players) < 2:
            bot.say(STRINGS['NOT_ENOUGH'])
            return
        if len(self.deck):
            bot.say(STRINGS['ALREADY_DEALT'])
            return
        if trigger.nick != self.owner and not trigger.admin:
            bot.say(STRINGS['NEEDS_TO_DEAL'] % self.owner)
            return
        with lock:
            self.startTime = datetime.now()
            self.deck = self.create_deck()
            for i in range(0, HAND_SIZE):
                for p in self.players:
                    self.players[p].append(self.get_card())
            self.topCard = self.get_card()
            while self.topCard in ['W', 'WD4']:
                self.topCard = self.get_card()
            self.dealt = YES
            self.currentPlayer = random.randrange(len(self.players))  # issue #6
            self.card_played(bot, self.topCard)
            self.show_on_turn(bot)

    def play(self, bot, trigger):
        if not self.deck:
            return
        if trigger.nick not in self.players:
            bot.notice(STRINGS['NOT_PLAYING'], trigger.nick)
            return
        if trigger.nick != self.playerOrder[self.currentPlayer]:
            bot.say(STRINGS['ON_TURN'] % self.playerOrder[self.currentPlayer])
            return

        try:
            color, card = trigger.group(3).upper(), trigger.group(4).upper()  # raises AttributeError if either missing

            # some gymnastics to support both '.play r d2' and '.play d2 r'
            if color not in CARD_COLORS:
                color, card = card, color
            elif card not in (COLORED_CARD_NUMS + SPECIAL_CARDS):
                color, card = card, color
            if color in CARD_COLORS and card in (COLORED_CARD_NUMS + SPECIAL_CARDS):
                if card in SPECIAL_CARDS:
                    searchcard = card
                else:
                    searchcard = color + card
            else:  # raise InvalidCardError to indicate that arguments were not valid
                raise InvalidCardError("Card color or value invalid")
        except (AttributeError, InvalidCardError):  # insufficient arguments or invalid card
            bot.notice(STRINGS['PLAY_SYNTAX'].replace('%p', bot.config.core.help_prefix), trigger.nick)
            return

        with lock:
            pl = self.currentPlayer
            if searchcard not in self.players[self.playerOrder[pl]]:
                bot.notice(STRINGS['DONT_HAVE'], self.playerOrder[pl])
                return
            playcard = color + card
            if not self.card_playable(playcard):
                bot.notice(STRINGS['DOESNT_PLAY'],
                           self.playerOrder[pl])
                return
            if self.card_reneges(playcard):
                bot.notice(STRINGS['NO_RENEGING'],
                           self.playerOrder[pl])
                return
            self.drawn = NO
            self.players[self.playerOrder[pl]].remove(searchcard)
            hand_size = len(self.players[self.playerOrder[pl]])
            if hand_size < self.smallestHand:
                self.smallestHand = hand_size

            self.inc_player()
            self.card_played(bot, playcard)

            if len(self.players[self.playerOrder[pl]]) == 1:
                bot.say(STRINGS['UNO'] % self.playerOrder[pl])
            elif len(self.players[self.playerOrder[pl]]) == 0:
                return WIN
            self.show_on_turn(bot)

    def draw(self, bot, trigger):
        if not self.deck:
            return
        if trigger.nick not in self.players:
            bot.notice(STRINGS['NOT_PLAYING'], trigger.nick)
            return
        if trigger.nick != self.playerOrder[self.currentPlayer]:
            bot.say(STRINGS['ON_TURN'] % self.playerOrder[self.currentPlayer])
            return
        with lock:
            if self.drawn:
                bot.notice(STRINGS['DRAWN_ALREADY'],
                           self.playerOrder[self.currentPlayer])
                return
            c = self.get_card()
            self.drawn = c
            self.players[self.playerOrder[self.currentPlayer]].append(c)
        bot.notice(STRINGS['DRAWN_CARD'] % self.render_cards(bot, [c], trigger.nick), trigger.nick)

    def pass_(self, bot, trigger):
        if not self.deck:
            return
        if trigger.nick not in self.players:
            bot.notice(STRINGS['NOT_PLAYING'], trigger.nick)
            return
        with lock:
            if trigger.nick != self.playerOrder[self.currentPlayer]:
                bot.say(STRINGS['ON_TURN'] % self.playerOrder[self.currentPlayer])
                return
            if not self.drawn:
                bot.notice(STRINGS['DRAW_FIRST'],
                           self.playerOrder[self.currentPlayer])
                return
            self.drawn = NO
            bot.say(STRINGS['PASSED'] % self.playerOrder[self.currentPlayer])
            self.inc_player()
        self.show_on_turn(bot)

    def fml(self, bot, trigger):
        if not self.deck or trigger.nick not in self.players:
            return
        with lock:
            if trigger.nick != self.playerOrder[self.currentPlayer]:
                return
            if self.drawn:
                self.pass_(bot, trigger)
            else:
                self.draw(bot, trigger)

    def show_on_turn(self, bot):
        with lock:
            pl = self.playerOrder[self.currentPlayer]
            bot.say(STRINGS['TOP_CARD'] % (pl, self.render_cards(bot, [self.topCard], pl)))
            self.send_cards(bot, self.playerOrder[self.currentPlayer])
            self.send_next(bot)

    def send_cards(self, bot, who):
        with lock:
            if not self.startTime:
                bot.notice(STRINGS['NOT_STARTED'], who)
                return
            if who not in self.players:
                bot.notice(STRINGS['NOT_PLAYING'], who)
                return
            cards = self.players[who]
            bot.notice(STRINGS['YOUR_CARDS'] % (len(cards), self.render_cards(bot, cards, who)), who)

    def send_next(self, bot):
        with lock:
            bot.notice(STRINGS['NEXT_START'] + self.render_counts(), self.playerOrder[self.currentPlayer])

    def send_counts(self, bot):
        if self.startTime:
            bot.say(STRINGS['SB_START'] + self.render_counts(YES))
        else:
            bot.say(STRINGS['NOT_STARTED'])

    def render_counts(self, full=NO):
        with lock:
            if full:
                stop = len(self.players)
                inc = abs(self.way)
                plr = 0
            else:
                stop = self.currentPlayer
                inc = self.way
                plr = stop + inc
                if plr == len(self.players):
                    plr = 0
                if plr < 0:
                    plr = len(self.players) - 1
            arr = []
            while plr != stop:
                cards = len(self.players[self.playerOrder[plr]])
                g_cards = "card" if cards == 1 else "cards"
                arr.append(STRINGS['SB_PLAYER'] % (self.playerOrder[plr], cards, g_cards))
                plr += inc
                if plr == len(self.players) and not full:
                    plr = 0
                if plr < 0:
                    plr = len(self.players) - 1
        return ' - '.join(arr)

    @staticmethod
    def render_cards(bot, cards, who):
        cards = sorted(cards)
        wilds = []
        for card in cards:
            if 'W' in card:
                cards.remove(card)
                wilds.append(card)
        cards.extend(sorted(wilds))
        if UnoBot.get_card_colors(bot, who):
            return UnoGame._render_colored_cards(cards, UnoBot.get_card_theme(bot, who))
        else:
            return UnoGame._render_nocolor_cards(cards)

    @staticmethod
    def _render_nocolor_cards(cards):
        ret = []
        for card in cards:
            if card in ['W', 'WD4']:  # unplayed wilds have no color, so just render & move on
                ret.append('[%s]' % card)
                continue
            if 'W' in card:  # played wilds need to be displayed as '*'
                card = card[0] + '*'
            ret.append('%s[%s]' % (card[0], card[1:]))
        return ' '.join(ret)

    @staticmethod
    def _render_colored_cards(cards, theme=THEME_NONE):
        card_tmpl = CONTROL_COLOR + '%s%s[%s]'
        background = ''
        bold = ''
        blue_code = colors.LIGHT_BLUE
        green_code = colors.LIGHT_GREEN
        red_code = colors.RED
        yellow_code = colors.YELLOW
        wild_code = colors.BLACK
        if theme:
            if theme == THEME_DARK:
                background = ',' + colors.BLACK
                bold = CONTROL_BOLD
                wild_code = colors.LIGHT_GREY
            elif theme == THEME_LIGHT:
                background = ',' + colors.LIGHT_GREY
                bold = CONTROL_BOLD
                green_code = colors.GREEN
                yellow_code = colors.ORANGE
        ret = []
        for card in cards:
            if card in ['W', 'WD4']:  # unplayed wilds are a special case that bypasses the normal colorization
                ret.append(card_tmpl % (wild_code, background, card))
                continue
            if 'W' in card:  # played wilds must display as '*' instead of 'W' or 'WD4'
                card = card[0] + '*'
            color_code = ''
            if card[0] == 'B':
                color_code = blue_code
            if card[0] == 'G':
                color_code = green_code
            if card[0] == 'R':
                color_code = red_code
            if card[0] == 'Y':
                color_code = yellow_code
            t = card_tmpl % (color_code, background, card[1:])
            ret.append(t)
        return bold + ''.join(ret) + CONTROL_NORMAL

    def card_playable(self, card):
        if 'W' in card and card[0] in CARD_COLORS:
            return YES
        with lock:
            if 'W' in self.topCard:
                return card[0] == self.topCard[0]
            return ((card[0] == self.topCard[0]) or
                    (card[1] == self.topCard[1])) and ('W' not in card)

    def card_reneges(self, card):
        if self.drawn and card != self.drawn:
            if card[1:] == self.drawn:
                return NO
            else:
                return YES
        else:
            return NO

    def card_played(self, bot, card):
        with lock:
            pl = self.playerOrder[self.currentPlayer]
            if 'D2' in card:
                bot.say(STRINGS['D2'] % pl)
                z = [self.get_card(), self.get_card()]
                bot.notice(STRINGS['CARDS'] % self.render_cards(bot, z, pl), pl)
                self.players[pl].extend(z)
                self.inc_player()
            elif 'WD4' in card:
                bot.say(STRINGS['WD4'] % pl)
                z = [self.get_card(), self.get_card(), self.get_card(),
                     self.get_card()]
                bot.notice(STRINGS['CARDS'] % self.render_cards(bot, z, pl), pl)
                self.players[pl].extend(z)
                self.inc_player()
            elif 'S' in card or (len(self.playerOrder) == 2 and card[1] == 'R' and 'W' not in card):  # issue #25
                bot.say(STRINGS['SKIPPED'] % pl)
                self.inc_player()
            elif card[1] == 'R' and 'W' not in card:
                bot.say(STRINGS['REVERSED'])
                self.way = -self.way
                self.inc_player()
                self.inc_player()
            self.topCard = card

    def get_card(self):
        with lock:
            ret = self.deck.pop(0)
            if not self.deck:
                self.deck = self.create_deck()
        return ret

    def create_deck(self):
        new_deck = []
        for card in (COLORED_CARD_NUMS + COLORED_CARD_NUMS[1:]):
            for color in CARD_COLORS:
                new_deck.append(color + card)
        for card in SPECIAL_CARDS:
            new_deck.extend([card] * 4)

        new_deck *= 2

        if self.dealt:  # don't filter the deck if no cards have been dealt yet
            new_deck.remove(self.topCard)
            for hand in self.players:
                for card in hand:
                    new_deck.remove(card)

        random.shuffle(new_deck)
        random.shuffle(new_deck)
        return new_deck

    def inc_player(self):
        with lock:
            self.previousPlayer = self.currentPlayer
            self.currentPlayer += self.way
            if self.currentPlayer == len(self.players):
                self.currentPlayer = 0
            if self.currentPlayer < 0:
                self.currentPlayer = len(self.players) - 1

    def remove_player(self, bot, player):
        if len(self.players) == 1:
            return STOP
        if player not in self.players:
            return
        with lock:
            pl = self.playerOrder.index(player)
            removedPlayer = self.players.pop(player)
            self.playerOrder.remove(player)
            if self.startTime:
                self.deadPlayers[player] = removedPlayer  # issue 49
                if player == self.owner:
                    self.owner = self.playerOrder[0]
                    if len(self.players) > 1:
                        bot.say(STRINGS['OWNER_LEFT'] % self.owner)
                    else:
                        return STOP
                if self.way < 0 and pl <= self.currentPlayer:
                    self.inc_player()
                elif pl < self.currentPlayer:
                    self.way *= -1
                    self.inc_player()
                    self.way *= -1
                if self.currentPlayer >= len(self.playerOrder):
                    self.currentPlayer = 0
                if self.currentPlayer < 0:
                    self.currentPlayer = len(self.playerOrder) - 1
                if len(self.players) > 1:
                    self.show_on_turn(bot)
                else:
                    return STOP
            else:
                if player == self.owner:
                    self.owner = self.playerOrder[0]
                    bot.say(STRINGS['OWNER_LEFT'] % self.owner)

    def nick_change(self, bot, trigger):
        old = trigger.nick
        new = tools.Identifier(trigger)
        if old not in self.players:
            return
        with lock:
            idx = self.playerOrder.index(old)
            self.players[new] = self.players.pop(old)
            self.playerOrder[idx] = new
            if self.owner == old:
                self.owner = new
            bot.notice(STRINGS['NICK_CHANGED'] % (old, new, self.channel), new)

    def game_moved(self, bot, who, oldchan, newchan):
        with lock:
            self.channel = newchan
            bot.msg(self.channel, STRINGS['MOVED_FROM'] % (who, oldchan))
            for player in self.players:
                bot.notice(STRINGS['GAME_MOVED'] % (oldchan, newchan), player)
            bot.msg(oldchan, STRINGS['GAME_MOVED'] % (oldchan, newchan))


class UnoBot:
    def __init__(self, scorefile):
        self.special_scores = {'R': 20, 'S': 20, 'D2': 20, 'WD4': 50, 'W': 50}
        self.scoreFile = scorefile
        self.games = {}

    def start(self, bot, trigger):
        if trigger.sender in self.games:
            self.join(bot, trigger)
        else:
            self.games[trigger.sender] = UnoGame(trigger)
            bot.say(STRINGS['GAME_STARTED'] % self.games[trigger.sender].owner)

    def stop(self, bot, trigger, forced=NO):
        chan = tools.Identifier(trigger.group(3) or trigger.sender)
        if chan not in self.games:
            bot.notice(STRINGS['NOT_STARTED'], trigger.nick)
            return
        game = self.games[chan]
        if trigger.nick == game.owner or trigger.admin or forced:
            if not forced:
                bot.say(STRINGS['GAME_STOPPED'])
                if trigger.sender != chan:
                    bot.say(STRINGS['REMOTE_STOP'] % (trigger.sender, trigger.nick), chan)
            del self.games[chan]
        else:
            bot.say(STRINGS['CANT_STOP'] % game.owner)

    def join(self, bot, trigger):
        if trigger.sender in self.games:
            self.games[trigger.sender].join(bot, trigger)
        else:
            bot.say(STRINGS['NOT_STARTED'])

    def quit(self, bot, trigger):
        if trigger.sender in self.games:
            game = self.games[trigger.sender]
            if game.quit(bot, trigger) == STOP:
                bot.say(STRINGS['CANT_CONTINUE'])
                self.stop(bot, trigger, forced=YES)

    def kick(self, bot, trigger):
        if trigger.sender in self.games:
            game = self.games[trigger.sender]
            if game.kick(bot, trigger) == STOP:
                bot.say(STRINGS['CANT_CONTINUE'])
                self.stop(bot, trigger, forced=YES)

    def deal(self, bot, trigger):
        if trigger.sender not in self.games:
            bot.say(STRINGS['NOT_STARTED'])
            return
        self.games[trigger.sender].deal(bot, trigger)

    def play(self, bot, trigger):
        if trigger.sender not in self.games:
            return
        game = self.games[trigger.sender]
        winner = game.currentPlayer
        if game.play(bot, trigger) == WIN:
            winner = game.playerOrder[winner]
            game_duration = datetime.now() - game.startTime
            hours, remainder = divmod(game_duration.seconds, 3600)
            minutes, seconds = divmod(remainder, 60)
            game_duration = '%.2d:%.2d:%.2d' % (hours, minutes, seconds)
            bot.say(STRINGS['WIN'] % (winner, game_duration))
            self.game_ended(bot, trigger, winner)

    def draw(self, bot, trigger):
        if trigger.sender not in self.games:
            return
        game = self.games[trigger.sender]
        game.draw(bot, trigger)

    def pass_(self, bot, trigger):
        if trigger.sender not in self.games:
            return
        game = self.games[trigger.sender]
        game.pass_(bot, trigger)

    def fml(self, bot, trigger):
        if trigger.sender not in self.games:
            return
        self.games[trigger.sender].fml(bot, trigger)

    def send_cards(self, bot, trigger):
        if trigger.sender not in self.games:
            return
        game = self.games[trigger.sender]
        game.send_cards(bot, trigger.nick)

    def send_counts(self, bot, trigger):
        if trigger.sender not in self.games:
            return
        game = self.games[trigger.sender]
        game.send_counts(bot)

    def rankings(self, bot, trigger, toplist=NO):
        scores = self.get_scores(bot)
        if not scores:
            bot.say(STRINGS['NO_SCORES'])
            return
        order = sorted(scores.keys(), key=lambda k: scores[k]['points'], reverse=YES)
        if toplist:
            i = 1
            for player in order[:5]:
                if not scores[player]['points']:
                    break  # nobody else has any points; stop printing
                g_points = "point" if scores[player]['points'] == 1 else "points"
                g_games = "game" if scores[player]['games'] == 1 else "games"
                bot.say(STRINGS['SCORE_ROW'] %
                        (i, player, scores[player]['points'], g_points, scores[player]['games'], g_games,
                         scores[player]['wins'], timedelta(seconds=int(scores[player]['playtime']))))
                i += 1
        else:
            player = str(trigger.group(3) or trigger.nick)
            try:
                rank = order.index(player) + 1
            except ValueError:
                bot.say(STRINGS['NOT_RANKED'] % player)
                return
            points = scores[player]['points']
            g_points = "point" if points == 1 else "points"
            wins = scores[player]['wins']
            g_wins = "victory" if wins == 1 else "victories"
            bot.say(STRINGS['YOUR_RANK'] % (player, rank, points, g_points, wins, g_wins))

    def game_ended(self, bot, trigger, winner):
        with lock:
            game = self.games[trigger.sender]
            try:
                score = 0
                for p in game.players:
                    for c in game.players[p]:
                        if c[0] == 'W':
                            score += self.special_scores[c]
                        elif c[1] in ['S', 'R', 'D']:
                            score += self.special_scores[c[1:]]
                        else:
                            score += int(c[1])
                bot.say(STRINGS['GAINS'] % (winner, score, 'point' if score == 1 else 'points'))
                self.update_scores(bot, game.players.keys(), winner, score,
                                   (datetime.now() - game.startTime).seconds)
            except Exception as e:
                bot.say("UNO score error: %s" % e)
            del self.games[trigger.sender]

    def update_scores(self, bot, players, winner, score, time):
        with lock:
            scores = self.get_scores(bot)
            winner = str(winner)
            for pl in players:
                pl = str(pl)
                if pl not in scores:
                    scores[pl] = {'games': 0, 'wins': 0, 'points': 0, 'playtime': 0}
                scores[pl]['games'] += 1
                scores[pl]['playtime'] += time
            scores[winner]['wins'] += 1
            scores[winner]['points'] += score
            try:
                with open(self.scoreFile, 'w+') as scorefile:
                    json.dump(scores, scorefile)
            except Exception as e:
                bot.say("Error saving UNO score file: %s" % e)

    def get_scores(self, bot):
        scores = {}
        with lock:
            try:
                with open(self.scoreFile, 'r+') as scorefile:
                    scores = json.load(scorefile)
            except ValueError:
                try:
                    self.convert_score_file(bot)
                    return self.get_scores(bot)
                except ValueError:
                    bot.say("Something has gone horribly wrong with the UNO scores. Please submit an issue on GitHub.")
            except IOError as e:
                bot.say("Error opening UNO scores: %s" % e)
        return scores

    def convert_score_file(self, bot):
        scores = {}
        with lock:
            try:
                with open(self.scoreFile, 'r+') as scorefile:
                    for line in scorefile:
                        tokens = line.replace('\n', '').split(' ')
                        if len(tokens) < 4:
                            continue
                        if len(tokens) == 4:
                            tokens.append(0)
                        scores[tools.Identifier(tokens[0])] = {
                            'games':    int(tokens[1]),
                            'wins':     int(tokens[2]),
                            'points':   int(tokens[3]),
                            'playtime': int(tokens[4]),
                        }
            except Exception as e:
                bot.say("Score conversion error: %s" % e)
                return
            else:
                bot.say("Converted UNO score file to new JSON format.")
            try:
                with open(self.scoreFile, 'w+') as scorefile:
                    json.dump(scores, scorefile)
            except Exception as e:
                bot.say("Error converting UNO score file: %s" % e)
            else:
                bot.say("Wrote UNO score file in new JSON format.")

    @staticmethod
    def set_card_colors(bot, trigger):
        setting = trigger.group(3) or None
        if not setting:
            setting = 'on' if UnoBot.get_card_colors(bot, trigger.nick) else 'off'
            bot.notice(STRINGS['COLOR_SET_CUR'] % setting, trigger.nick)
            return
        setting = setting.lower()
        if setting not in ['on', 'off', 'yes', 'no']:
            bot.notice(STRINGS['BAD_COLOR_OPT'], trigger.nick)
            return
        if setting in ['on', 'yes']:
            setting = COLORS_ON
            bot.notice(STRINGS['COLOR_SET_ON'], trigger.nick)
        elif setting in ['off', 'no']:
            setting = COLORS_OFF
            bot.notice(STRINGS['COLOR_SET_OFF'], trigger.nick)
        bot.db.set_nick_value(trigger.nick, 'uno_colors', setting)

    @staticmethod
    def get_card_colors(bot, nick):
        ret = bot.db.get_nick_value(nick, 'uno_colors')
        if ret is None:
            return COLORS_ON
        return ret

    @staticmethod
    def set_card_theme(bot, trigger):
        theme = trigger.group(3) or None
        if not theme:
            theme = UnoBot.get_card_theme(bot, trigger.nick)
            bot.notice(STRINGS['THEME_CURRENT'] % THEME_NAMES[theme], trigger.nick)
            return
        theme = theme.lower()
        if theme not in THEMES:
            bot.notice(STRINGS['THEME_NEEDED'] % ', '.join(THEMES.keys()), trigger.nick)
            return
        bot.db.set_nick_value(trigger.nick, 'uno_theme', THEMES[theme])
        bot.notice(STRINGS['THEME_SET'] % theme, trigger.nick)

    @staticmethod
    def get_card_theme(bot, nick):
        return bot.db.get_nick_value(tools.Identifier(nick), 'uno_theme') or THEME_NONE

    def nick_change(self, bot, trigger):
        for game in self.games:
            self.games[game].nick_change(bot, trigger)

    def move_game(self, bot, trigger):
        who = trigger.nick
        oldchan = trigger.sender
        newchan = tools.Identifier(trigger.group(3))
        if newchan[0] != '#':
            newchan = tools.Identifier('#' + newchan)
        if oldchan not in self.games:
            bot.reply(STRINGS['NOT_STARTED'])
            return
        owner = self.games[oldchan].owner
        if not (trigger.admin or who == owner):
            bot.reply(STRINGS['CANT_MOVE'] % owner)
            return
        if not newchan:
            bot.reply(STRINGS['NEED_CHANNEL'])
            return
        if newchan == oldchan:
            return
        if newchan.lower() not in bot.privileges:
            bot.reply(STRINGS['NOT_IN_CHANNEL'] % newchan)
            return
        if newchan in self.games:
            bot.reply(STRINGS['CHANNEL_IN_USE'] % newchan)
            return
        game = self.games.pop(oldchan)
        self.games[newchan] = game
        game.game_moved(bot, who, oldchan, newchan)


class InvalidCardError(ValueError):
    pass


# With all the scaffolding in place, we can set up the bot to play (finally)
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
    with lock:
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
