import argparse
import collections
import copy
import heapq
import numpy as np
import unittest

from dataclasses import dataclass, field
from enum import auto, Enum
from typing import Optional


@dataclass
class Point:
    x: int
    y: int

    def __add__(p, q):
        return Point(p.x + q.x, p.y + q.y)


@dataclass
class Amphipod:
    position: Point
    name: str

    def get_position(self) -> Point:
        return self.position

    def get_type(self) -> str:
        return self.name[:1]

    def get_move_cost(self) -> int:
        costs = {"A": 1, "B": 10, "C": 100, "D": 1000}
        return costs[self.get_type()]

    def get_target_room(self) -> int:
        # These are the x coordinates of the correct room for each amphipod
        # type, assuming the burrow layout is fixed.
        rooms = {
            "A": 3,
            "B": 5,
            "C": 7,
            "D": 9,
        }
        return rooms[self.get_type()]

    def is_in_correct_room(self) -> bool:
        return (
            self.position.y == 2 or self.position.y == 3
        ) and self.position.x == self.get_target_room()

    def is_in_hallway(self) -> bool:
        return self.position.y == 1


class Grid:
    def __init__(self, cells):
        self.cells = cells

    def get(self, p):
        return self.cells[p.y][p.x]

    def set(self, p, c):
        self.cells[p.y][p.x] = c


def find_amphipods(burrow):
    amphipods = {}
    for y in range(len(burrow.cells)):
        row = burrow.cells[y]
        for x in range(len(row)):
            c = row[x]
            if c in "ABCD":
                # The first amphipod we find for each type is called 'x0', and
                # the second is 'x1'. We never expect more than two amphipods of
                # each type.
                name = c + "0"
                if name in amphipods:
                    name = c + "1"

                if name in amphipods:
                    raise ValueError(f"Found too many amphipods of type {c} in input!")

                amphipods[name] = Amphipod(Point(x, y), name)
                print(f"Found amphipod {name} at position ({x}, {y}).")
    return amphipods


def is_winning(amphipods):
    for a in amphipods:
        if a.is_in_correct_room():
            # This amphipod is in the right room.
            print(f"Amphipod {a.name} is in the correct room!")
        else:
            print(f"Amphipod {a.name} is not in the correct room!")
            return False

    # If we get here, all amphipods were in the correct rooms.
    return True

def check_bounds(idx, array):
    if (idx[0] < 0 or idx[0] >= array.shape[0] or
        idx[1] < 0 or idx[1] >= array.shape[1]):
        raise ValueError(f"Index {idx} is not a valid index for array of shape {array.shape}!")

