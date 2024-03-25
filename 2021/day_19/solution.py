#!/usr/bin/env python3

import argparse
import copy
import itertools
import numpy as np
import re
import unittest

from collections import defaultdict
from dataclasses import dataclass
from functools import reduce


class Point:
    def __init__(self, x, y):
        self.x = x
        self.y = y

    def __eq__(self, other):
        return self.x == other.x and self.y == other.y

    def __repr__(self):
        return f"Point({self.x}, {self.y})"

    def __add__(self, other):
        return Point(self.x + other.x, self.y + other.y)

    def __sub__(self, other):
        return Point(self.x - other.x, self.y - other.y)

    def __iter__(self):
        yield self.x
        yield self.y

class Bounds:
    def __init__(self, left, top, right, bottom):
        self.left = left
        self.top = top
        self.right = right
        self.bottom = bottom

    def __repr__(self):
        return f"Bounds(left={self.left}, top={self.top}, right={self.right}, bottom={self.bottom})"

    def __eq__(self, other):
        return (
            self.left == other.left
            and self.top == other.top
            and self.right == other.right
            and self.bottom == other.bottom
        )

    @staticmethod
    def get_bounds(points):
        b = Bounds.empty()
        for p in points:
            b.extend(p)
        return b

    @staticmethod
    def empty():
        return Bounds(left=np.inf, top=-np.inf, right=-np.inf, bottom=np.inf)

    def extend(self, p):
        self.left = min(self.left, p.x)
        self.top = max(self.top, p.y)
        self.right = max(self.right, p.x)
        self.bottom = min(self.bottom, p.y)

    def union(self, other):
        self.left = min(self.left, other.left)
        self.top = max(self.top, other.top)
        self.right = max(self.right, other.right)
        self.bottom = min(self.bottom, other.bottom)

class Scanner:
    def __init__(self, name, beacons=[]):
        self.name = name
        self.beacons = copy.copy(beacons)

    def __repr__(self):
        return f"Scanner(name={self.name}, beacons={self.beacons})"

    def add_beacon(self, beacon):
        self.beacons.append(beacon)

    def get_beacon_array(self):
        # Return our beacons as an n x 2 array, one row per beacon, offset by
        # our position.
        return np.array([[b.x, b.y] for b in self.beacons])

    def set_position(self, position):
        self.position = position

class Grid:
    def __init__(self, bounds):
        self.grid = np.full(
            shape=(
                bounds.top - bounds.bottom + 1,
                bounds.right - bounds.left + 1,
            ),
            fill_value=".",
            dtype=np.str_,
        )
        self.bounds = bounds

    def set_cell(self, p, c):
        x = p.x - self.bounds.left
        y = p.y - self.bounds.bottom
        self.grid[y][x] = c

    def print(self):
        for y in range(self.grid.shape[0] - 1, -1, -1):
            for x in range(0, self.grid.shape[1]):
                print(self.grid[y][x], end="")
            print()
        print()

def draw_map(scanner):
    bounds = Bounds(top=0, left=0, right=0, bottom=0)
    for b in scanner.beacons:
        bounds.extend(b)

    grid = Grid(bounds)
    grid.set_cell(Point(0, 0), "S")
    for b in scanner.beacons:
        grid.set_cell(b, "B")
    grid.print()

def parse_reports(reports):
    scanner = None
    scanners = []
    for line in reports:
        line = line.strip()
        if not line:
            # Empty line.
            continue
        elif line.startswith('#'):
            # My extension to the syntax: lines starting with '#' are treated
            # as comments.
            continue
        elif m := re.match(r"--- scanner (\d+) ---", line):
            # This line starts a new scanner.
            scanner = Scanner(name=m[1])
            scanners.append(scanner)
            print(f"Found scanner: {scanner.name}.")
        else:
            # This line must be a beacon position.
            x, y = [int(x) for x in line.split(",")]
            scanner.add_beacon(Point(x, y))
            print(f"Found beacon at position ({x}, {y}).")
    return scanners


def build_distance_matrix(scanner):
    A = scanner.get_beacon_array()
    a = A.reshape((-1, 1, 2))
    b = A.reshape((1, -1, 2))
    return np.linalg.norm(a - b, axis=2)


