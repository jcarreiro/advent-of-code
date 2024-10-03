import argparse
import matplotlib.pyplot as plt
import numpy as np
import re
import unittest

from dataclasses import dataclass
from enum import Enum
from mpl_toolkits.mplot3d.art3d import Poly3DCollection


class CubeState(Enum):
    OFF = 0
    ON = 1


@dataclass(frozen=True)
class Region:
    """A region where all of the reactor cubes have the same state. Note that
    regions exclude their larger coordinate on each axis; e.g. the region (0, 1,
    0, 1, 0, 1) includes a single reactor cube, at (0, 0, 0).

    """ 
    left: int
    right: int
    bottom: int
    top: int
    back: int
    front: int
    cube_state: CubeState

    @staticmethod
    def from_bounds(bounds, cube_state):
        return Region(*bounds, cube_state)

    def as_3d_poly(self, **kwargs):
        # The faces of the unit cube, as column vectors in homogeneous
        # coordinates.
        unit_cube = np.array([
            [0, 0, 1, 1, 0, 0, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 1, 1, 0, 0, 1, 1],
            [1, 0, 0, 1, 0, 0, 0, 0, 0, 0, 1, 1, 0, 0, 1, 1, 1, 1, 1, 1, 1, 0, 0, 1],
            [0, 0, 0, 0, 0, 1, 1, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0, 1, 1, 0, 1, 1, 1, 1],
            [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1],
        ])
        # The scale and transformation matrix.
        M = np.array([
            [self.length(), 0,             0,            self.left],
            [0,             self.height(), 0,            self.bottom],
            [0,             0,             self.width(), self.back],
            [0,             0,             0,            1],
        ])
        # Scale and transform the unit cube, then convert to a Poly3DCollection.
        cuboid = M @ unit_cube
        cuboid = np.reshape(cuboid[0:3].T, (6, 4, 3))
        return Poly3DCollection(cuboid, **kwargs)

    def length(self):
        return self.right - self.left

    def height(self):
        return self.top - self.bottom

    def width(self):
        return self.front - self.back

    def volume(self):
        return self.length() * self.height() * self.width()

    def intersects(self, other):
        return not (
            self.left >= other.right or
            self.right <= other.left or
            self.bottom >= other.top or
            self.top <= other.bottom or
            self.back >= other.front or
            self.front <= other.back
        )

    def intersect(self, other):
        if self.intersects(other):
            return Region(
                left=max(self.left, other.left),
                right=min(self.right, other.right),
                bottom=max(self.bottom, other.bottom),
                top=min(self.top, other.top),
                back=max(self.back, other.back),
                front=min(self.front, other.front),
                cube_state=self.cube_state,
            )
        return None

    def subtract(self, other):
        # Subtract other from self and return a new set of regions which
        # represent the difference.
        #
        # Side view:
        #
        #            r1 inside r0                  r1 covers r0
        #   
        #       l    l'        r'    r     l' l                    r  r'
        #   t   +----+---------+-----+        +--------------------+
        #       |    |         |     |        |                    |
        #   t'  |    +---------+     |     +--------------------------+
        #       |    |         |     |     |                          |
        #   b'  |    +---------+     |     +--------------------------+
        #       |    |         |     |        |                    |
        #   b   +----+---------+-----+        +--------------------+
        #
        # If the regions don't intersect, then the result of subtracting them
        # is always an empty region.
        if not self.intersects(other):
            return []

        # First, create regions for the part of this region to the left and
        # right of the other region.
        regions = []
        if self.left < other.left and self.right > other.left:
            regions.append(
                Region.from_bounds(
                    (
                        self.left,
                        other.left,
                        self.bottom,
                        self.top,
                        self.back,
                        self.front,
                    ),
                    self.cube_state,
                )
            )

        if self.left < other.right and self.right > other.right:
            regions.append(
                Region.from_bounds(
                    (
                        other.right,
                        self.right,
                        self.bottom,
                        self.top,
                        self.back,
                        self.front,
                    ),
                    self.cube_state,
                )
            )

        # Next, create regions for the part of this region above and below
        # the other region.
        if self.bottom < other.bottom and self.top > other.bottom:
            regions.append(
                Region.from_bounds(
                    (
                        max(self.left, other.left),
                        min(self.right, other.right),
                        self.bottom,
                        other.bottom,
                        self.back,
                        self.front,
                    ),
                    self.cube_state,
                ),
            )

        if self.bottom < other.top and self.top > other.top:
            regions.append(
                Region.from_bounds(
                    (
                        max(self.left, other.left),
                        min(self.right, other.right),
                        other.top,
                        self.top,
                        self.back,
                        self.front,
                    ),
                    self.cube_state,
                ),
            )

        # Next, create regions for the part of this region in front of and
        # behind the other region.
        if self.back < other.back and self.front > other.back:
            regions.append(
                Region.from_bounds(
                    (
                        max(self.left, other.left),
                        min(self.right, other.right),
                        max(self.bottom, other.bottom),
                        min(self.top, other.top),
                        self.back,
                        other.back,
                    ),
                    self.cube_state,
                ),
            )

        if self.back < other.front and self.front > other.front:
            regions.append(
                Region.from_bounds(
                    (
                        max(self.left, other.left),
                        min(self.right, other.right),
                        max(self.bottom, other.bottom),
                        min(self.top, other.top),
                        other.front,
                        self.front,
                    ),
                    self.cube_state,
                ),
            )

        return regions