# Finds the shortest path from start to end, using Djikstra's algorithm.
# Start and end should be positions of the form (y, x).
def find_path(start, end, burrow):
    # Check that the start and end are actually in the array.
    check_bounds(start, burrow)
    check_bounds(end, burrow)

    print(f"Finding shortest path from {start} to {end}.")

    # We're going to do with with pure numpy, for fun. We'll create an array
    # with the distances, and mask it to indicate which nodes have already been
    # visited. To find the neighbors for each node, we can check the original
    # burrow array to see which adjacent spaces are empty, and use the mask to
    # see which are unvisited (so we can update their distances; we could do
    # something a bit more fancy here, and just exclude impassable squares from
    # the unvisited set in the first place).
    #
    # Note that, for the purposes of computing stuff like argmin(), masked
    # arrays fill in the maximum permitted value for the dtype for any masked
    # values. So we need to use a slightly smaller value as our "max distance"
    # here.
    MAX_DIST = 254
    distances = np.ma.masked_array(
        data=np.full_like(burrow, MAX_DIST, dtype=np.uint8),
        mask=np.zeros_like(burrow, dtype=bool),
    )
    distances[start] = 0
    while True:        
        # We need an explicit check here to see if there any unvisited nodes
        # left, since np.argmin() on a masked array that's completely masked
        # will always return index 0 (see the note about fill values above).
        if np.all(distances.mask):
            print("All nodes are visited!")
            break

        # Get the unvisited node with the smallest distance from the start.
        idx = np.unravel_index(np.argmin(distances), distances.shape)

        print(f"Got idx={idx}, distance={distances[idx]}.")

        # If our current idx is the target space, then we're done.
        if idx == end:
            print(f"Reached target space {idx}, search finished.")
            break

        # If the smallest distance is "infinity", then there is no path to the
        # target node.
        if distances[idx] == MAX_DIST:
            print("No path to target node!")
            return []

        # Update the distance to each unvisited neighbor to be our new distance,
        # or the current value, whichever is smaller.
        DIRS = [(-1, 0), (0, -1), (1, 0), (0, 1)]
        for d in DIRS:
            nidx = (idx[0] + d[0], idx[1] + d[1])
            print(f"nidx={nidx}")
            # Make sure this is a valid index.
            if (nidx[0] < 0 or nidx[0] >= burrow.shape[0] or
                nidx[1] < 0 or nidx[1] >= burrow.shape[1]):
                print(f"Skipped invalid index {nidx}.")
                continue

            # Have we already visited it?
            if distances.mask[nidx]:
                print(f"Skipped visited space {nidx}.")
                continue

            # Is this neighbor space passable?
            if burrow[nidx] != '.':
                print(f"Skipped impassable space {nidx} ({burrow[nidx]}).")
                continue

            # Update the cost for the space. Note that setting a value in a
            # masked array unmasks it, but we should only ever be setting the
            # cost for unvisited (unmasked) nodes, so that's fine.
            c = distances[nidx]
            d = distances[idx] + 1
            distances[nidx] = min(c, d)
            if c < d:
                print(f"Not updating distnace to {nidx}, current distance ({c}) is shorter than new distance ({d}).")
            else:
                print(f"Updated distance to {nidx} from {c} to {d}!")

        # Mark our current index as visited.
        distances.mask[idx] = True

    # At this point, the distances array should have the costs to reach every
    # space between start and end, which we can use to return the shortest path.
    print(f"Building shortest path to {end} from {start} using distance array.")
    path = [end]
    idx = end
    while idx != start:
        print(f"Current index is {idx}.")

        # Follow the shortest path back towards the start.
        nidx = None
        cost = None
        DIRS = [(-1, 0), (0, -1), (1, 0), (0, 1)]
        for d in DIRS:
            tmpidx = (idx[0] + d[0], idx[1] + d[1])
            print(f"Checking cost for {tmpidx}.")

            # Make sure this is a valid index.
            if (tmpidx[0] < 0 or tmpidx[0] >= burrow.shape[0] or
                tmpidx[1] < 0 or tmpidx[1] >= burrow.shape[1]):
                print(f"Skipped invalid index {tmpidx}.")
                continue

            # If this node is a shorter path than our current best next node,
            # keep it for the next iteration. Note that we need to directly
            # access the inner data array here so that we can read the masked
            # values.
            c = distances.data[tmpidx]
            if cost is None or c < cost:
                print(f"Updated nidx to {tmpidx}, best cost is now {c}.")
                nidx = tmpidx
                cost = c

        # There must be a next node on the path at this point.
        assert nidx is not None
        path += [nidx]
        idx = nidx
    return list(reversed(path))

class FindPathsTest(unittest.TestCase):
    def test_simple(self):
        path = find_path((0, 0), (0, 1), np.array([['.', '.']]))
        self.assertEqual(path, [(0, 0), (0, 1)])

    def test_complex(self):
        path = find_path(
            (0, 0),
            (4, 4),
            np.array([
                ['.', '.', '.', '.', '.'],
                ['#', '#', '#', '#', '.'],
                ['.', '.', '.', '.', '.'],
                ['.', '#', '#', '#', '#'],
                ['.', '.', '.', '.', '.'],
            ]),
        )
        self.assertEqual(
            path,
            [
                (0, 0),
                (0, 1),
                (0, 2),
                (0, 3),
                (0, 4),
                (1, 4),
                (2, 4),
                (2, 3),
                (2, 2),
                (2, 1),
                (2, 0),
                (3, 0),
                (4, 0),
                (4, 1),
                (4, 2),
                (4, 3),
                (4, 4),
            ],
        )
                         
    def test_no_path(self):
        path = find_path((0, 0), (1, 1), np.array([['.', '#'], ['#', '.']]))
        self.assertEqual(path, [])

    def test_start_outside_bounds(self):
        with self.assertRaises(ValueError):
            find_path((2, 2), (1, 1), np.array([['.', '.'], ['.', '.']]))

    def test_end_outside_bounds(self):
        with self.assertRaises(ValueError):
            find_path((0, 0), (2, 2), np.array([['.', '.'], ['.', '.']]))

