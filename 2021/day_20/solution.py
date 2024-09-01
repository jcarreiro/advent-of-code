import argparse
import numpy as np
import unittest

# Mess with sys.path so we can load our libraries. Sadly this has to be included
# in every script we want to run from the command line, at least if we want to
# be able to run them from the year_NNNN/day_NN directory.
import os
import sys
sys.path.append(
    os.path.dirname( # advent_of_code
        os.path.dirname( # year_NNNN
            os.path.dirname(os.path.abspath(__file__)) # day_NN
        )
    )
)

from shared import logger

log = logger.Logger()

def parse_input(input_file):
    # The first line is the "algorithm", which is a sequence of either '.' or
    # '#' characters. Each character gives the value of the next output step
    # for a given input image postion (see notes below).
    program = input_file.readline().strip()

    # The program should always be 512 bytes long, per the problem statement.
    assert len(program) == 512

    # There should be a blank line separating the algorithm from the initial
    # image data.
    blank = input_file.readline().strip()
    if blank:
        raise ValueError("Expected blank line after program string!")

    # The remaining lines are the initial image.
    input_image = [line.strip() for line in input_file]
    return program, input_image

class Grid:
    def __init__(self, cells, default="."):
        self.cells = cells
        self.default = default

    @staticmethod
    def empty(width, height, default="."):
        return Grid(np.full((height, width), "."), default=default)

    @staticmethod
    def from_values(values, default="."):
        return Grid(np.array([[c for c in r] for r in values]), default=".")

    def print(self):
        print("\n".join(["".join(r) for r in self.cells.tolist()]))

    def width(self):
        return self.cells.shape[1]

    def height(self):
        return self.cells.shape[0]

    def get_default(self):
        return self.default

    def get(self, x, y):
        h, w = self.cells.shape
        if 0 <= y and y < h and 0 <= x and x < w:
            return self.cells[y, x]

        # Reading out of bounds always returns an empty cell.
        return self.default

    def set(self, x, y, c):
        # Setting a value out of bounds will raise an IndexError.
        self.cells[y][x] = c

class TestGrid(unittest.TestCase):
    def test_from_values(self):
        grid = Grid.from_values(
            [
                [".", ".", "."],
                [".", "#", "."],
                [".", ".", "."],
            ],
        )
        self.assertEqual(grid.get(1, 1), "#")

    def test_get(self):
        grid = Grid.empty(3, 3)

        # Starting grid is empty.
        self.assertEqual(grid.get(0, 0), ".")

        # Reading from outside of bounds also returns empty.
        self.assertEqual(grid.get(4, 4), ".")

        # Recreate the grid with a different default.
        grid = Grid.empty(3, 3, "#")
        self.assertEqual(grid.get(4, 4), "#")

    def test_set(self):
        grid = Grid.empty(3, 3)

        # Set a cell, then get it and make sure the value was updated.
        grid.set(0, 0, '#')
        self.assertEqual(grid.get(0, 0), '#')

        # Trying to set a cell beyond the bound raises an error.
        with self.assertRaises(IndexError):
            grid.set(4, 4, '#')

def enhance(input_grid, program):
    # Iterate over the pixels in the output image and apply the "program" to get
    # the value for each pixel.
    #
    # We have to be careful to handle the "infinite" input image correctly here.
    # Pixels outside the initial input are blank to start with, but after one
    # iteration, all pixels outside the image border (the set of pixels adjacent
    # to the input image) will have the value at address 0 in the program (since
    # by definition, those pixels were all '.' to start, and they didn't "see"
    # any of the input pixels in the first pass over the input image).
    #
    # On subsequent steps, if that value was a '.', pixels outside the current
    # image border will all stay blank; if the value was a '#', then they will
    # instead flop to the value at address 512, and so on.
    output_grid = Grid.empty(
        width=input_grid.width() + 2,
        height=input_grid.height() + 2,
        default=program[0] if input_grid.get_default() == '.' else program[511],
    )
    for oy in range(output_grid.height()):
        for ox in range(output_grid.width()):
            log.debug(f"Getting address for output cell ({ox}, {oy}).")

            # Get the address in the 'program' from which to fetch the output
            # value for this cell by reading the cells in the 3x3 square of the
            # input image centered on this index:
            #
            #   -----------+---------+----------
            #   |          |         |         |
            #   | (-1, -1) | (0, -1) | (1, -1) |
            #   |          |         |         |
            #   |----------+---------+---------|
            #   |          |         |         |
            #   | (-1,  0) | (0,  0) | (1,  0) |
            #   |          |         |         |
            #   |----------+---------+---------|
            #   |          |         |         |
            #   | (-1,  1) | (0,  1) | (1,  1) |
            #   |          |         |         |
            #   -----------+---------+----------
            #
            # The output image is two pixels larger in each dimension, so (0, 0)
            # in the output actually corresponds to (-1, -1) in the input.
            iy = oy - 1
            ix = ox - 1

            log.debug(f"Reading 3x3 area around input cell ({ix}, {iy}).")

            bits = ""
            input_pixels = []
            for i in range(3):
                input_row = []
                for j in range(3):
                    cy = iy + i - 1
                    cx = ix + j - 1

                    log.debug(f"Reading input cell ({cx}, {cy}).")

                    c = input_grid.get(cx, cy)

                    # if 0 <= cy and cy < input_height and 0 <= cx and cx < input_width:
                    #     c = input_grid[cy, cx]
                    # else:
                    #     # Cells outside the image area are all empty ('.').
                    #     c = '.'

                    log.debug(f"Got value: '{c}'.")

                    bits += c
                    input_row.append(c)
                input_pixels.append(input_row)

            log.debug(f"Got address {bits} for index ({ox}, {oy}).")

            # Log.Debug the neighborhood that was checked for each cell.
            log.debug(f"   {ix - 1:2} {ix:2} {ix + 1:2}")
            for r in range(3):
                log_line = f"{iy + r - 1:2}"
                log_line += "  "
                for c in input_pixels[r]:
                    log_line += f"{c}  "
                log.debug(log_line)

            # Set the value in the output based on the character at this index
            # in the program string.
            index = int('0b' + bits.replace('.', '0').replace('#', '1'), base=0)

            log.debug(f"Got index: {index}.")
            log.debug(f"Got output pixel: '{program[index]}'.")

            # output_grid[oy][ox] = program[index]
            output_grid.set(ox, oy, program[index])

            # Uncomment to see output image after every step:
            # output_grid.print()
    
    return output_grid
    
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("-s", "--step-count", type=int, default=2)
    parser.add_argument("input_file", type=argparse.FileType())
    args = parser.parse_args()

    # Build a grid with the initial input image.
    program, initial_image = parse_input(args.input_file)

    print(f"Got program of length {len(program)}.")
    print(program)
    print(f"Got initial image:")
    print('\n'.join(initial_image))

    input_image = Grid.from_values(initial_image)
    
    # Enhance the input image twice.
    for t in range(args.step_count):
        output_image = enhance(input_image, program)
        print(f"After step {t + 1}, got output image:")
        output_image.print()
        input_image = output_image

    # Count the number of set pixels in the final output image.
    print(np.sum(output_image.cells == '#'))

if __name__ == "__main__":
    main()
