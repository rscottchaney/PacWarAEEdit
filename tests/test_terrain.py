import os
import tempfile
import unittest

from witpae import terrain


def hex_data(cells=None, default=2):
    """A pwhexe.dat image: every hex `default` terrain and playable; cells maps (x, y) to (terrain, edge byte)."""
    data = bytearray(terrain.FILE_SIZE)
    for x in range(terrain.COLUMNS):
        for y in range(terrain.ROWS):
            data[(x * terrain.ROWS + y) * terrain.RECORD_SIZE + terrain.TERRAIN_OFFSET] = default
    for (x, y), (kind, edge) in (cells or {}).items():
        start = (x * terrain.ROWS + y) * terrain.RECORD_SIZE
        data[start + terrain.TERRAIN_OFFSET] = kind
        data[start + terrain.EDGE_OFFSET] = edge
    return bytes(data)


class TerrainTests(unittest.TestCase):
    def test_load_and_classify(self):
        cells = {(10, 20): (0, 0), (11, 20): (1, 0), (12, 20): (2, 0), (13, 20): (2, 255), (0, 0): (0, 255)}
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, terrain.FILE_NAME)
            with open(path, "wb") as f:
                f.write(hex_data(cells, default=0))
            hexes = terrain.HexMap.load(path)
        self.assertEqual([hexes.has_land(x, 20) for x in (10, 11, 12, 13)], [False, True, True, False])
        self.assertEqual([hexes.has_sea(x, 20) for x in (10, 11, 12, 13)], [True, True, False, False])
        self.assertEqual([hexes.is_playable(x, 20) for x in (10, 11, 12, 13)], [True, True, True, False])
        self.assertFalse(hexes.is_playable(0, 0))

    def test_column_major_indexing(self):
        # (x, y) and (y, x) must be different records: only (3, 7) is sea.
        hexes = terrain.HexMap(hex_data({(3, 7): (0, 0)}))
        self.assertFalse(hexes.has_land(3, 7))
        self.assertTrue(hexes.has_land(7, 3))
        # The last row of a column is not the first row of the next.
        hexes = terrain.HexMap(hex_data({(4, 204): (0, 0)}))
        self.assertFalse(hexes.has_land(4, 204))
        self.assertTrue(hexes.has_land(5, 0))

    def test_out_of_range_is_not_playable(self):
        hexes = terrain.HexMap(hex_data())
        for x, y in ((-1, 0), (0, -1), (232, 0), (0, 205), (400, 400)):
            self.assertFalse(hexes.is_playable(x, y), (x, y))
            self.assertFalse(hexes.has_land(x, y))
            self.assertFalse(hexes.has_sea(x, y))
        self.assertTrue(hexes.is_playable(231, 204))
        self.assertFalse(hexes.is_playable("1", 2))
        self.assertFalse(hexes.is_playable(True, 2))

    def test_size_validation(self):
        for size in (0, 56, terrain.FILE_SIZE - 56, terrain.FILE_SIZE + 56, terrain.FILE_SIZE - 1):
            with self.assertRaisesRegex(ValueError, "pwhexe.dat must be"):
                terrain.HexMap(bytes(size))

    def test_find_hex_file(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            self.assertIsNone(terrain.find_hex_file([a, b]))
            self.assertIsNone(terrain.find_hex_file([]))
            for folder in (a, b):
                with open(os.path.join(folder, terrain.FILE_NAME), "wb") as f:
                    f.write(b"x")
            self.assertEqual(terrain.find_hex_file([b, a]), os.path.join(b, terrain.FILE_NAME))
            self.assertEqual(terrain.find_hex_file([os.path.join(a, "missing"), a]), os.path.join(a, terrain.FILE_NAME))


if __name__ == "__main__":
    unittest.main()