def refine_constraints(constraints, bid, matches):
    print(f"Refining constraints for beacon {bid}.")
    c = constraints[bid]
    print(f"Starting constraints: {c}, new matches: {matches}.")
    c &= matches
    print(f"Updated constraints: {c}")
    constraints[bid] = c


# Given two scanners, return a map from the beacon IDs of the first scanner
# to the matching IDs of the second scanner.
def match_beacons(s0, s1):
    # Build a dictionary from dist -> [(beacon_1, beacon_2), ...] for the first
    # scanner.
    #
    # To get all the distances, we're going to reshape the array of points to an
    # (n, 1, 2) array, then subtract the "transpose" of the array from itself,
    # and let broadcasting handle the rest. Note this isn't really the transpose
    # since that would be a (2, 1, n) array, but we need a (1, n, 2) array for
    # broadcasting.
    print("Computing distance matrix for scanner 0.")
    distance_matrix = build_distance_matrix(s0)
    distance_map = defaultdict(list)
    for (i, j), d in np.ndenumerate(distance_matrix):
        # We only need the upper diagonal.
        if j > i:
            distance_map[d].append((i, j))

    # Now we can build the distance matrix for the second scanner, and for each
    # pair, we can quickly check to see if we have a matching distance in the
    # first scanner's output. If we find a pair with the same distance, then we
    # have a (potential) match for the two beacons. We can fix that match, then
    # keep going and try to match the remaining beacons.
    print("Computing distance matrix for scanner 1.")
    tmp = build_distance_matrix(s1)

    print("Checking for matching distances.")
    constraints = defaultdict(lambda: set(range(3)))
    for (i, j), d in np.ndenumerate(tmp):
        # We only need to check the upper diagonal.
        if j > i:
            print(f"Checking beacons {i}, {j}.")
            # Do we have a matching distance?
            if d in distance_map:
                print(f"Found match for distance {d:0.05f}: {distance_map[d]}")

                # TODO: handle case where we have more than one match for a distance
                matches = distance_map[d]
                if len(matches) > 1:
                    raise ValueError("Too many matches for distance: {d}!")

                # Refine our constraints for this beacon.
                refine_constraints(constraints, i, set(matches[0]))
                refine_constraints(constraints, j, set(matches[0]))

    # TODO: return list of matches, not a list of constraints?
    return constraints

def first(s):
    return list(s)[0]

def rot2d(theta, x):
    M = np.array([
        [np.cos(theta), -np.sin(theta)],
        [np.sin(theta), np.cos(theta)],
    ])
    return M @ x

def solve_2d_translation(s0, s1, constraints):
    # To start with, consider the case where we only need to deal with a
    # translation in 2d. In this case, the coordinates for a beacon seen by
    # scanner N, relative to scanner 0, are:
    #
    #   x' = x + t_x
    #   y' = y + t_y
    #
    # Where t_x and t_y are the offset from scanner N to scanner 0. We can solve
    # this as a linear system, ax = b, where (1) the b's are our dependent
    # variables, (2) the x's are the independent variables, and (3) the a's are
    # our coefficients:
    #
    #  --  --   --         --   -- --
    #  | x' |   | 1  0  t_x |   | x |
    #  | y' | = | 0  1  t_y | * | y |
    #  | 1  |   | 0  0  1   |   | 1 |
    #  --  --   --         --   -- --
    #
    # However, to solve with numpy, we need to rearrange our equation like this:
    #
    #  --  --   --       --   --   --
    #  | x' |   | 1  0  x |   | t_x |
    #  | y' | = | 0  1  y | * | t_y |
    #  | 1  |   | 0  0  1 |   | 1   |
    #  --  --   --       --   --   --
    #
    # Since numpy expects the a's and b's, and returns the x's.
    #
    # Because we only have two free parameters, a single matching beacon is
    # enough to fully determine a solution for this case.
    #
    # In theory the copy here is not needed -- we could just destructively
    # mutate the original constraints, since we don't need them after this.
    i = None
    j = None
    for k, v in constraints.items():
        if len(v) == 1:
            i = k
            j = first(v)

    if i is None:
        raise ValueError("Not enough constraints!")

    # Note that the coefficient matrix has x1 and y1 in it, and not x0 and y0,
    # because we want to solve for the transform from scanner 1's coordinate
    # axes to scanner 0's.
    x0, y0 = s0.beacons[i]
    x1, y1 = s1.beacons[j]
    print(x0, y0, x1, y1)
    a = np.array([
        [1, 0, x1],
        [0, 1, y1],
        [0, 0,  1],
    ])
    b = np.array([[x0], [y0], [1]])
    x = np.linalg.solve(a, b)
    print(x)
    return x