class TestRegion(unittest.TestCase):
    def test_from_bounds(self):
        r = Region.from_bounds([-10, 10, -10, 10, -10, 10], CubeState.ON)
        self.assertEqual(r.left, -10)
        self.assertEqual(r.right, 10)
        self.assertEqual(r.bottom, -10)
        self.assertEqual(r.top, 10)
        self.assertEqual(r.back, -10)
        self.assertEqual(r.front, 10)

    def test_volume(self):
        r0 = Region.from_bounds([0, 1, 0, 1, 0, 1], CubeState.ON)
        self.assertEqual(r0.volume(), 1)

        r0 = Region.from_bounds([-5, 5, -10, 10, -20, 20], CubeState.ON)
        self.assertEqual(r0.volume(), 10 * 20 * 40)

    def test_intersects(self):
        r0 = Region.from_bounds([-10, 10, -10, 10, -10, 10], CubeState.ON)
        test_cases = [
            # Doesn't overlap on any axis.
            ((11, 12, 11, 12, 11, 12), False),
            # Only overlaps on x.
            ((9, 10, 11, 12, 11, 12), False),
            # Only overlaps on y.
            ((11, 12, 9, 10, 11, 12), False),
            # Only overlaps on z.
            ((11, 12, 11, 12, 9, 10), False),
            # Region contained within r0.
            ((-5, 5, -5, 5, -5, 5), True),
            # "Touches" on x axis, but doesn't overlap.
            ((-20, -10, -5, 15, -5, 15), False),
        ]
        for bounds, expected in test_cases:
            r1 = Region.from_bounds(bounds, CubeState.ON)
            actual = r0.intersects(r1)
            self.assertEqual(
                actual,
                expected,
                f"{r0} intersects {r1} = {actual} (expected {expected})"
            )

    def test_subtract(self):
        # Subtract the unit cube from a larger cube which encloses it.
        r0 = Region.from_bounds((0, 3, 0, 3, 0, 3), CubeState.ON)
        r1 = Region.from_bounds((1, 2, 1, 2, 1, 2), CubeState.ON)
        diff = r0.subtract(r1)
        self.assertEqual(
            diff,
            [
                Region.from_bounds((0, 1, 0, 3, 0, 3), CubeState.ON),  # left
                Region.from_bounds((2, 3, 0, 3, 0, 3), CubeState.ON),  # right
                Region.from_bounds((1, 2, 0, 1, 0, 3), CubeState.ON),  # bottom
                Region.from_bounds((1, 2, 2, 3, 0, 3), CubeState.ON),  # top
                Region.from_bounds((1, 2, 1, 2, 0, 1), CubeState.ON),  # back
                Region.from_bounds((1, 2, 1, 2, 2, 3), CubeState.ON),  # front
            ],
        )

        # Subtract a cuboid that extends past r0 on the left and right sides.
        r1 = Region.from_bounds((-1, 4, 1, 2, 1, 2), CubeState.ON)
        diff = r0.subtract(r1)
        self.assertEqual(
            diff,
            [
                Region.from_bounds((0, 3, 0, 1, 0, 3), CubeState.ON),  # bottom
                Region.from_bounds((0, 3, 2, 3, 0, 3), CubeState.ON),  # top
                Region.from_bounds((0, 3, 1, 2, 0, 1), CubeState.ON),  # back
                Region.from_bounds((0, 3, 1, 2, 2, 3), CubeState.ON),  # front
            ],
        )

        # Subtract a cuboid that extends past r0 on the top and bottom sides.
        r1 = Region.from_bounds((1, 2, -1, 4, 1, 2), CubeState.ON)
        diff = r0.subtract(r1)
        self.assertEqual(
            diff,
            [
                Region.from_bounds((0, 1, 0, 3, 0, 3), CubeState.ON),  # left
                Region.from_bounds((2, 3, 0, 3, 0, 3), CubeState.ON),  # right
                Region.from_bounds((1, 2, 0, 3, 0, 1), CubeState.ON),  # back
                Region.from_bounds((1, 2, 0, 3, 2, 3), CubeState.ON),  # front
            ],
        )

        # Subtract a cuboid that extends past r0 on the front and back sides.
        r1 = Region.from_bounds((1, 2, 1, 2, -1, 4), CubeState.ON)
        diff = r0.subtract(r1)
        self.assertEqual(
            diff,
            [
                Region.from_bounds((0, 1, 0, 3, 0, 3), CubeState.ON),  # left
                Region.from_bounds((2, 3, 0, 3, 0, 3), CubeState.ON),  # right
                Region.from_bounds((1, 2, 0, 1, 0, 3), CubeState.ON),  # bottom
                Region.from_bounds((1, 2, 2, 3, 0, 3), CubeState.ON),  # top
            ],
        )

        # Subtract a cuboid that doesn't intersect with r0.
        r1 = Region.from_bounds((4, 5, 4, 5, 4, 5), CubeState.ON)
        diff = r0.subtract(r1)
        self.assertEqual(diff, [])

        # Subtract a cuboid that completely covers r0.
        r1 = Region.from_bounds((-1, 4, -1, 4, -1, 4), CubeState.ON)
        diff = r0.subtract(r1)
        self.assertEqual(diff, [])

        # This is a case that we seem to be getting wrong in example_02.
        r0 = Region(left=-20, right=2, bottom=-21, top=-3, back=17, front=29, cube_state=CubeState.ON)
        r1 = Region(left=2, right=48, bottom=-22, top=23, back=-23, front=28, cube_state=CubeState.ON)
        diff = r0.subtract(r1)
        self.assertEqual(diff, [])

