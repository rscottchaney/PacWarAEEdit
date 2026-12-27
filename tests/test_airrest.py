import os
import unittest
from types import SimpleNamespace

from witpae import aircraft, airgroups, airrest, bases, mapview
from witpae.container import SaveFile

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
SAVE_015 = os.path.join(DATA_DIR, "going2_411210.pws")


def fake_row(gid, fatigue=5.0, planes=10, type_id=0, location=1, distance=20, train=0, rest=0, fam=None,
             nation=4, away=0):
    """A Row with a stand-in group, for tests of the pure ordering rules; `away` puts the place that many hexes east
    of hex (10, 10) on one row."""
    return airrest.Row(SimpleNamespace(id=gid), "plane", type_id, "t", fam or airrest.family(type_id), location,
                       f"place {location}", planes, 10, fatigue, 40.0, train, rest, distance, nation, "n",
                       (10 + away, 10))


class FamilyTests(unittest.TestCase):
    def test_families(self):
        f = airrest.family
        self.assertEqual({f(0), f(1), f(2)}, {"Fighters"})
        self.assertEqual({f(3), f(12)}, {"Attack"})
        self.assertEqual({f(9), f(10), f(11)}, {"Maritime"})
        self.assertEqual(len({f(0), f(3), f(4), f(5), f(8), f(9)}), 6)

    def test_unknown_codes_are_their_own_family(self):
        self.assertEqual(airrest.family(6), "Type 6")
        self.assertEqual(airrest.family(7), "Type 7")
        self.assertNotEqual(airrest.family(6), airrest.family(7))
        self.assertEqual(airrest.family(None), "Unknown")


class OrderingTests(unittest.TestCase):
    def test_most_fatigued_order_and_limit(self):
        rows = [fake_row(i, fatigue=float(i % 7), planes=i) for i in range(1, 60)]
        top = airrest.most_fatigued(rows)
        self.assertEqual(len(top), 25)
        keys = [(-r.fatigue, -r.planes, r.group.id) for r in top]
        self.assertEqual(keys, sorted(keys))
        self.assertEqual(top[0].fatigue, 6.0)
        self.assertEqual(len(airrest.most_fatigued(rows[:3])), 3)

    def test_ties_planes_then_id(self):
        a, b, c = fake_row(9, 30.0, planes=5), fake_row(3, 30.0, planes=12), fake_row(2, 30.0, planes=12)
        self.assertEqual([r.group.id for r in airrest.most_fatigued([a, b, c])], [2, 3, 9])

    def test_candidate_filters(self):
        tired = fake_row(1, fatigue=50, location=1, type_id=0)
        rows = [
            tired,
            fake_row(2, 5, location=2),                           # fine
            fake_row(3, 5, location=1),                           # same location
            fake_row(4, 11, location=3),                          # too fatigued
            fake_row(5, 10, location=4),                          # exactly at the limit: kept
            fake_row(6, 5, location=5, distance=9),               # too close to the enemy
            fake_row(7, 5, location=6, distance=10),              # exactly at the limit: kept
            fake_row(8, 5, location=7, type_id=3),                # other family
            fake_row(9, 5, location=8, type_id=2),                # same family, other type
            fake_row(10, 5, location=9, distance=None),           # no enemy places at all
        ]
        got = [r.group.id for r in airrest.candidates(rows, tired)]
        self.assertEqual(sorted(got), [2, 5, 7, 9, 10])
        self.assertEqual(sorted(r.group.id for r in airrest.candidates(rows, tired, max_fatigue=4)), [])
        self.assertEqual(sorted(r.group.id for r in airrest.candidates(rows, tired, 20, 0)),
                         [2, 4, 5, 6, 7, 9, 10])

    def test_candidate_sort_order(self):
        # Each level of the key decides only when every level before it is tied.
        tired = fake_row(1, fatigue=50, location=1, type_id=0, nation=4)
        rows = [
            fake_row(30, 1, location=2, away=1, nation=5),                     # other air force loses to all below
            fake_row(20, 4, location=3, away=5),                               # same air force, farther
            fake_row(21, 4, location=4, away=3, type_id=2),                    # nearer than 20; other type, no rest
            fake_row(22, 4, location=5, away=3, type_id=0, rest=10),           # as 21 but same type
            fake_row(23, 6, location=6, away=3, type_id=2, train=20, rest=30),  # standing down beats 21 and 22
            fake_row(24, 6, location=7, away=3, type_id=0, train=20, rest=30),  # same type beats 23
            fake_row(25, 2, location=8, away=3, type_id=0, train=20, rest=30),  # lower fatigue beats 24
            fake_row(26, 2, location=9, away=3, type_id=0, train=20, rest=30),  # id breaks the last tie
            fake_row(27, 9, location=10, away=1, distance=None),                # nearest of all; no enemy places
        ]
        got = [r.group.id for r in airrest.candidates(rows, tired)]
        self.assertEqual(got, [27, 25, 26, 24, 23, 22, 21, 20, 30])

    def test_hexes_away_hand_computed(self):
        a, b = fake_row(1, away=0), fake_row(2, away=7)
        self.assertEqual(airrest.hexes_away(a, b), 7)
        # Odd rows sit half a hex to the right, so (10, 10) to (10, 12) is two hexes up.
        c = a._replace(hex=(10, 12))
        self.assertEqual(airrest.hexes_away(a, c), 2)
        self.assertEqual(airrest.hexes_away(a, a._replace(hex=(10, 11))), 1)

    def test_stand_down_threshold(self):
        self.assertTrue(airrest.standing_down(fake_row(1, train=25, rest=25)))
        self.assertFalse(airrest.standing_down(fake_row(1, train=25, rest=24)))


