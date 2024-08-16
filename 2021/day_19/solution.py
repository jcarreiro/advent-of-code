#!/usr/bin/env python3

import argparse
import copy
import itertools
import logging
import math
import numpy as np
import re
import unittest

from collections import defaultdict, deque
from dataclasses import dataclass
from enum import IntEnum
from functools import reduce
from matplotlib import pyplot as plt


class LogLevel(IntEnum):
    DEBUG = 100
    INFO = 50
    WARN = 25
    CRITICAL = 0


class Logger:
    def __init__(self, log_level=LogLevel.INFO):
        self.log_level = log_level

    def debug(self, msg):
        self.log(msg, level=LogLevel.DEBUG)

    def info(self, msg):
        self.log(msg, level=LogLevel.INFO)

    def warn(self, msg):
        self.log(msg, level=LogLevel.WARN)

    def log(self, msg, level):
        if level <= self.log_level:
            print(msg)


log = Logger()


class Point:
    def __init__(self, x, y, z=0):
        self.x = x
        self.y = y
        self.z = z

    def __eq__(self, other):
        return self.x == other.x and self.y == other.y and self.z == other.z

    def __repr__(self):
        return f"Point({self.x}, {self.y}, {self.z})"

    def __add__(self, other):
        return Point(self.x + other.x, self.y + other.y, self.z + other.z)

    def __sub__(self, other):
        return Point(self.x - other.x, self.y - other.y, self.z - other.z)

    def __iter__(self):
        yield self.x
        yield self.y
        yield self.z

        
class Scanner:
    def __init__(self, name, beacons=[]):
        self.name = name
        self.beacons = copy.copy(beacons)
        self.distance_matrix = None

    def __getitem__(self, key):
        return self.beacons[key]

    def __repr__(self):
        return f"Scanner(name={self.name}, beacons={self.beacons})"

    def add_beacon(self, beacon):
        self.beacons.append(beacon)

    def get_beacon_array(self):
        # Return our beacons as an 3 x n array (ie., each beacon is a column
        # vector).
        return np.array([[b.x, b.y, b.z] for b in self.beacons]).T

    def get_distance_matrix(self):
        if self.distance_matrix is None:
            self.distance_matrix = build_distance_matrix(self.get_beacon_array())
        return self.distance_matrix

    
class Bounds:
    def __init__(self, left=0, right=0, bottom=0, top=0, front=0, back=0):
        self.left = left
        self.right = right
        self.bottom = bottom
        self.top = top
        self.front = front
        self.back = back

    def __repr__(self):
        return f"Bounds(left={self.left}, right={self.right}, bottom={self.bottom}, top={self.top}, front={self.front}, back={self.back})"

    def __eq__(self, other):
        return (
            self.left == other.left
            and self.right == other.right
            and self.bottom == other.bottom
            and self.top == other.top
            and self.front == other.front
            and self.back == other.back
        )

    @staticmethod
    def get_bounds(points):
        b = Bounds.empty()
        for p in points:
            b.extend(p)
        return b

    @staticmethod
    def empty():
        return Bounds(left=np.inf, right=-np.inf, bottom=np.inf, top=-np.inf, front=np.inf, back=-np.inf)

    def extend(self, p):
        self.left = min(self.left, p.x)
        self.right = max(self.right, p.x)
        self.bottom = min(self.bottom, p.y)
        self.top = max(self.top, p.y)
        self.front = min(self.front, p.z)
        self.back = max(self.back, p.z)

    def union(self, other):
        self.left = min(self.left, other.left)
        self.right = max(self.right, other.right)
        self.bottom = min(self.bottom, other.bottom)
        self.top = max(self.top, other.top)
        self.front = min(self.bottom, other.bottom)
        self.back = max(self.top, other.top)

        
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

    def set_cell(self, x, y, c):
        x -= self.bounds.left
        y -= self.bounds.bottom
        self.grid[y][x] = c

    def print(self):
        for y in range(self.grid.shape[0] - 1, -1, -1):
            for x in range(0, self.grid.shape[1]):
                print(self.grid[y][x], end="")
            print()
        print()

        
def draw_map(scanner):
    bounds = Bounds()
    for b in scanner.beacons:
        bounds.extend(b)
    grid = Grid(bounds)
    grid.set_cell(0, 0, "S")
    for b in scanner.beacons:
        # We only draw the 2d slice at z=0.
        if b.z == 0:
            grid.set_cell(b.x, b.y, "B")
    grid.print()

    
def parse_reports(reports):
    scanner = None
    scanners = []
    beacon_count = 0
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
            beacon_count = 0
            log.info(f"Found scanner: {scanner.name}.")
        else:
            # This line must be a beacon position.
            p = Point(*[int(x) for x in line.split(",")])
            scanner.add_beacon(p)
            log.info(f"Found beacon at position {p} ({beacon_count}).")
            beacon_count += 1
    return scanners