def solve_2d_translation_rotation(s0, s1, constraints):
    # Now, consider the case where also have a rotation, still in 2d. This adds
    # two additional parameters (the cos and sin of the rotation angle), so our
    # system now looks like this:
    #
    #  --   --   --             --   --          --
    #  | x0' |   | 1  0  x0  -y0 |   | t_x        |
    #  | y0' | = | 0  1  y0   x0 | * | t_y        |
    #  | x1' |   | 1  0  x1  -y1 |   | cos(theta) |
    #  | y1' |   | 0  1  y1   x1 |   | sin(theta) |
    #  --   --   --             --   --          --
    #
    # And we now need two matching beacons to uniquely determine our four free
    # parameters.
    match_count = 0
    xs = []
    ys = []
    for k, v in constraints.items():
        if len(v) == 1:
            print(f"Found constraint {k}: {v}")
            b0 = s0.beacons[k]
            b1 = s1.beacons[first(v)]
            print(f"{b0} -> {b1}")
            xs += [b0.x, b0.y]
            ys += [b1.x, b1.y]
            match_count += 1
            if match_count == 2:
                break

    if match_count < 2:
        raise ValueError("Not enough constraints!")
            
    print(xs, ys)
    a = np.array([
        [1, 0, ys[0], -ys[1]],
        [0, 1, ys[1],  ys[0]],
        [1, 0, ys[2], -ys[3]],
        [0, 1, ys[3],  ys[2]],
    ])
    b = np.array([[xs[0]], [xs[1]], [xs[2]], [xs[3]]])
    x = np.linalg.solve(a, b)
    print(x)
    return x

def solve_3d_translation(s0, s1, constraints):
    # Now, consider the case of a 3d translation:
    #
    #  --  --   --          --   --   --
    #  | x' |   | 1  0  0  x |   | t_x |
    #  | y' | = | 0  1  0  y | * | t_y |
    #  | z' | = | 0  0  1  z |   | t_z |
    #  --  --   --          --   --   --
    #
    # In this case, we're back to needing one beacon to determine our three free
    # parameters.
    i = None
    j = None
    for k, v in constraints.items():
        if len(v) == 1:
            i = k
            j = first(v)

    if i is None:
        raise ValueError("Not enough constraints!")

    x0, y0, z0 = s0.beacons[i]
    x1, y1, z1 = s1.beacons[j]
    print(x0, y0, z0, x1, y1, z1)
    a = np.array([
        [1, 0, 0, x1],
        [0, 1, 0, y1],
        [0, 0, 1, z1],
    ])
    b = np.array([[x0], [y0], [1]])
    x = np.linalg.solve(a, b)
    print(x)
    return x
    