def main():
    # In this problem, we are asked to organize a burrow of amphipods. The
    # burrow consists of four rooms, connected by a single hallway, and the
    # amphipods come in four types: A, B, C, and D. Moving an amphipod has an
    # energy cost, which is different for each type: 1 energy per step for As,
    # 10 for Bs, 100 for Cs, and 1000 for Ds. Given an initial arrangement of
    # amphipods in the burrow, our goal is to find the sequence of moves with
    # the lowest total cost which organizes the amphipods so that all of the As
    # are in the left-most room, all of the B's are in the next room from the
    # left, etc., as in the following digram:
    #
    #   #############
    #   #...........#
    #   ###A#B#C#D###
    #     #A#B#C#D#
    #     #########
    #
    # Amphipods can move up, left, down, or right into an unoccupied open space.
    # There are a few additional movement rules for amphipods:
    #
    #   - Amiphods won't stop on the space immediately outside of any room (but
    #     they can move into that space as long as they immediately continue
    #     moving).
    #
    #   - Amphipods will never move from the hallway into a room unless the room
    #     is the correct room for their type (but they can stay in an incorrect
    #     room until they leave it for the first time).
    #
    #   - Once an amphipod stops moving in the hallway, it can't move again
    #     until it can move into a room (as a corollary of the second rule,
    #     above, this means once an amphipod stops moving in the hallway, it can
    #     only move into the correct room for its type).
    parser = argparse.ArgumentParser()
    parser.add_argument("input_file", type=argparse.FileType())
    args = parser.parse_args()

    # Read the burrow map from the input file.
    burrow = Grid([list(l.rstrip()) for l in args.input_file.readlines()])
    print("\n".join(["".join(row) for row in burrow.cells]))

    # Find the initial location of each amphipod in the burrow.
    amphipods = find_amphipods(burrow)
    print(amphipods)

    @dataclass
    class State:
        # The total cost of all the moves made so far.
        total_cost: int

        # The current state of each amphipod.
        amphipods: list[Amphipod]

        # The current state of the burrow.
        burrow: Grid

    heap = [
        State(
            total_cost=0,
            amphipods=copy.deepcopy(amphipods),
            burrow=copy.deepcopy(burrow),
        )
    ]
    while heap:
        s = heapq.heappop(heap)
        print(f"Got state: {s}")
        for name, a in s.amphipods.items():
            if a.is_in_correct_room():
                # If this amphipod is already in the right room, we don't want
                # to move it, unless it's blocking another amphipod that's in
                # this room.
                print(
                    f"{a.name} is already in the correct room, checking to "
                    "make sure it's not blocking another amphipod."
                )
                if a.position.y == 2:
                    print(f"Checking for another amphipod in space ({a.position.x}, 3).")
                    c = s.burrow.get(Point(a.position.x, 3))
                    if c != "." and c != a.get_type():
                        print(f"This amphipod is blocking another amphipod, moving!")
                        # TODO: generate moves for this amphipod to the hallway
                        moves = get_moves(a.position, [], burrow)
            elif a.is_in_hallway():
                # If this amphipod is in the hall, it can move into the correct
                # room. Note that we only want to move it into the correct room
                # if the room is empty, or if another amphipod of the same type
                # is already there -- otherwise, we'll just block an amphipod
                # that needs to move out of room later from doing so.
                print(f"{a.name} is in the hallway, moving to the correct room.")

                # We only want to move to our room if it's empty, or if another
                # amphipod of our type is already in the room.
                #
                # TODO: fix me
            else:
                # If this amphipod hasn't moved yet, it can move into the hall.
                print(f"{a.name} hasn't moved yet, moving them into the hallway.")

                # Generate all the possible moves into the hallway.


if __name__ == "__main__":
    main()