def build_distance_matrix(A):
    # A is an array of column vectors, one for each beacon:
    #
    #   --                   --
    #   | x0  x1  x2  ...  xN |
    #   | y0  y1  y2  ...  yN |
    #   | z0  z1  z2  ...  zN |
    #   --                   --
    #
    # Our output is a NxN squre matrix of distances, which is symmetric about
    # the diagonal:
    #
    #   --                       --
    #   | d00  d01  d02  ...  d0N |
    #   | d10  d11  d12  ...  d1N |
    #   |           ...           |
    #   | dN0  dN1  dN2  ...  dNN |
    #   --                       --
    #
    # To get that, we need to subtract each beacon from every other beacon, then
    # take the norm of the resulting 3-vector. To do that, we are going to
    # reshape our matrix of column vectors into two rank 3 tensors:
    #
    #   * a single row of 3-vectors, one column for each point
    #   * a single column of 3-vectors, one row for each point
    #
    # When we subtract these, we will get an NxN square matrix of 3-vectors,
    # thanks to the magic of broadcasting; we can then take the norm of that to
    # get the distances.
    a = A.T.reshape((1, -1, 3))
    b = A.T.reshape((-1, 1, 3))
    return np.linalg.norm(a - b, axis=2)


def refine_constraints(constraints, bid, matches):
    """Refines the constraints for a beacon, given the current set of
    constraints, the beacon ID, and the new set of constraints.

    """
    c = constraints[bid]

    log.debug(f"Refining constraints for beacon {bid}.")    
    log.debug(f"Starting constraints: {c}, new matches: {matches}.")

    # The new constraints are the intersection of our current constraints, and
    # whatever new candidates we've found for this beacons.
    c &= matches
    
    log.debug(f"Updated constraints: {c}")
    
    constraints[bid] = c

    
def match_beacons(s0: Scanner, s1: Scanner) -> dict[int, int]:
    """Given two scanners, s0 and s1, finds the set of beacons seen by both
    scanners. Beacons are identified by comparing the set of observed distances
    between beacons for each scanner.

    Returns a map from s1's beacons IDs to the IDs of the matching beacons as
    seen by s0.

    """

    # Build the distance matrix for the first scanner. This is a square matrix
    # where the row and column indicies are the beacons IDs and the values are
    # the distances between the beacons, ie.:
    #
    #        0        1        ...  n 
    #     --                                --
    #   0 |        0  d(0, 1)  ...  d(0, n)  |
    #   1 |  d(0, 1)        0  ...  d(1, n)  |
    #   ...
    #   n |  d(n, 0)  d(n, 1)  ...        0  |
    #     --                                --
    #
    # Note that the matrix is symmetric about the diagonal.
    log.info(f"Computing distance matrix for scanner {s0.name}.")
    
    # distance_matrix = build_distance_matrix(s0.get_beacon_array())
    distance_matrix = s0.get_distance_matrix()

    log.debug(f"Scanner {s0.name} distance matrix: {distance_matrix}")

    # Convert the matrix to a map from distances to pairs of beacons, so we can
    # quickly look up candiate matches for distances between pairs of beacons
    # seen by s1.
    distance_map = defaultdict(list)
    for (i, j), d in np.ndenumerate(distance_matrix):
        # We only need the upper diagonal of the distance matrix, since it's
        # symmetric.
        if j > i:
            distance_map[d].append((i, j))
            
    log.debug(f"Got {s0.name} distance map: {distance_map}")
    
    # Now we can build the distance matrix for the second scanner, and for each
    # pair, we can quickly check to see if we have a matching distance in the
    # first scanner's output. If we find a pair with the same distance, then we
    # have a (potential) match for the two beacons. We can fix that match, then
    # keep going and try to match the remaining beacons.
    log.info(f"Computing distance matrix for scanner {s1.name}.")
    
    tmp = build_distance_matrix(s1.get_beacon_array())
    
    log.debug(f"Scanner {s1.name} distance matrix: {tmp}")
    log.info(f"Checking for matching distances in scanner {s1.name}.")

    # Our set of constraints. The keys in this map are the S1 beacon IDs, and
    # the values are the set of S0 beacon IDs that are the possible matches for
    # the beacon. Initially, we start with the full set of S0 beacons for each
    # value, and we progressively refine the constraints as we identify possible
    # matches, below.
    constraints = defaultdict(lambda: set(range(len(s0.beacons))))

    log.debug(f"Scanner {s0.name} has {len(s0.beacons)} beacons.")
    log.debug(f"Scanner {s1.name} has {len(s1.beacons)} beacons.")
    log.debug(f"Initial constraints will be {set(range(len(s0.beacons)))}.")

    # Check all the distances between beacons seen by s1.
    for (i, j), d in np.ndenumerate(tmp):
        # Once again, since the distance matrix is symmetric, we only need to
        # check the upper diagonal.
        if j > i:
            log.debug(f"Checking scanner {s1.name} beacons {i}, {j}.")
            
            if d in distance_map:
                log.debug(f"Found match for distance {d:0.05f}: {distance_map[d]}")
                
                # Get all the matches for this distance for S0.
                matches = set(itertools.chain(*distance_map[d]))
                
                # Refine our constraints for this beacon. Note that we don't
                # necessarily know which beacon in the pair is which at this
                # point, so we need to propagate the constrains for both.
                refine_constraints(constraints, i, matches)
                refine_constraints(constraints, j, matches)

    log.debug(f"Got constraints {constraints}.")

    # Now we can filter our list of constraints down to those cases where
    # exactly one candidate remains -- these are the beacons seen by both s0 and
    # s1.
    matches = filter(lambda x: len(x[1]) == 1, constraints.items())
    return { x[0]: x[1].pop() for x in matches }