class SolutionTests(unittest.TestCase):
    def test_2d_translation(self):
        # Check the case where we only have to correct a 2d translation.
        # Parse the reports.
        with open("test_01.txt") as f:
            scanners = parse_reports(f)
    
        # Draw a map of the beacons seen by each scanner.
        for scanner in scanners:
            draw_map(scanner)
    
        # Match up the beacons seen by each scanner.
        constraints = match_beacons(scanners[0], scanners[1])
        print(f"Got constraints: {constraints}")
    
        # Now we need to compute the transformation from each scanner other than
        # scanner 0 into 0's coordinate system.
        x = solve_2d_translation(scanners[0], scanners[1], constraints)
        t_x, t_y, _ = x.flat
        print(t_x, t_y)
        self.assertEqual(t_x, 5)
        self.assertEqual(t_y, 2)

        # Check that the transform maps scanner one's beacons into the scanner
        # zero's coordinate space.
        #
        # TODO: get_beacon_array should return column vectors, ie:
        #
        #   --              --
        #   |  x_0  x_1 ...  |
        #   |  y_0  y_1 ...  |
        #   --              --
        s0 = scanners[0].get_beacon_array().T
        s1 = scanners[1].get_beacon_array().T
        print(s0)
        print(s1)
        a = np.array([
            [1, 0, t_x],
            [0, 1, t_y],
            [0, 0,   1],
        ])
        x = np.vstack((s1, np.ones(s1.shape[1])))
        print(a)
        print(x)
        b = a @ x
        print(b)
    
    def test_2d_rotation(self):
        # Check the case where we have to correct a 2d rotation.
        with open("test_02.txt") as f:
            scanners = parse_reports(f)
    
        # Draw a map of the beacons seen by each scanner.
        for scanner in scanners:
            draw_map(scanner) 

        # Match up the beacons seen by each scanner.
        constraints = match_beacons(scanners[0], scanners[1])
        print(f"Got constraints: {constraints}")
    
        # Now we need to compute the transformation from each scanner other than
        # scanner 0 into 0's coordinate system.
        x = solve_2d_translation_rotation(scanners[0], scanners[1], constraints)
        t_x, t_y, cos_theta, sin_theta = x.flat
        print(f"t_x = {t_x}, t_y = {t_y}, cos(theta) = {cos_theta}, sin(theta) = {sin_theta}")
        theta = np.arccos(cos_theta)
        print(f"theta = {np.degrees(theta)}")
        self.assertAlmostEqual(theta, np.pi / 2)

        # Check that the transform maps scanner one's beacons into the scanner
        # zero's coordinate space.
        #
        # TODO: get_beacon_array should return column vectors, ie:
        #
        #   --              --
        #   |  x_0  x_1 ...  |
        #   |  y_0  y_1 ...  |
        #   --              --
        s0 = scanners[0].get_beacon_array().T
        s1 = scanners[1].get_beacon_array().T
        print(s0)
        print(s1)
        a = np.array([
            [np.cos(theta), -np.sin(theta), t_x],
            [np.sin(theta), np.cos(theta), t_y],
            [0, 0, 1],
        ])
        x = np.vstack((s1, np.ones(s1.shape[1])))
        print(a)
        print(x)
        b = a @ x
        print(b)

    def test_2d_rotation_translation(self):
        # Check the case where we have to correct a 2d rotation and a translation.
        with open("test_03.txt") as f:
            scanners = parse_reports(f)
    
        # Draw a map of the beacons seen by each scanner.
        for scanner in scanners:
            draw_map(scanner) 

        # Match up the beacons seen by each scanner.
        constraints = match_beacons(scanners[0], scanners[1])
        print(f"Got constraints: {constraints}")
    
        # Now we need to compute the transformation from each scanner other than
        # scanner 0 into 0's coordinate system.
        x = solve_2d_translation_rotation(scanners[0], scanners[1], constraints)
        t_x, t_y, cos_theta, sin_theta = x.flat
        print(f"t_x = {t_x}, t_y = {t_y}, cos(theta) = {cos_theta}, sin(theta) = {sin_theta}")
        theta = np.arccos(cos_theta)
        print(f"theta = {np.degrees(theta)}")
        self.assertEqual(t_x, -1)
        self.assertEqual(t_y, 0)
        self.assertEqual(theta, np.pi / 2)

def main():
    # In this problem, our goal is to build a map from a set of beacons and
    # scanners. The beacons and scanners do not move (i.e. their positions are
    # fixed), and each scanner is able to detect beacons up to 1000 units away
    # on any axis. The scanners are able to determine the precise position of
    # each beacon they can see, relative to the scanner. The scanners cannot
    # detect other scanners.
    #
    # The scanners do not know their own positions, but they are located in a
    # single contiguous volume (i.e. there are no gaps in coverage between
    # scanners). We can reconstruct the volume by finding pairs of scanners with
    # overlapping detection volumes s.t. there are at least 12 beacons that both
    # scanners can detect within the overlap. By finding 12 common beacons, we
    # can precisely determine the positions of the scanners relative to each
    # other.

    # parser = argparse.ArgumentParser()
    # parser.add_argument("input_file", type=argparse.FileType())
    # args = parser.parse_args()
    # solve()
    pass
    
    
if __name__ == "__main__":
    main()
