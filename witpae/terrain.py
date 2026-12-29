"""The game's hex terrain file, pwhexe.dat (in the game folder, beside the SAVE folder).

47,560 records of 56 bytes: 232 columns (x 0..231) by 205 rows (y 0..204), stored column-major, so the
record of hex (x, y) is number x * 205 + y. Byte 30 says what the hex holds (0 all sea, 1 coastal: land
and sea, 2 all land); byte 35 is 255 for hexes outside the playable map (the border frame).
"""

import os

FILE_NAME = "pwhexe.dat"
COLUMNS, ROWS = 232, 205
RECORD_SIZE = 56
FILE_SIZE = COLUMNS * ROWS * RECORD_SIZE
TERRAIN_OFFSET = 30
EDGE_OFFSET = 35
OFF_MAP = 255


class HexMap:
    def __init__(self, data):
        if len(data) != FILE_SIZE:
            raise ValueError(f"{FILE_NAME} must be {FILE_SIZE} bytes ({COLUMNS} x {ROWS} hexes of {RECORD_SIZE} "
                             f"bytes), not {len(data)}")
        self._data = bytes(data)

    @classmethod
    def load(cls, path):
        with open(path, "rb") as f:
            return cls(f.read())

    def _record(self, x, y):
        if (isinstance(x, bool) or isinstance(y, bool) or not isinstance(x, int) or not isinstance(y, int)
                or not 0 <= x < COLUMNS or not 0 <= y < ROWS):
            return None
        return (x * ROWS + y) * RECORD_SIZE

    def is_playable(self, x, y):
        start = self._record(x, y)
        return start is not None and self._data[start + EDGE_OFFSET] != OFF_MAP

    def has_land(self, x, y):
        return self.is_playable(x, y) and self._data[self._record(x, y) + TERRAIN_OFFSET] in (1, 2)

    def has_sea(self, x, y):
        return self.is_playable(x, y) and self._data[self._record(x, y) + TERRAIN_OFFSET] in (0, 1)


def find_hex_file(folders):
    """The first folder's pwhexe.dat that exists, or None."""
    for folder in folders:
        path = os.path.join(folder, FILE_NAME)
        if os.path.isfile(path):
            return path
    return None
