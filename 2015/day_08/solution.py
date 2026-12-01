#!/usr/bin/env python3

import re
import unittest

from functools import reduce

def count_code_chars(s):
    # Everything in the original string is a "code" character.
    # print(f"{s} -> {len(s)}")
    return len(s)

# Count the "memory" characters in a string. We need to handle three kinds
# of escaped characters:
#
#   - \\   (escaped backslash)
#   - \"   (escaped double quote)
#   - \xhh (hex encoding)
#
# Each of the above is multiple "code" characters but only a single "memory"
# character.
def count_mem_chars(s):
    # Note that when using a backslash to escape a double quote in a raw
    # string, the backslash _remains in the resulting string_.
    escaped_chars = s.count(r"\\")
    escaped_quotes = re.findall(r'(?:\\\\)*\\".+?', s)
    hex_chars = re.findall(r"\\x[0-9a-f]{2}", s)

    # print(f"For string {s}, got escaped_chars = {escaped_chars}, escaped_quotes = {escaped_quotes}, hex_chars = {hex_chars}")

    # The "memory" size for the string is the length of the string:
    #
    #   - minus 2 for the enclosing quotes ("foo")
    #   - minus 1 for each escaped character ("aaa\"aaa" has 7 characters, since the
    #     escaped quote is a single character in "memory")
    #   - minus 3 for each hex-encoded character (since \x01 becomes the character
    #     with value 0x1)
    return len(s) - 2 - escaped_chars - len(escaped_quotes) - 3 * len(hex_chars)

class TestCountChars(unittest.TestCase):
    def test_count_code_chars(self):
        self.assertEqual(count_code_chars(r'""'), 2)
        self.assertEqual(count_code_chars(r'"abc"'), 5)
        self.assertEqual(count_code_chars(r'"\\"'), 4)
        self.assertEqual(count_code_chars(r'"\\\""'), 6)
        self.assertEqual(count_code_chars(r'"aaa\"aaa"'), 10)
        self.assertEqual(count_code_chars(r'"\x27"'), 6)
        self.assertEqual(count_code_chars(r'"\\zrs\\syur"'), 13)
        self.assertEqual(count_code_chars(r'"\x27\\zrs"'), 11)
        self.assertEqual(count_code_chars(r'"fdan\\\x9e"'), 12)
        
    def test_count_mem_chars(self):
        self.assertEqual(count_mem_chars(r'""'), 0)
        self.assertEqual(count_mem_chars(r'"abc"'), 3)
        self.assertEqual(count_mem_chars(r'"\\"'), 1) 
        self.assertEqual(count_mem_chars(r'"\\\""'), 2)
        self.assertEqual(count_mem_chars(r'"aaa\"aaa"'), 7)
        self.assertEqual(count_mem_chars(r'"\x27"'), 1)
        self.assertEqual(count_mem_chars(r'"\\zrs\\syur"'), 9)
        self.assertEqual(count_mem_chars(r'"\x27\\zrs"'), 5)
        self.assertEqual(count_mem_chars(r'"fdan\\\x9e"'), 6)
        
test_strings = [
    r'""',
    r'"abc"',
    r'"aaa\"aaa"',
    r'"\x27"',
]

def main():
    # code_chars = sum(map(count_code_chars, test_strings))
    # mem_chars = sum(map(count_mem_chars, test_strings))

    with open("input.txt") as input_file:
        strings = [l.strip() for l in input_file]
        print(f"Got strings: {strings}")
        code_chars = sum(map(count_code_chars, strings))
        mem_chars = sum(map(count_mem_chars, strings))
        print(f"code_chars = {code_chars}, mem_chars = {mem_chars}")
        print(f"difference = {code_chars - mem_chars}")
        
if __name__ == "__main__":
    main()