def plot_reactor(regions):
    fig = plt.figure()
    ax = fig.add_subplot(projection='3d')
    for r in regions:
        fcolor = '#FFD65DC0' if r.cube_state == CubeState.ON else '#7A88CCC0'
        ax.add_collection(r.as_3d_poly(facecolors=fcolor, edgecolors='k'))
    ax.set_aspect('equal')
    ax.set_xlim([-55, 55])
    ax.set_ylim([-55, 55])
    ax.set_zlim([-55, 55])
    plt.show()

    
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["initialize", "reboot"])
    parser.add_argument("input_file", type=argparse.FileType())
    args = parser.parse_args()

    print(args)

    reboot_steps = [line.strip() for line in args.input_file]

    # We solved part one of the problem by tracking the reactor state as a numpy
    # array, updating a slice of the array as we executed each reboot step. This
    # worked because we only needed to track the region [-50, 50] on each axis,
    # by definition.
    #
    # For part two, this constraint no longer applies, and we need to run the
    # reboot steps for _all_ cubes in the reactor. The resulting number of cubes
    # is much too large to track them all in a numpy array. For example, the
    # solution to the example given in the second part of the problem is that
    # 2,758,514,936,282,235 cubes are on after all of the reboot steps are run.
    # If we assume that each cube requires one byte of storage, this means that
    # the reactor state will take _at least_ 2,569,067 GiB to store (since we
    # must have at least enough storage for all the cubes that are ON at the end
    # of the reboot), which is obviously not feasible.
    #
    # To solve the problem, instead of storing the state of every individual
    # reactor cube, we will store a set of regions, each of which is a
    # rectangular cuboid composed of reactor cubes which are all in the same
    # state (ON or OFF). Then, for each reboot step, we do the following:
    #
    #   1. Identify which of our regions overlap the region for the reboot step.
    #
    #   2. Update and/or split those regions as necessary to create new regions
    #      where all of the reactor elements have the same state.
    #
    #   3. Add the new region from the reboot step to our region list.
    #
    # The current set of regions.
    regions = []
    step_count = 0
    init_region = Region.from_bounds([-50, 51, -50, 51, -50, 51], CubeState.ON)
    for step in reboot_steps:
        # The line should be of the form: (on|off) x=N..N,y=N..N,z=N..N
        m = re.match(
            r"(on|off) x=(-?\d+)..(-?\d+),y=(-?\d+)..(-?\d+),z=(-?\d+)..(-?\d+)", step
        )
        cmd = m[1].upper()
        bounds = np.array([int(m[i]) for i in range(2, 8)])

        print(f"Got reboot step: {cmd} {bounds}")

        # The reboot command must be either "on" or "off".
        assert cmd == "ON" or cmd == "OFF"

        # Our regions exclude the larger endpoint, but the reboot commands
        # include both endpoints (e.g. 10..12 means to apply to the command to
        # the cubes at indices 10, 11, and 12), so we need to adjust the bounds
        # here.
        bounds[1::2] += 1

        # If we are "initializing" the reactor, then we only need to consider
        # the cubes in the region x = [-50, 50], y = [-50, 50], z = [-50, 50].
        new_region = Region(*bounds, cube_state=CubeState[cmd])
        if args.mode == "initialize":
            new_region = new_region.intersect(init_region)
            # Skip regions that lie entirely outside the initialization
            # procedure region.
            if new_region == None:
                print("Region is outside of initialiation procedure region; skipped")
                continue
        
        new_regions = [new_region]
        if regions:
            # Find all of the regions which intersect the new region.
            #
            # TODO: we can probably speed this up by keeping multiple lists,
            #       sorted by the left edge of each region, one for each axis.
            for r in regions:
                if r.intersects(new_region):
                    print(f"{r} intersects {new_region}")

                    # Subtract the new region from the existing region.
                    diff = r.subtract(new_region)
                    
                    print(f"Got diff {diff}")

                    new_regions += diff
                else:
                    # This region doesn't intersect the new region, so keep it.
                    new_regions.append(r)
                    
        regions = new_regions
        on_count = sum([r.volume() for r in regions if r.cube_state == CubeState.ON])
        step_count += 1
        print(f"New regions: {regions}")
        print(f"After step {step_count}, {on_count} cubes are ON.")

        # Do a voxel plot of part of the reactor, just for fun.
        # plot_reactor(regions)

    # Count how many cubes are on after the reboot steps.
    on_count = sum([r.volume() for r in regions if r.cube_state == CubeState.ON])
    print(f"After reboot, {on_count} cubes are on.")
        

if __name__ == "__main__":
    main()