def get_distances(s, indices, axis):
    """Get the distances between the beacons for the given indices on the given
    axis.

    """
    a = s.get_beacon_array()
    coords = sorted(s.get_beacon_array()[axis,indices])
    return map(lambda x: abs(x[1] - x[0]), itertools.pairwise(coords))


def get_scanner_offset(s0, s1):
    """Get the offset from S1 to S0, if enough corresponding beacons can be
    identifed.

    """
    log.info(f"Getting scanner offset for {s0.name}, {s1.name}")
    
    # Get the set of matching beacons between the two scanners.
    matches = match_beacons(s0, s1)

    for i, j in matches.items():
        log.info(f"{s0[j]} ({j}) -> {s1[i]} ({i})")

    # If we found at least 12 matching beacons, compute the offset between the
    # two scanners.
    if len(matches) < 12:
        # We don't have enough matches.
        log.info(f"Not enough matches!")
        return None
        
    # All scanners share the same coordinate axes, but they can be in
    # different orientations, so they may disagree on which axis is
    # which. For example, one scanner may call a certain direction +x,
    # while another might call it -y. To map from the labels used by
    # S1 to those used by S0, we compare the distances between the
    # scanners they can both see on each axis.
    #
    # The matrix that maps from S1's coordinates to S0's.
    M = np.zeros((4,4))
    for s0_axis in range(3):
        log.info(f"Checking S0 axis {s0_axis}.")

        s0_distances = list(get_distances(s0, list(matches.values()), s0_axis))

        log.debug(f"Got S0 distances {s0_distances}.")

        # Check each of S1's axes for a match. Technically we only
        # have to check the axes we haven't matched yet, but for now,
        # we just check them all.
        for s1_axis in range(3):
            log.info(f"Checking S1 axis {s1_axis}.")

            s1_distances = list(get_distances(s1, list(matches.keys()), s1_axis))

            log.debug(f"Got S1 distances {s1_distances}.")

            # Check the list of distances from the first scanner against the
            # list for the second. There are only three possibilities:
            #
            #   - If the numbers match, then the two axes are the same.
            #
            #   - If the numbers from the second scanner are in reverse
            #     order, relative to the first scanner, then the axes are
            #     the same, but the second scanner is looking in the
            #     opposite direction along this axis.
            #
            #   - If the numbers don't match, these are different axes.
            if s0_distances == s1_distances:
                log.info("Axes match!")
                M[s0_axis][s1_axis] = 1
            elif s0_distances == list(reversed(s1_distances)):
                log.info("Axes match, direction swapped.")
                M[s0_axis][s1_axis] = -1
            else:
                log.info("Axes don't match.")

    # Now that we've got the matrix set up to convert S1's coordinate axes
    # to S0's, add the translation along each axis to the matrix. To get
    # the offsets, we can take one beacon from S1, apply the matrix M to
    # it, and then subtract it from the matching beacon seen by S0.
    i, j = next(iter(matches.items()))

    # Go to homogeneous coordinates.
    b0 = np.vstack((s0.get_beacon_array()[:,[j]], [1]))
    b1 = np.vstack((s1.get_beacon_array()[:,[i]], [1]))

    # Apply the transformation matrix we have so far to map b1 to S0's
    # coordinate space. Note that `@' is matrix product (`*' is the
    # element-wise product).
    b1 = M @ b1

    # Now subtract from the corresponding beacon seen by S0 to get the
    # offset.
    d = b0 - b1
    
    # Update our matrix with the translation on each axis.
    d[3,0] = 1
    M[:,3] = d.reshape(4)
    log.debug(f"Got matrix {M} for scanners {s0.name}, {s1.name}.")

    # Re-apply the matrix to b1 and check that we get the expected
    # coordinates.
    b1 = np.vstack((s1.get_beacon_array()[:,[i]], [1]))
    assert np.all(b0 == M @ b1)

    # Invert the matrix and make sure we can go from b0 to b1.
    M_p = np.linalg.inv(M)
    assert np.all(b1 == M_p @ b0)
    return M
 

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
    #
    # For the first part of the problem, we need to figure out how many beacons
    # there actually are. We can do that by mapping all the scanners to the same
    # coordinate system (S0's), then we can just count the unique beacons.
    logging.basicConfig(level='DEBUG')
    parser = argparse.ArgumentParser()
    parser.add_argument("input_file", type=argparse.FileType())
    args = parser.parse_args()
    scanners = parse_reports(args.input_file)

    # Try to get the offset between each pair of scanners by finding a set of
    # beacons detected by both.
    transforms = defaultdict(dict)
    for i, j in itertools.combinations(range(len(scanners)), 2):
        log.info(f"Checking scanners {i}, {j}")
        
        # TODO: we're recomputing the distance matrix for each scanner multiple
        # times as we go through this loop; we should compute them all first,
        # then loop over again to check for matching beacons.
        M = get_scanner_offset(scanners[i], scanners[j])

        log.debug(f"Got matrix {M} for scanners {i}, {j}.")

        if M is not None:
            transforms[i][j] = M

            # M is the transform from S_j to S_i; to get the transform from
            # S_i to S_j, we can invert the matrix.
            transforms[j][i] = np.linalg.inv(M)
    
    # Walk the graph of transforms, starting at 0, until we visit every other
    # scanner. If we can't reach them all, then we don't have enough information
    # to map every scanner back to S0's coordinate space.
    paths = {}
    q = deque([[0]])
    while q:
        # Check if we're at the goal state: we have a path to every scanner.
        if len(paths) == len(scanners):
            log.info("Found paths to all scanners!")
            break

        # Pop off the most recent path.
        path = q.popleft()

        log.debug(f"Checking path {path}.")

        scanner = path[-1]
        if not scanner in paths:
            # Add this path to the set of paths we've found to a target node.
            paths[scanner] = path[:-1]

            # Follow any links from this node.
            for n in transforms[scanner]:
                if not n in paths:
                    q.append(path + [n])
                    
    log.debug(f"Got paths {paths}.")
    
    # At this point, we should know how to map all the scanners into S0's
    # coordinate frame. So do that, then figure out how many beacons there
    # actually are by counting them, skipping any duplicates.
    world_matrices = {}
    for scanner, path in paths.items():
        path = path + [scanner]
        M = np.eye(4)
        for i, j in itertools.pairwise(path):
            M @= transforms[i][j]
        world_matrices[scanner] = M

    log.debug(f"Got world matrices {world_matrices}.")

    # Go through each scanner, and map all the beacons into scanner 0's
    # coordinate space.
    all_beacons = set()
    all_scanners = []
    for sid in range(len(scanners)):
        log.info(f"Converting beacons for scanner {sid}.")

        # Get the position of this scanner, relative to scanner 0.        
        M = world_matrices[sid]
        pos = M[0:3,3].astype(int)
        all_scanners.append(pos)
        log.info(f"Scanner {sid} is at {pos} relative to scanner 0.")
        
        # Get the beacon array, vstack over 1s (homogeneous coordinates), then
        # multiply by the world matrix for this scanner -- that will convert
        # all the coordinates to be relative to scanner 0.
        b = scanners[sid].get_beacon_array()
        b = np.vstack((b, np.ones(b.shape[1])))
        a = M @ b
        log.debug(f"Beacons in S0's coordinate system {a.astype(int)}.")

        # Add all the beacons to the beacon set.
        for r in a[0:3].T:
            all_beacons.add(tuple(r))

    log.info(f"Found {len(all_beacons)} beacons; dumping list...")
    for b in sorted(all_beacons):
        log.info(f"{b[0]}, {b[1]}, {b[2]}")

    # Find the largest Manhattan distance between any pair of scanners. To do
    # that, we once again build a distance matrix, this time with the Manhattan
    # distance as the distance metric, then we just take the max.
    s = np.array(all_scanners).reshape(len(scanners), 1, 3)
    t = s.reshape(1, len(scanners), 3)
    d = np.sum(np.abs(s - t), axis=2)
    log.debug(f"Got scanner distance matrix of shape {d.shape}.")
    log.debug(f"Scanner distances: {d}")
    log.info(f"Max distance between scanners is {np.max(d)}.")


if __name__ == "__main__":
    main()