@unittest.skipUnless(os.path.exists(SAVE_015), "sample save missing")
class SaveTests(unittest.TestCase):
    def setUp(self):
        self.sf = SaveFile.load(SAVE_015)
        self.groups = {g.id: g for g in airgroups.list_airgroups(self.sf)}
        self.pindex = airgroups.pilots_by_group(self.sf)

    def rows(self, side="Allied"):
        return airrest.build_rows(self.sf, side, self.pindex, list(self.groups.values()))

    def test_group_fatigue_uses_joined_pilots_only(self):
        pilots = self.pindex[4042]  # mixed: joined and delayed pilots
        joined = [p for p in pilots if p.joined]
        late = [p for p in pilots if p.status == 1 and p.delay > 0]
        self.assertTrue(joined and late)
        for k, p in enumerate(joined):
            p.set("fatigue", k * 2)
            p.set("experience", 10 + k)
        for p in late:
            p.set("fatigue", 99)
            p.set("experience", 99)
        n = len(joined)
        count, fatigue, experience = airrest.group_stats(pilots)
        self.assertEqual(count, n)
        self.assertAlmostEqual(fatigue, sum(k * 2 for k in range(n)) / n)
        self.assertAlmostEqual(experience, 10 + (n - 1) / 2)
        self.assertEqual(airrest.group_stats([]), (0, None, None))
        self.assertEqual(airrest.group_stats(late), (0, None, None))

    def test_rows_only_eligible_groups_with_pilots(self):
        for side in ("Allied", "Japanese"):
            rows = self.rows(side)
            self.assertTrue(rows)
            for r in rows:
                self.assertTrue(r.group.can_move)
                self.assertEqual(r.group.side, side)
                self.assertGreater(r.pilots, 0)
                self.assertEqual(r.pilots, sum(p.joined for p in self.pindex[r.group.id]))
        self.assertNotEqual({r.group.id for r in self.rows("Allied")}, {r.group.id for r in self.rows("Japanese")})
        for r in self.rows():
            model = aircraft.Aircraft(self.sf, r.group.aircraft_id, "")
            self.assertEqual((r.nation_id, r.nation), (model.nation_id, model.nation))
            self.assertEqual(r.hex, bases.place_hex(self.sf, r.location_id))
        self.assertNotIn(4013, {r.group.id for r in self.rows()})  # all pilots delayed, not arrived
        with self.assertRaises(ValueError):
            airrest.build_rows(self.sf, "Neutral")

    def test_top_list_side_and_order(self):
        for side in ("Allied", "Japanese"):
            rows = self.rows(side)
            top = airrest.most_fatigued(rows)
            self.assertEqual(len(top), 25)
            self.assertTrue(all(r.group.side == side for r in top))
            fatigue = [r.fatigue for r in top]
            self.assertEqual(fatigue, sorted(fatigue, reverse=True))
            self.assertEqual(fatigue[0], max(r.fatigue for r in rows))

    def test_enemy_distance_hand_computed(self):
        row = self.rows()[0]
        x, y = bases.place_hex(self.sf, row.location_id)
        enemy = bases.Place(1, "enemy", 0, x + 5, y)   # same row: 5 hexes east
        far = bases.Place(2, "far", 0, x + 9, y)
        friendly = bases.Place(3, "friend", 1, x + 1, y)  # own side never counts
        got = airrest.enemy_distances(self.sf, 1, [row.location_id], [far, enemy, friendly])
        self.assertEqual(got, {row.location_id: 5})
        # Two rows up and one column over on the offset grid is two hexes (a diagonal step each row).
        self.assertEqual(mapview.hex_distance((4, 4), (5, 6)), 2)
        self.assertEqual(airrest.enemy_distances(self.sf, 1, [row.location_id], [friendly]), {row.location_id: None})

    def test_enemy_distance_matches_places(self):
        places = bases.list_places(self.sf)
        row = self.rows()[0]
        expected = min(mapview.hex_distance(bases.place_hex(self.sf, row.location_id), (p.x, p.y))
                       for p in places if p.side_id == 0)
        self.assertEqual(row.enemy_distance, expected)

    def pair(self):
        """Two eligible Allied groups at different places whose exchange is allowed."""
        rows = self.rows()
        first = rows[0]
        for r in rows[1:]:
            if r.location_id != first.location_id:
                return first.group, r.group
        self.fail("no pair found")

    def test_exchange_swaps_locations_like_move_to(self):
        a, b = self.pair()
        loc_a, loc_b = a.location_id, b.location_id
        base_a, base_b = a._i16(airgroups.BASE_OFFSET), b._i16(airgroups.BASE_OFFSET)
        expected_a = base_a if base_a != loc_a else loc_b
        expected_b = base_b if base_b != loc_b else loc_a
        airrest.exchange_locations(a, b)
        self.assertEqual((a.location_id, b.location_id), (loc_b, loc_a))
        self.assertEqual((a._i16(airgroups.BASE_OFFSET), b._i16(airgroups.BASE_OFFSET)), (expected_a, expected_b))

    def test_exchange_refusals_write_nothing(self):
        a, b = self.pair()
        ship = next(g for g in self.groups.values() if g.location_id >= airgroups.SHIP_LOCATION_BASE)
        unarrived = self.groups[2]
        self.assertFalse(unarrived.can_move)
        japanese = next(r.group for r in self.rows("Japanese"))
        same_place = next(r.group for r in self.rows() if r.location_id == a.location_id and r.group.id != a.id)
        cases = [(a, a, "different groups"), (a, same_place, "already at"), (a, japanese, "different sides"),
                 (a, ship, "aboard a ship"), (ship, a, "aboard a ship"), (a, unarrived, "not arrived")]
        before = {s: bytes(self.sf[s].data) for s in (airgroups.GROUP_SECTION, bases.LOCATION_SECTION)}
        for g1, g2, text in cases:
            with self.subTest(text=text, g1=g1.id, g2=g2.id):
                with self.assertRaises(ValueError) as cm:
                    airrest.exchange_locations(g1, g2)
                self.assertIn(text, str(cm.exception))
        self.assertEqual({s: bytes(self.sf[s].data) for s in before}, before)

    def test_exchange_refuses_a_place_of_the_other_side(self):
        a, b = self.pair()
        enemy = next(p for p in bases.list_places(self.sf) if p.side_id == 0)
        # Park b at an enemy place (bypassing move_to) so the swap would put a on the wrong side.
        import struct
        struct.pack_into("<h", b._data, b._offset + airgroups.LOCATION_OFFSET, enemy.id)
        before = bytes(self.sf[airgroups.GROUP_SECTION].data)
        with self.assertRaises(ValueError) as cm:
            airrest.exchange_locations(a, b)
        self.assertIn("own side", str(cm.exception))
        self.assertEqual(bytes(self.sf[airgroups.GROUP_SECTION].data), before)

    def set_type(self, group, type_id):
        data = self.sf[aircraft.AIRCRAFT_SECTION].data
        data[group.aircraft_id * aircraft.AIRCRAFT_RECORD_SIZE + aircraft.TYPE_OFFSET] = type_id

    def test_airfield_warnings(self):
        a, b = self.pair()
        self.assertNotEqual(a.aircraft_id, b.aircraft_id)
        bases.Base(self.sf, a.location_id, "").set("airfield", 5)
        bases.Base(self.sf, b.location_id, "").set("airfield", 3)
        self.set_type(b, 0)
        for type_id in (4, 9, 10, 11):  # level bomber and the maritime codes
            self.set_type(a, type_id)
            warnings = airrest.exchange_warnings(a, b)
            self.assertEqual(len(warnings), 1, type_id)
            self.assertIn(a.name, warnings[0])
        for type_id in (0, 3, 5, 8):  # other roles never warn
            self.set_type(a, type_id)
            self.assertEqual(airrest.exchange_warnings(a, b), [])
        # Going to a larger airfield is fine.
        self.set_type(a, 4)
        bases.Base(self.sf, a.location_id, "").set("airfield", 3)
        bases.Base(self.sf, b.location_id, "").set("airfield", 5)
        self.assertEqual(airrest.exchange_warnings(a, b), [])
        bases.Base(self.sf, a.location_id, "").set("airfield", 5)
        bases.Base(self.sf, b.location_id, "").set("airfield", 3)
        self.set_type(b, 9)
        self.assertEqual(len(airrest.exchange_warnings(a, b)), 1)  # b goes up to 5, only a warns
        bases.Base(self.sf, b.location_id, "").set("airfield", 5)
        self.assertEqual(airrest.exchange_warnings(a, b), [])
        # The warning does not block the exchange and is returned by it.
        bases.Base(self.sf, b.location_id, "").set("airfield", 1)
        loc_b = b.location_id
        self.assertEqual(len(airrest.exchange_locations(a, b)), 1)
        self.assertEqual(a.location_id, loc_b)


if __name__ == "__main__":
    unittest.main()
