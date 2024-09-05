import argparse
import collections
import copy
import itertools

from dataclasses import dataclass

def solve_part1(args):
    # In part 1, we need to play the game with a deterministic die, then
    # compute a value from the score of the losing player, and the total
    # number of times the die was rolled.

    # Each player's position on the board and score.
    #
    # Note that positions are numbered from 1 - 10; after 10, the board wraps
    # back around to 1. However, we store positions indexed from 0 instead of 1,
    # so that we can do addition modulo 10 when updating positions. This means
    # we need to add 1 back in when updating the scores.
    positions = [args.p1_start - 1, args.p2_start - 1]
    scores = [0, 0]
    
    # "Deterministic" die that rolls [1, 2, 3, ..., 99, 100, 1, ...].
    die = itertools.cycle(range(1, 101))
    turn = 0
    while all(s < 1000 for s in scores):
        # Roll the die 3 times to get the total amount of movement for
        # this player on this turn.
        rolls = list(itertools.islice(die, 3))
        total = sum(rolls)

        # Move the player along the circular track. Note that
        pidx = turn % 2
        pos = (positions[pidx] + total) % 10
        score = scores[pidx] + pos + 1

        print(
            f"[Turn {turn}] Player {pidx + 1} rolls {'+'.join([str(r) for r in rolls])} " \
            f"and moves to space {pos + 1} for a total score of {score}."
        )
        
        positions[pidx] = pos
        scores[pidx] = score
        turn += 1

    # When the game finishes, the solution is the product of the loser's score
    # and the total number of die rolls.
    pidx = turn % 2
    score = scores[pidx]
    rolls = turn * 3
    print(f"{score} * {rolls} = {score * rolls}")

def solve_part2(args):
    # In part 2, we play the game using "dirac dice", which split the universe
    # into three copies each time they are rolled, one copy for each possible
    # die result (1, 2, or 3). Our goal is to find the player that wins in more
    # universes, and return the count of universes in which they win.
    #
    # If we consider the individual die rolls, then each turn in the game splits
    # the current universe into 27 new universes, since there are 27 possible
    # outcomes for the three rolls: (1,1,1), (1,1,2), ..., (3,3,3). Hence, after
    # n turns, there are at most 27^n possible universes; this is an upper
    # bound, since some games may have finished before turn n.
    #
    # This is far too many for us to track them all individually, but luckily
    # there are only 6 possible outcomes for each turn, corresponding to the
    # possible totals rolled on the three dirac dice. Since the individual rolls
    # don't matter, we can just keep track of the game state (which depends
    # only on the total rolled by the player for that turn), making sure to
    # accurately count the number of universes which correspond to that state as
    # we go.
    
    @dataclass
    class GameState:
        # The positions of the players on the game board.
        positions: list

        # The scores.
        scores: list

        # The current turn in the game; used to track which player is active.
        turn: int

        # The number of universes represented by this game state.
        #
        # For example, consider the case with a single player, where the player
        # starts on space 1 on the first turn of the game, and rolls a total of
        # 6. There are 7 ways to roll a 6 on three dirac dice, so the subsequent
        # game state would have a weight of 7. If the player then rolled a total
        # of 5 on their next turn, then the subsequent game state would have a
        # weight of 42, since there are 6 ways to roll a 5 on three dirac dice,
        # and so on.
        weight: int

    # The total number of game states checked.
    states_checked = 0

    # The number of winning universes for each player.
    wins = [0, 0]

    # The possible outcomes from rolling the 3 dirac dice.
    permutations = itertools.product(range(1, 4), repeat=3)
    counter = collections.Counter([sum(p) for p in permutations])

    # The initial game state.
    start = GameState(
        positions=[args.p1_start - 1, args.p2_start - 1],
        scores=[0, 0],
        turn=0,
        weight=1,
    )
    # The queue of states to check.
    q = collections.deque([start])
    while q and states_checked <= args.max_states:
        if states_checked % 1000 == 0:
            print(f"Checked {states_checked} game states, current queue length {len(q)}, wins {wins}.")

        # Get the next game state.
        state = q.popleft()
        states_checked += 1

        # print(state)

        # Check for a winning state for one of the players.
        if any(s >= args.winning_score for s in state.scores):
            # We should never hit a state where _both_ players are winning.
            assert not all(s >= args.winning_score for s in state.scores)

            # Which player is winning?
            for i, s in enumerate(state.scores):
                if s >= args.winning_score:
                    # Update the wins for this player.
                    wins[i] += state.weight
                    break
        else:
            # No player is winning yet, so create new game states for all of the
            # possible moves we could make.
            for total, count in counter.items():
                # print(total, count)
                # print(state)
                
                # Get the new position for the active player.
                idx = state.turn % 2
                pos = (state.positions[idx] + total) % 10
                score = state.scores[idx] + pos + 1

                # print(idx, pos, score)
                # print(f"[Turn {state.turn + 1}] Player {idx + 1} moved to {pos + 1}, total score {score}.")

                # Create the new game state and append it to our queue.
                next_state = copy.deepcopy(state)
                next_state.positions[idx] = pos
                next_state.scores[idx] = score
                next_state.turn += 1
                next_state.weight *= count
                q.append(next_state)

    print(f"Total states checked: {states_checked}.")
    print(f"Wins: {wins}")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--p1-start", type=int, default=1)
    parser.add_argument("--p2-start", type=int, default=1)
    # The int(float(x)) here is to allow argument values like 1e3 on the command
    # line.
    parser.add_argument("--max-states", type=lambda x: int(float(x)), default=1000)
    parser.add_argument("--winning-score", type=int, default=21)
    parser.add_argument("command", choices=["part1", "part2"])
    args = parser.parse_args()

    if args.command == "part1":
        solve_part1(args)
    elif args.command == "part2":
        solve_part2(args)
    else:
        raise ValueError(f"No handler for command: {args.command}!")
    
if __name__ == "__main__":
    main()
