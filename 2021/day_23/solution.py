import argparse
import heapq
import math
import string

from collections import defaultdict

def main():
    # Let's just test with a hard-coded burrow for now...
    burrow = [
        '#############',
        '#...........#',
        '###.#.#.#.###',
        '  #.#.#.#A#',
        '  #########',
    ]

    # Heuristic for estimating the cost of reaching the goal state from the
    # current state.
    def h():
        pass

    # Items in the heap have the form: (f-score, x, y)
    start = (, 9, 3)
    open_set = [start]
    came_from = {}
    g_score = {start: 0}
    f_score = defaultdict(lambda: math.inf)
    while open_set:
        current = heapq.heappop(open_set)

        print(f"Got current node: {current}")

if __name__ == '__main__':
    main()
