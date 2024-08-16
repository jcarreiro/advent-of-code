import unittest

from solution import Point, Bounds


class BoundsTest(unittest.TestCase):
    def test_create(self):
        b = Bounds(-1, 1, 1, -1)
        self.assertEqual(b.left, -1)
        self.assertEqual(b.top, 1)
        self.assertEqual(b.right, 1)
        self.assertEqual(b.bottom, -1)

    def test_extend(self):
        b = Bounds.empty()
        b.extend(Point(0, 0))
        self.assertEqual(b.left, 0)
        self.assertEqual(b.top, 0)
        self.assertEqual(b.right, 0)
        self.assertEqual(b.bottom, 0)

        b.extend(Point(1, 1))
        self.assertEqual(b.left, 0)
        self.assertEqual(b.top, 1)
        self.assertEqual(b.right, 1)
        self.assertEqual(b.bottom, 0)

        b.extend(Point(-1, -1))
        self.assertEqual(b.left, -1)
        self.assertEqual(b.top, 1)
        self.assertEqual(b.right, 1)
        self.assertEqual(b.bottom, -1)

    def test_union(self):
        b = Bounds(-1, -1, -1, -1)
        b.union(Bounds(1, 1, 1, 1))
        self.assertEqual(b.left, -1)
        self.assertEqual(b.top, 1)
        self.assertEqual(b.right, 1)
        self.assertEqual(b.bottom, -1)

        
class PointTest(unittest.TestCase):
    def test_create(self):
        p = Point(0, 0)
        self.assertEqual(p.x, 0)
        self.assertEqual(p.y, 0)

    def test_equal(self):
        p = Point(1, 2)
        q = Point(3, 4)
        self.assertNotEqual(p, q)

        q = Point(1, 2)
        self.assertEqual(p, q)

    def test_add(self):
        p = Point(1, 2)
        q = Point(3, 4)
        self.assertEqual(p + q, Point(4, 6))

    def test_subtract(self):
        p = Point(3, 4)
        q = Point(1, 2)
        self.assertEqual(p - q, Point(2, 2))

        
class ScannerTest(unittest.TestCase):
    def test_create(self):
        s = Scanner(name="s0", position=Point(0, 0))
        self.assertEqual(s.name, "s0")
        self.assertEqual(s.position, Point(0, 0))
        self.assertEqual(s.beacons, [])

    def test_add_beacon(self):
        s = Scanner(name="s0", position=Point(0, 0))
        s.add_beacon(Beacon(name="b0", position=Point(1, 1)))
        self.assertEqual(s.beacons, [Beacon(name="b0", position=Point(1, 1))])

    def test_get_beacon_array(self):
        s = Scanner(
            name="s0",
            position=Point(0, 0),
            beacons=[
                Beacon(name="b0", position=Point(1, 1)),
                Beacon(name="b1", position=Point(-1, -1)),
            ],
        )
        self.assertTrue(np.all(s.get_beacon_array() == np.array([[1, 1], [-1, -1]])))

        
class TestSolution(unittest.TestCase):
    def test_build_distance_matrix(self):
        d = build_distance_matrix(
            np.array([
                [0, 1],
                [0, 1],
                [0, 0],
            ]))
        print(d)
        self.assertEqual(d.shape, (2, 2))
        self.assertAlmostEqual(d[0][1], np.sqrt(2))


if __name__ == "__main__":
    unittest.main()
