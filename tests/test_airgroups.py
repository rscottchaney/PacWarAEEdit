import os
import tempfile
import unittest

from witpae import aircraft, airgroups, bases
from witpae.container import SaveFile

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
SAVE_015 = os.path.join(DATA_DIR, "going2_411210.pws")

SKILLS_5041 = [24, 26, 22, 22, 18, 29, 62, 19, 23, 26, 20, 49]
SKILLS_18570 = [20, 20, 26, 29, 20, 21, 41, 30, 25, 27, 21, 48]


def skills(pilot):
    return [pilot.get("skill_" + n.lower()) for n in airgroups.SKILLS]


@unittest.skipUnless(os.path.exists(SAVE_015), "sample save missing")
class AirGroupTests(unittest.TestCase):
    def setUp(self):
        self.sf = SaveFile.load(SAVE_015)
        self.groups = {g.id: g for g in airgroups.list_airgroups(self.sf)}
        self.pilots = airgroups.pilots_by_group(self.sf)

    def roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "out.pws")
            self.sf.save(path)
            return SaveFile.load(path)

    def changed(self, other, section, record_size, record):
        before = bytes(SaveFile.load(SAVE_015)[section].data)
        after = bytes(other[section].data)
        diff = [i for i in range(len(before)) if before[i] != after[i]]
        self.assertTrue(all(i // record_size == record for i in diff), "bytes changed in other records")
        return {i % record_size for i in diff}

    def test_list(self):
        self.assertEqual(len(self.groups), 2895)

    def test_base_takes_replacements(self):
        self.assertIs(self.groups[1].base_takes_replacements, True)  # Singapore: 55067 supply, airfield 6
        self.assertIs(self.groups[3].base_takes_replacements, False)  # Ominato: 4425 supply
        self.assertIsNone(self.groups[144].base_takes_replacements)  # aboard Teihoku Maru
        self.assertIsNone(self.groups[2].base_takes_replacements)  # not arrived
        singapore = bases.Base(self.sf, self.groups[1].location_id, "Singapore")
        singapore.set("supply", 20000)  # the manual asks for over 20,000
        self.assertIs(self.groups[1].base_takes_replacements, False)
        singapore.set("supply", 20001)
        self.assertIs(self.groups[1].base_takes_replacements, True)
        singapore.set("airfield", 0)
        self.assertIs(self.groups[1].base_takes_replacements, False)

    def test_group_without_pilots(self):
        g = self.groups[4156]
        self.assertEqual(g.name, "10th BS PAAC")
        self.assertEqual(g.aircraft_name, "B-10B")
        self.assertEqual([g.get(n) for n in ("morale", "experience", "altitude", "range")], [48, 43, 14200, 7])
        self.assertEqual((g.leader_id, g.pilot_count), (0, 0))
        self.assertIsNone(airgroups.get_leader(self.sf, g.leader_id))
        # Velasco I. is still linked to the group but the game shows no pilots: status 2 (wounded), not active.
        velasco = [p for p in airgroups.pilots_by_group(self.sf)[4156] if p.name == "Velasco I."]
        self.assertEqual([(p.status, p.status_label) for p in velasco], [(2, "WIA")])
        # The pilot-count byte can disagree with the pilot table (588 groups in this save).

    def test_pilot_kills(self):
        import struct
        self.assertEqual(airgroups.PILOT_KILLS_OFFSET, 38)
        p = airgroups.pilots_by_group(self.sf)[4156][0]
        struct.pack_into("<H", p._data, p._offset + 38, 300)  # two bytes: a byte alone could not hold 300
        self.assertEqual(p.kills, 300)

    def test_pilot_status_labels(self):
        p = airgroups.pilots_by_group(self.sf)[4156][0]
        for status, label in ((1, "Active"), (2, "WIA"), (3, "MIA"), (4, "KIA"), (5, "Status 5")):
            p._data[p._offset + airgroups.PILOT_STATUS_OFFSET] = status
            self.assertEqual(p.status_label, label)

    def test_pilot_delay_and_joined(self):
        import struct
        pilots = self.pilots[4042]  # 91 pilots, 16 with delay 0
        raw = {p.id: struct.unpack_from("<H", self.sf[airgroups.PILOT_SECTION].data, p.id * 180 + 48)[0]
               for p in pilots}
        self.assertEqual({p.id: p.delay for p in pilots}, raw)
        self.assertEqual(airgroups.PILOT_DELAY_OFFSET, 48)
        active = [p for p in pilots if p.status == 1]
        joined = [p for p in pilots if p.joined]
        self.assertEqual((len(active), len(joined)), (91, 16))
        self.assertTrue(all(p.delay == 0 and p.status == 1 for p in joined))
        self.assertTrue(any(p.delay > 0 for p in active))
        self.assertEqual(sum(1 for p in joined), sum(1 for p in pilots if p.status == 1 and raw[p.id] == 0))
        # A pilot who is not active is not joined whatever his delay (Velasco I., status 2).
        velasco = next(p for p in self.pilots[4156] if p.name == "Velasco I.")
        self.assertEqual((velasco.status, velasco.joined), (2, False))
        import struct
        struct.pack_into("<H", velasco._data, velasco._offset + 48, 0)
        self.assertEqual((velasco.delay, velasco.joined), (0, False))
        # Read-only: the delay is not an editable field.
        self.assertNotIn("delay", [f.name for f in airgroups.PILOT_FIELDS])

    def test_group_with_pilots_and_leader(self):
        g = self.groups[4205]
        self.assertEqual((g.name, g.aircraft_name), ("19th TS", "C-33"))
        self.assertEqual([g.get(n) for n in ("morale", "experience", "altitude", "range", "train")],
                         [50, 47, 6000, 12, 40])
        self.assertEqual((g.planes, g.pilot_count, g.leader_id), (1, 2, 27701))
        pilots = {p.id: p for p in self.pilots[4205]}
        self.assertEqual(sorted(pilots), [5041, 18570])
        self.assertEqual((pilots[5041].name, pilots[5041].get("experience"), skills(pilots[5041])),
                         ("Dionne E.", 48, SKILLS_5041))
        self.assertEqual((pilots[18570].name, pilots[18570].get("experience"), skills(pilots[18570])),
                         ("Burke J.", 46, SKILLS_18570))
        self.assertEqual((pilots[5041].age, pilots[5041].group_id), (37, 4205))
        leader = airgroups.get_leader(self.sf, g.leader_id)
        self.assertEqual(leader.name, "Dionne E.")
        self.assertEqual([leader.get(f.name) for f in airgroups.LEADER_FIELDS], [49, 41, 15, 57, 42, 59, 36])
        self.assertEqual(leader.rank_code, 37)

    def test_patrol_levels(self):
        # 19th TS trains 40%; the naval search groups patrol 50%; the Dutch fighters fly 30% CAP.
        g = self.groups
        self.assertEqual([g[4205].get(n) for n in ("cap", "lrcap", "asw", "search", "train", "rest")],
                         [0, 0, 0, 0, 40, 0])
        self.assertEqual(g[2946].get("search"), 50)
        self.assertEqual((g[2910].get("cap"), g[2910].get("train")), (30, 40))

    def test_search_arc_in_degrees(self):
        g = self.groups[2946]
        self.assertEqual((g.get("arc_start"), g.get("arc_end")), (0, 0))
        g.set_many({"arc_start": 90, "arc_end": 180})
        # The game stored 090-180 as 9 and 18.
        self.assertEqual((g._data[g._offset + 630], g._data[g._offset + 631]), (9, 18))
        self.assertEqual((g.get("arc_start"), g.get("arc_end")), (90, 180))
        for bad in (95, 360, -10):
            with self.assertRaises(ValueError, msg=bad):
                g.set("arc_start", bad)
        self.assertEqual(g.get("arc_start"), 90)

    def test_group_edit_roundtrip(self):
        g = self.groups[4205]
        g.set_many({"morale": 80, "altitude": 20000, "range": 3})
        other = self.roundtrip()
        # altitude 6000 -> 20000 changes both bytes of the u16.
        self.assertEqual(self.changed(other, 0x14, airgroups.GROUP_RECORD_SIZE, 4205), {184, 212, 213, 304})
        h = {x.id: x for x in airgroups.list_airgroups(other)}[4205]
        self.assertEqual([h.get(n) for n in ("morale", "altitude", "range")], [80, 20000, 3])

    def test_pilot_edit_roundtrip(self):
        pilot = self.pilots[4205][0]
        self.assertEqual(pilot.id, 5041)
        pilot.set_many({"experience": 60, "skill_air": 70})
        other = self.roundtrip()
        # The game shows the second skill copy (78); the first (65) is kept in step.
        self.assertEqual(self.changed(other, 0x16, airgroups.PILOT_RECORD_SIZE, 5041), {44, 65, 78})
        p = {x.id: x for x in airgroups.pilots_by_group(other)[4205]}[5041]
        self.assertEqual((p.get("experience"), p.get("skill_air")), (60, 70))

    def test_bulk_edit_modes(self):
        pilots = self.pilots[4205]
        self.assertEqual(airgroups.bulk_edit_pilots(pilots, ["experience"], "set", 70), 2)
        self.assertEqual([p.get("experience") for p in pilots], [70, 70])
        # Raise never lowers: 5041 and 18570 are both at 70 now, so nothing changes at 50.
        self.assertEqual(airgroups.bulk_edit_pilots(pilots, ["experience"], "raise", 50), 0)
        pilots[0].set("experience", 40)
        self.assertEqual(airgroups.bulk_edit_pilots(pilots, ["experience"], "raise", 50), 1)
        self.assertEqual([p.get("experience") for p in pilots], [50, 70])
        self.assertEqual(airgroups.bulk_edit_pilots(pilots, ["experience"], "add", 30), 2)
        self.assertEqual([p.get("experience") for p in pilots], [80, 99])
        self.assertEqual(airgroups.bulk_edit_pilots(pilots, ["experience"], "add", -99), 2)
        self.assertEqual([p.get("experience") for p in pilots], [0, 0])
        # Only pilots whose value changes are counted.
        self.assertEqual(airgroups.bulk_edit_pilots(pilots, ["experience"], "add", -5), 0)
        self.assertEqual(airgroups.bulk_edit_pilots(pilots, ["experience"], "set", 0), 0)

    def test_bulk_edit_all_skills_writes_both_copies(self):
        pilots = self.pilots[4205]
        self.assertEqual(airgroups.bulk_edit_pilots(pilots, airgroups.SKILL_FIELDS, "set", 99), 2)
        other = self.roundtrip()
        for pilot in pilots:
            self.assertEqual(skills(pilot), [99] * 12)
        pilot = {x.id: x for x in airgroups.pilots_by_group(other)[4205]}[5041]
        self.assertEqual(skills(pilot), [99] * 12)
        before = bytes(SaveFile.load(SAVE_015)[0x16].data)
        size = airgroups.PILOT_RECORD_SIZE
        for pid, original in ((5041, SKILLS_5041), (18570, SKILLS_18570)):
            first = bytes(other[0x16].data[pid * size + 65:pid * size + 77])
            second = bytes(other[0x16].data[pid * size + 78:pid * size + 90])
            self.assertEqual(first, bytes([99] * 12))
            self.assertEqual(second, bytes([99] * 12))
            self.assertEqual(before[pid * size + 78:pid * size + 90], bytes(original))
        after = bytes(other[0x16].data)
        changed = {i % size for i in range(len(after)) if after[i] != before[i]}
        self.assertEqual(changed, set(range(65, 77)) | set(range(78, 90)))

    def test_pilot_fatigue_field(self):
        # Soryu-3: 40 Kurihara R. has fatigue 9, 43 Kojima U. (not active) has 11.
        by_id = {p.id: p for p in self.pilots[492]}
        size = airgroups.PILOT_RECORD_SIZE
        raw = self.sf[0x16].data
        self.assertEqual(raw[40 * size + 45], 9)
        self.assertEqual(by_id[40].get("fatigue"), 9)
        self.assertEqual(by_id[43].get("fatigue"), 11)
        self.assertNotIn("fatigue", airgroups.SKILL_FIELDS)
        by_id[40].set("fatigue", 4)
        other = self.roundtrip()
        # Single copy: only byte 45 changes, no skill mirror.
        self.assertEqual(self.changed(other, 0x16, size, 40), {45})
        self.assertEqual({x.id: x for x in airgroups.pilots_by_group(other)[492]}[40].get("fatigue"), 4)
        for bad in (100, -1):
            with self.assertRaises(ValueError, msg=bad):
                by_id[40].set("fatigue", bad)
        self.assertEqual(by_id[40].get("fatigue"), 4)

    def test_bulk_fatigue_modes(self):
        by_id = {p.id: p for p in self.pilots[492]}
        pilots = [by_id[17], by_id[40], by_id[43]]  # fatigue 3, 9, 11
        values = lambda: [p.get("fatigue") for p in pilots]
        # Lower never raises.
        self.assertEqual(airgroups.bulk_edit_fatigue(pilots, "lower", 5), 2)
        self.assertEqual(values(), [3, 5, 5])
        self.assertEqual(airgroups.bulk_edit_fatigue(pilots, "lower", 99), 0)
        self.assertEqual(values(), [3, 5, 5])
        # Subtract floors at 0.
        self.assertEqual(airgroups.bulk_edit_fatigue(pilots, "subtract", 4), 3)
        self.assertEqual(values(), [0, 1, 1])
        self.assertEqual(airgroups.bulk_edit_fatigue(pilots, "subtract", 0), 0)
        self.assertEqual(airgroups.bulk_edit_fatigue(pilots, "set", 20), 3)
        self.assertEqual(values(), [20, 20, 20])
        self.assertEqual(airgroups.bulk_edit_fatigue(pilots, "set", 20), 0)
        self.assertEqual(airgroups.bulk_edit_fatigue(pilots, "set", 0), 3)

    def test_bulk_fatigue_invalid_leaves_data_unchanged(self):
        pilots = self.pilots[492]
        before = bytes(self.sf[0x16].data)
        for mode, amount in [("bogus", 5), ("raise", 5), ("add", 5), ("set", 100), ("set", -1), ("lower", 100),
                             ("subtract", -1), ("set", True), ("set", "5"), ("set", 5.0)]:
            with self.assertRaises(ValueError, msg=f"{mode} {amount!r}"):
                airgroups.bulk_edit_fatigue(pilots, mode, amount)
        self.assertEqual(bytes(self.sf[0x16].data), before)

    def test_bulk_edit_leaves_fatigue_alone(self):
        pilots = self.pilots[492]
        fatigue = [p.get("fatigue") for p in pilots]
        airgroups.bulk_edit_pilots(pilots, airgroups.SKILL_FIELDS + ["experience"], "set", 77)
        self.assertEqual([p.get("fatigue") for p in pilots], fatigue)
        with self.assertRaises(ValueError):
            airgroups.bulk_edit_pilots(pilots, ["fatigue"], "bogus", 5)

    def test_bulk_fatigue_roundtrip(self):
        pilots = self.pilots[492]
        airgroups.bulk_edit_fatigue(pilots, "lower", 2)
        other = self.roundtrip()
        got = {p.id: p.get("fatigue") for p in airgroups.pilots_by_group(other)[492]}
        self.assertEqual(max(got.values()), 2)
        self.assertEqual(got[40], 2)
        self.assertEqual(got[1], 0)

    def test_bulk_edit_invalid_leaves_data_unchanged(self):
        pilots = self.pilots[4205]
        before = bytes(self.sf[0x16].data)
        cases = [("bogus", 5), ("set", 100), ("set", -1), ("raise", 100), ("add", 100), ("add", -100),
                 ("set", True), ("set", "5"), ("set", 5.0)]
        for mode, amount in cases:
            with self.assertRaises(ValueError, msg=f"{mode} {amount!r}"):
                airgroups.bulk_edit_pilots(pilots, ["experience"], mode, amount)
        with self.assertRaises(ValueError):
            airgroups.bulk_edit_pilots(pilots, ["experience", "nope"], "set", 5)
        self.assertEqual(bytes(self.sf[0x16].data), before)

    def test_leader_edit_roundtrip(self):
        leader = airgroups.get_leader(self.sf, 27701)
        leader.set("leadership", 99)
        leader.set("aggression", 1)
        other = self.roundtrip()
        self.assertEqual(self.changed(other, 0x15, airgroups.LEADER_RECORD_SIZE, 27701), {26, 32})

    def test_other_sections_untouched(self):
        pristine = SaveFile.load(SAVE_015)
        self.groups[4205].set("morale", 1)
        other = self.roundtrip()
        for sec in pristine.sections:
            if sec.sid != 0x14:
                self.assertEqual(bytes(sec.data), bytes(other[sec.sid].data), hex(sec.sid))

    def test_validation_failures_leave_bytes_unchanged(self):
        sections = (0x14, 0x15, 0x16)
        before = [bytes(self.sf[s].data) for s in sections]
        g = self.groups[4205]
        pilot = self.pilots[4205][0]
        leader = airgroups.get_leader(self.sf, 27701)
        cases = [
            (g, {"morale": 100}), (g, {"morale": 5, "range": -1}), (g, {"altitude": 50001}),
            (g, {"train": 101}), (g, {"morale": True}), (g, {"morale": "5"}), (g, {"nope": 1}),
            (pilot, {"experience": 100}), (pilot, {"experience": 5, "skill_defn": 100}), (pilot, {"skill_air": -1}),
            (pilot, {"skill_air2": 1}), (leader, {"leadership": 100}), (leader, {"air": 5, "land": 100}),
        ]
        for record, values in cases:
            with self.assertRaises(ValueError, msg=str(values)):
                record.set_many(values)
        self.assertEqual([bytes(self.sf[s].data) for s in sections], before)

    def test_get_leader_bounds(self):
        for bad in (0, -1, 50000, 70000):
            self.assertIsNone(airgroups.get_leader(self.sf, bad))

    def test_move_changes_location_and_base(self):
        before = {sec.sid: bytes(sec.data) for sec in self.sf.sections}
        g = self.groups[3626]
        self.assertEqual((g.location_id, g.location_name, g.side, g.can_move), (584, "Pearl Harbor", "Allied", True))
        g.move_to(581)
        for k, data in before.items():
            if k != airgroups.GROUP_SECTION:
                self.assertEqual(bytes(self.sf[k].data), data)
        # Pearl Harbor 584 -> Midway 581: the low bytes of location and base change.
        self.assertEqual(self.changed(self.sf, airgroups.GROUP_SECTION, airgroups.GROUP_RECORD_SIZE, 3626), {40, 42})
        reloaded = {x.id: x for x in airgroups.list_airgroups(self.roundtrip())}[3626]
        self.assertEqual((reloaded.location_id, reloaded.location_name), (581, "Midway Island"))
        self.assertEqual(reloaded._i16(airgroups.BASE_OFFSET), 581)
        g.move_to(1091)  # a type 5 town
        self.assertEqual(g.location_name, "Chungking")

    def test_side_comes_from_the_group_record(self):
        # Groups aboard ships and groups not yet arrived have a side too.
        sides = {gid: self.groups[gid].side for gid in (3626, 482, 1694, 144, 2)}
        self.assertEqual(sides, {3626: "Allied", 482: "Japanese", 1694: "Allied", 144: "Japanese", 2: "Japanese"})
        placed = [g for g in self.groups.values() if g.can_move]
        self.assertEqual(len(placed), 512)
        for g in placed:
            self.assertEqual(g.side, bases.SIDES[bases.place_side_id(self.sf, g.location_id)], g.id)

    def test_move_keeps_a_detachment_base(self):
        det = self.groups[7]  # Chitose Ku S-1 Det: at Roi-Namur 490, base 486
        self.assertEqual((det.location_id, det._i16(airgroups.BASE_OFFSET)), (490, 486))
        dest = next(p.id for p in bases.list_places(self.sf) if p.side_id == 0 and p.id not in (490, 486))
        det.move_to(dest)
        self.assertEqual(self.changed(self.sf, airgroups.GROUP_SECTION, airgroups.GROUP_RECORD_SIZE, 7) - {40, 41},
                         set())
        self.assertEqual((det.location_id, det._i16(airgroups.BASE_OFFSET)), (dest, 486))

    def test_move_to_current_location_is_noop(self):
        before = bytes(self.sf[airgroups.GROUP_SECTION].data)
        self.groups[3626].move_to(584)
        self.assertEqual(bytes(self.sf[airgroups.GROUP_SECTION].data), before)

    def test_ship_borne_and_not_arrived_groups_cannot_move(self):
        ship = self.groups[144]
        self.assertEqual((ship.location_id, ship.location_name, ship.move_blocker),
                         (19441, "Teihoku Maru", "aboard a ship"))
        self.assertEqual((self.groups[482].location_name, self.groups[1694].location_name), ("Akagi", "Lexington"))
        arriving = self.groups[2]
        self.assertEqual((arriving.location_id, arriving.location_name, arriving.move_blocker), (0, "", "not arrived"))
        before = bytes(self.sf[airgroups.GROUP_SECTION].data)
        for g in (ship, arriving):
            with self.assertRaises(ValueError):
                g.move_to(584)
        self.assertEqual(bytes(self.sf[airgroups.GROUP_SECTION].data), before)

    def test_move_failures_leave_bytes_unchanged(self):
        before = bytes(self.sf[airgroups.GROUP_SECTION].data)
        japanese = next(p.id for p in bases.list_places(self.sf) if p.side_id == 0)
        for dest in (japanese, 5560, 0, -1, 18000, True, "581"):
            with self.assertRaises(ValueError, msg=str(dest)):
                self.groups[3626].move_to(dest)
        self.assertEqual(bytes(self.sf[airgroups.GROUP_SECTION].data), before)

    def test_aircraft_side(self):
        by_id = {a.id: a for a in aircraft.list_aircraft(self.sf)}
        self.assertEqual([by_id[i].side_id for i in (341, 342, 603)], [1, 1, 0])

    def assert_only_offsets(self, offsets, change):
        before = SaveFile.load(SAVE_015)
        change(self.groups[4020])
        for loaded in (self.sf, self.roundtrip()):
            for section in (s.sid for s in before.sections):
                old, new = bytes(before[section].data), bytes(loaded[section].data)
                self.assertEqual(len(old), len(new), section)
                diff = {i for i in range(len(old)) if old[i] != new[i]}
                if section == airgroups.GROUP_SECTION:
                    base = 4020 * airgroups.GROUP_RECORD_SIZE
                    self.assertEqual(diff, {base + o for o in offsets})
                else:
                    self.assertFalse(diff, section)

    def test_set_aircraft_changes_only_type(self):
        g = self.groups[4020]
        self.assertEqual((g.aircraft_id, g.upgrade_id, g.upgrade_name), (341, 342, "P-40E Warhawk"))
        self.assert_only_offsets((30, 31), lambda g: g.set_aircraft(155))
        self.assertEqual((g.aircraft_id, g.aircraft_name, g._i16(308), g._i16(574)),
                         (155, "P-40E Warhawk", 342, 342))

    def test_set_upgrade_changes_only_both_copies(self):
        g = self.groups[4020]
        self.assert_only_offsets((308, 309, 574, 575), lambda g: g.set_upgrade(155))
        self.assertEqual((g.aircraft_id, g.upgrade_id, g._i16(574)), (341, 155, 155))

    def test_set_aircraft_failures_leave_bytes_unchanged(self):
        before = [bytes(self.sf[k].data) for k in (airgroups.GROUP_SECTION, aircraft.AIRCRAFT_SECTION)]
        cases = [(4020, 603), (self.japanese_group(), 342), (4020, 0), (4020, -1), (4020, 1000),
                 (4020, 99999), (4020, 1), (4020, True), (4020, "342")]
        for group, aircraft_id in cases:
            with self.assertRaises(ValueError, msg=repr((group, aircraft_id))):
                self.groups[group].set_aircraft(aircraft_id)
            with self.assertRaises(ValueError, msg=repr((group, aircraft_id))):
                self.groups[group].set_upgrade(aircraft_id)
        self.assertEqual(before, [bytes(self.sf[k].data) for k in (airgroups.GROUP_SECTION,
                                                                    aircraft.AIRCRAFT_SECTION)])

    def test_plane_status_sums_to_total_for_arrived_groups(self):
        arrived = [g for g in self.groups.values() if g.arrived]
        self.assertGreater(len(arrived), 1000)
        for g in arrived:
            self.assertEqual(g.ready + g.maintenance + g.reserve + g.damaged, g.planes, g.id)
        g = self.groups[4020]
        self.assertEqual((g.ready, g.maintenance, g.damaged, g.reserve, g.planes), (11, 6, 3, 0, 20))
        self.assertFalse(self.groups[2].arrived)

    # Groups whose stored repair total (402) is off from their plane records in this save.
    OFF_REPAIR_TOTAL = {2700, 2913, 2937, 2941, 2993, 3076, 3102, 3184, 4017}

    def plane_records(self, sf, group_id):
        data = sf[airgroups.PLANE_SECTION].data
        size = airgroups.PLANE_RECORD_SIZE
        return {i: bytes(data[i * size:(i + 1) * size]) for i in range(len(data) // size)
                if int.from_bytes(data[i * size + 10:i * size + 12], "little", signed=True) == group_id}

    def status_counts(self, sf, group_id):
        c = [0, 0, 0, 0]
        for rec in self.plane_records(sf, group_id).values():
            for k, status in enumerate((6, 4, 1, 2)):
                c[k] += rec[160] == status
        return tuple(c)

    def check_group_consistent(self, sf, g):
        """Assert the status counts and total match the plane records; return whether 402 does too."""
        records = self.plane_records(sf, g.id).values()
        self.assertEqual(self.status_counts(sf, g.id), (g.ready, g.maintenance, g.damaged, g.reserve), g.id)
        self.assertEqual(len(records), g.planes, g.id)
        return g._i16(airgroups.REPAIR_OFFSET) == sum(r[162] for r in records)

    def changed_groups(self, before, after):
        old, new = before[0x14].data, after[0x14].data
        size = airgroups.GROUP_RECORD_SIZE
        return {i // size: i % size for i in range(len(old)) if old[i] != new[i]}

    def test_plane_records_match_group_counts_in_the_save(self):
        arrived = [g for g in self.groups.values() if g.arrived]
        off = {g.id for g in arrived if not self.check_group_consistent(self.sf, g)}
        self.assertEqual(off, self.OFF_REPAIR_TOTAL)

    def test_set_plane_status_rewrites_only_changed_records(self):
        g = self.groups[4020]
        self.assertTrue(self.check_group_consistent(self.sf, g))
        before = SaveFile.load(SAVE_015)
        old = self.plane_records(before, 4020)
        g.set_plane_status(ready=8, maintenance=5, damaged=5, reserve=2)
        for loaded in (self.sf, self.roundtrip()):
            h = {x.id: x for x in airgroups.list_airgroups(loaded)}[4020]
            self.assertEqual((h.ready, h.maintenance, h.damaged, h.reserve, h.planes), (8, 5, 5, 2, 20))
            self.assertTrue(self.check_group_consistent(loaded, h))
            new = self.plane_records(loaded, 4020)
            self.assertEqual(sorted(new), sorted(old))
            changed = [i for i in old if old[i] != new[i]]
            # 3 ready + 1 maintenance planes become 2 damaged + 2 reserve.
            self.assertEqual(len(changed), 4)
            for i in old:
                if i not in changed:
                    continue
                self.assertNotEqual(old[i][160], new[i][160])
                self.assertFalse({k for k in range(len(old[i])) if old[i][k] != new[i][k]} - {160, 161, 162})
                self.assertEqual(tuple(new[i][161:163]), {1: (1, 1), 2: (0, 0)}[new[i][160]])
            # Only this group's record and the plane section differ elsewhere.
            for sec in before.sections:
                if sec.sid not in (airgroups.GROUP_SECTION, airgroups.PLANE_SECTION):
                    self.assertEqual(bytes(sec.data), bytes(loaded[sec.sid].data), sec.sid)
            self.assertEqual(set(self.changed_groups(before, loaded)), {4020})

    def test_set_plane_status_keeps_unchanged_statuses(self):
        g = self.groups[4020]
        old = self.plane_records(self.sf, 4020)
        g.set_plane_status(ready=9, maintenance=4, damaged=7, reserve=0)
        new = self.plane_records(self.sf, 4020)
        # 2 ready and 2 maintenance planes become damaged; nothing else moves.
        self.assertEqual(len([i for i in old if old[i] != new[i]]), 4)
        self.assertTrue(self.check_group_consistent(self.sf, g))
        self.assertEqual(g._i16(airgroups.REPAIR_OFFSET), sum(r[162] for r in new.values()))

    def test_set_plane_status_to_same_split_writes_nothing(self):
        before = {s.sid: bytes(s.data) for s in self.sf.sections}
        g = self.groups[4020]
        g.set_plane_status(ready=g.ready, maintenance=g.maintenance, damaged=g.damaged, reserve=g.reserve)
        self.assertEqual({s.sid: bytes(s.data) for s in self.sf.sections}, before)

    def test_repair_all_moves_maintenance_and_damaged_to_ready(self):
        g = self.groups[4020]
        old = self.plane_records(self.sf, 4020)
        g.repair_all()
        self.assertEqual((g.ready, g.maintenance, g.damaged, g.reserve, g.planes), (20, 0, 0, 0, 20))
        new = self.plane_records(self.sf, 4020)
        self.assertEqual(len([i for i in old if old[i] != new[i]]), 9)
        self.assertTrue(all(r[160] == 6 and r[161] == 0 and r[162] == 0 for r in new.values()))
        self.assertEqual(g._i16(airgroups.REPAIR_OFFSET), 0)
        self.assertTrue(self.check_group_consistent(self.roundtrip(), g))

    def test_repair_total_follows_the_change_for_an_off_group(self):
        # 3102's stored total is 0 but its records sum to 2; the stored total moves by the same amount.
        g = self.groups[3102]
        self.assertEqual((g._i16(airgroups.REPAIR_OFFSET), g.maintenance), (0, 1))
        g.repair_all()
        self.assertEqual(g._i16(airgroups.REPAIR_OFFSET), 0)
        self.assertEqual(self.status_counts(self.sf, 3102), (13, 0, 0, 0))

    def test_plane_record_count_mismatch_leaves_bytes_unchanged(self):
        data = self.sf[airgroups.PLANE_SECTION].data
        pos = min(self.plane_records(self.sf, 4020)) * airgroups.PLANE_RECORD_SIZE
        data[pos + 10:pos + 12] = (0).to_bytes(2, "little")  # frees one of the group's 20 records
        sections = (airgroups.GROUP_SECTION, airgroups.PLANE_SECTION)
        before = [bytes(self.sf[k].data) for k in sections]
        for call in (lambda g: g.set_plane_status(8, 5, 5, 2), lambda g: g.repair_all()):
            with self.assertRaisesRegex(ValueError, "19 plane records"):
                call(self.groups[4020])
        self.assertEqual(before, [bytes(self.sf[k].data) for k in sections])

    def test_repair_all_keeps_reserve(self):
        g = self.groups[4020]
        g.set_plane_status(ready=8, maintenance=5, damaged=5, reserve=2)
        g.repair_all()
        self.assertEqual((g.ready, g.maintenance, g.damaged, g.reserve), (18, 0, 0, 2))

    def test_repair_all_without_damage_is_a_no_op(self):
        before = {s.sid: bytes(s.data) for s in self.sf.sections}
        g = self.groups[1]
        self.assertEqual((g.maintenance, g.damaged), (0, 0))
        g.repair_all()
        self.assertEqual({s.sid: bytes(s.data) for s in self.sf.sections}, before)

    def test_plane_status_failures_leave_bytes_unchanged(self):
        sections = (airgroups.GROUP_SECTION, airgroups.PLANE_SECTION)
        before = [bytes(self.sf[k].data) for k in sections]
        cases = [(4020, (10, 6, 3, 0)), (4020, (11, 6, 3, 1)), (4020, (-1, 12, 9, 0)), (4020, (21, 0, 0, -1)),
                 (4020, (True, 6, 3, 0)), (4020, ("11", 6, 3, 0)), (4020, (11.0, 6, 3, 0)),
                 (2, (10, 0, 2, 0)), (2, (0, 0, 0, 0))]
        for group, args in cases:
            with self.assertRaises(ValueError, msg=repr((group, args))):
                self.groups[group].set_plane_status(*args)
        with self.assertRaisesRegex(ValueError, "add up to 20"):
            self.groups[4020].set_plane_status(1, 1, 1, 1)
        with self.assertRaisesRegex(ValueError, "has not arrived"):
            self.groups[2].set_plane_status(0, 0, 0, 0)
        with self.assertRaisesRegex(ValueError, "has not arrived"):
            self.groups[2].repair_all()
        self.assertEqual([bytes(self.sf[k].data) for k in sections], before)

    def chain(self, sf, g):
        """Plane record indexes from the group's head through each plane's next link."""
        data = sf[airgroups.PLANE_SECTION].data
        out, i = [], int.from_bytes(g._data[g._offset + 252:g._offset + 254], "little")
        while i:
            self.assertNotIn(i, out, "chain loops")
            out.append(i)
            i = int.from_bytes(data[i * 304 + 176:i * 304 + 178], "little")
        return out

    def check_chain(self, sf, g):
        self.assertEqual(sorted(self.chain(sf, g)), sorted(self.plane_records(sf, g.id)), g.id)
        self.assertEqual(len(self.chain(sf, g)), g.planes)

    def pilot_planes(self, sf):
        data = sf[airgroups.PILOT_SECTION].data
        return {p: int.from_bytes(data[p * 180 + 28:p * 180 + 30], "little") for p in range(len(data) // 180)
                if data[p * 180 + 28] or data[p * 180 + 29]}

    def other_sections_unchanged(self, before, after, allowed):
        for sec in before.sections:
            if sec.sid not in allowed:
                self.assertEqual(bytes(sec.data), bytes(after[sec.sid].data), sec.sid)

    def test_set_plane_total_raise_adds_ready_copies_in_never_used_slots(self):
        before = SaveFile.load(SAVE_015)
        old = self.plane_records(before, 4020)
        old_chain = self.chain(before, self.groups[4020])
        old_data = bytes(before[airgroups.PLANE_SECTION].data)
        last = max(i for i in range(len(old_data) // 304) if any(old_data[i * 304:(i + 1) * 304]))
        template = self.plane_records(before, 4020)[old_chain[2]]  # first ready plane in chain order
        self.assertEqual(template[160], 6)
        g = self.groups[4020]
        g.set_plane_total(25)
        for loaded in (self.sf, self.roundtrip()):
            h = {x.id: x for x in airgroups.list_airgroups(loaded)}[4020]
            self.assertEqual((h.planes, h.ready, h.maintenance, h.damaged, h.reserve), (25, 16, 6, 3, 0))
            self.assertTrue(self.check_group_consistent(loaded, h))
            self.check_chain(loaded, h)
            new = self.plane_records(loaded, 4020)
            added = sorted(set(new) - set(old))
            self.assertEqual(added, list(range(last + 1, last + 6)))
            self.assertEqual(self.chain(loaded, h), added[::-1] + old_chain)
            for i in old:
                self.assertEqual(new[i], old[i])
            for i in added:
                want = bytearray(template)
                want[4:6] = want[172:174] = want[180:182] = b"\0\0"
                want[176:178] = new[i][176:178]
                self.assertEqual(new[i], bytes(want))
            self.other_sections_unchanged(before, loaded, (airgroups.GROUP_SECTION, airgroups.PLANE_SECTION))
            self.assertEqual(set(self.changed_groups(before, loaded)), {4020})
            self.assertEqual(self.pilot_planes(loaded), self.pilot_planes(before))

    def test_set_plane_total_raise_without_ready_plane_copies_any_plane(self):
        g = self.groups[4020]
        data = self.sf[airgroups.PLANE_SECTION].data
        for i in self.chain(self.sf, g):
            data[i * 304 + 160] = 4
        g.set_plane_total(21)
        new = self.chain(self.sf, g)[0]
        self.assertEqual(data[new * 304 + 160], 6)
        self.assertEqual(int.from_bytes(data[new * 304:new * 304 + 2], "little"), g._i16(30))

    def test_set_plane_total_raise_with_empty_group_copies_model_elsewhere(self):
        empty = next(g for g in self.groups.values() if g.arrived and g.planes == 0 and g.get("max_size") > 0)
        empty.set_plane_total(2)
        self.check_chain(self.sf, empty)
        self.assertEqual(empty.ready, 2)
        data = self.sf[airgroups.PLANE_SECTION].data
        for i in self.chain(self.sf, empty):
            self.assertEqual(int.from_bytes(data[i * 304:i * 304 + 2], "little"), empty._i16(30))

    def test_set_plane_total_lower_removes_damaged_maintenance_reserve_then_ready(self):
        before = SaveFile.load(SAVE_015)
        old = self.plane_records(before, 4020)
        old_chain = self.chain(before, self.groups[4020])
        status = lambda i: old[i][160]
        expected = [i for s in (1, 4, 2, 6) for i in old_chain if status(i) == s]
        for total in (17, 10, 4):
            self.setUp()
            g = self.groups[4020]
            g.set_plane_total(total)
            gone = set(expected[:20 - total])
            for loaded in (self.sf, self.roundtrip()):
                h = {x.id: x for x in airgroups.list_airgroups(loaded)}[4020]
                self.assertEqual(h.planes, total)
                self.assertEqual(set(self.plane_records(loaded, 4020)), set(old) - gone)
                self.check_group_consistent(loaded, h)
                self.check_chain(loaded, h)
                self.assertEqual(self.chain(loaded, h), [i for i in old_chain if i not in gone])
                data = loaded[airgroups.PLANE_SECTION].data
                for i in gone:
                    self.assertFalse(any(data[i * 304:(i + 1) * 304]))
                self.assertEqual(g._i16(airgroups.REPAIR_OFFSET),
                                 sum(old[i][162] for i in old if i not in gone))
        # 17 removes only damaged planes; 10 removes all damaged and maintenance planes plus one ready one.
        self.setUp()
        self.groups[4020].set_plane_total(17)
        self.assertEqual(self.status_counts(self.sf, 4020), (11, 6, 0, 0))
        self.setUp()
        self.groups[4020].set_plane_total(10)
        self.assertEqual(self.status_counts(self.sf, 4020), (10, 0, 0, 0))

    def test_set_plane_total_to_zero_clears_pilot_assignments_and_peer_links(self):
        before = SaveFile.load(SAVE_015)
        records = set(self.plane_records(before, 4020))
        assigned = {p: i for p, i in self.pilot_planes(before).items() if i in records}
        self.assertEqual(assigned, {18110: 13717, 18122: 124})
        self.groups[4020].set_plane_total(0)
        loaded = self.roundtrip()
        h = {x.id: x for x in airgroups.list_airgroups(loaded)}[4020]
        self.assertEqual((h.planes, h.ready, h.maintenance, h.damaged, h.reserve), (0, 0, 0, 0, 0))
        self.assertEqual(self.chain(loaded, h), [])
        self.assertEqual(self.pilot_planes(loaded), {p: i for p, i in self.pilot_planes(before).items()
                                                     if p not in assigned})
        self.assertEqual(h._i16(airgroups.REPAIR_OFFSET), 0)
        # Only the pilots' plane links (28/29) differ in the pilot section.
        old, new = before[airgroups.PILOT_SECTION].data, loaded[airgroups.PILOT_SECTION].data
        self.assertEqual({i % 180 for i in range(len(old)) if old[i] != new[i]}, {28, 29})
        data = loaded[airgroups.PLANE_SECTION].data
        self.assertFalse(any(any(data[i * 304:(i + 1) * 304]) for i in records))
        self.other_sections_unchanged(before, loaded, (airgroups.GROUP_SECTION, airgroups.PLANE_SECTION,
                                                       airgroups.PILOT_SECTION))

    def test_set_plane_total_peer_link_to_removed_plane_is_cleared(self):
        g = self.groups[4020]
        data = self.sf[airgroups.PLANE_SECTION].data
        self.assertEqual(int.from_bytes(data[13715 * 304 + 172:13715 * 304 + 174], "little"), 13709)
        g.set_plane_total(5)  # removes every damaged and maintenance plane, then 6 of the 11 ready ones
        removed = set(self.plane_records(SaveFile.load(SAVE_015), 4020)) - set(self.plane_records(self.sf, 4020))
        for i in self.plane_records(self.sf, 4020):
            self.assertNotIn(int.from_bytes(data[i * 304 + 172:i * 304 + 174], "little"), removed)

    def test_set_plane_total_over_max_size_group(self):
        g = self.groups[3]
        self.assertGreater(g.planes, g.get("max_size"))
        planes = g.planes
        with self.assertRaisesRegex(ValueError, "maximum size"):
            g.set_plane_total(planes + 1)
        before = {s.sid: bytes(s.data) for s in self.sf.sections}
        g.set_plane_total(planes)  # unchanged total is a no-op even above the maximum
        self.assertEqual({s.sid: bytes(s.data) for s in self.sf.sections}, before)
        g.set_plane_total(planes - 1)
        self.assertEqual(g.planes, planes - 1)
        self.check_chain(self.sf, g)
        self.assertTrue(self.check_group_consistent(self.sf, g) or g.id in self.OFF_REPAIR_TOTAL)

    def test_set_plane_total_failures_leave_bytes_unchanged(self):
        sections = (airgroups.GROUP_SECTION, airgroups.PLANE_SECTION, airgroups.PILOT_SECTION)
        before = [bytes(self.sf[k].data) for k in sections]
        for group, total in [(4020, 26), (4020, -1), (4020, True), (4020, "5"), (4020, 5.0), (4020, 300),
                             (2, 1), (2, 0), (3, 7)]:
            with self.assertRaises(ValueError, msg=repr((group, total))):
                self.groups[group].set_plane_total(total)
        with self.assertRaisesRegex(ValueError, "has not arrived"):
            self.groups[2].set_plane_total(0)
        data = self.sf[airgroups.PLANE_SECTION].data
        # Broken chains: a link that loops, then a record that no longer belongs to the group.
        head = self.chain(self.sf, self.groups[4020])
        data[head[3] * 304 + 176:head[3] * 304 + 178] = head[0].to_bytes(2, "little")
        before = [bytes(self.sf[k].data) for k in sections]
        for total in (5, 22):
            with self.assertRaisesRegex(ValueError, "chain"):
                self.groups[4020].set_plane_total(total)
        self.assertEqual([bytes(self.sf[k].data) for k in sections], before)
        data[head[3] * 304 + 176:head[3] * 304 + 178] = head[5].to_bytes(2, "little")  # skips head[4]
        before = [bytes(self.sf[k].data) for k in sections]
        with self.assertRaisesRegex(ValueError, "chain"):
            self.groups[4020].set_plane_total(5)
        # Record count mismatch.
        data[head[1] * 304 + 10:head[1] * 304 + 12] = b"\0\0"
        before = [bytes(self.sf[k].data) for k in sections]
        with self.assertRaisesRegex(ValueError, "19 plane records"):
            self.groups[4020].set_plane_total(5)
        self.assertEqual([bytes(self.sf[k].data) for k in sections], before)

    def test_set_plane_total_same_total_writes_nothing(self):
        before = {s.sid: bytes(s.data) for s in self.sf.sections}
        self.groups[4020].set_plane_total(20)
        self.assertEqual({s.sid: bytes(s.data) for s in self.sf.sections}, before)

    def test_set_plane_total_no_model_to_copy_is_refused(self):
        g = next(x for x in self.groups.values() if x.arrived and x.planes == 0 and x.get("max_size") > 0)
        self.sf[airgroups.GROUP_SECTION].data[g._offset + 30:g._offset + 32] = (0).to_bytes(2, "little")
        before = bytes(self.sf[airgroups.PLANE_SECTION].data)
        with self.assertRaisesRegex(ValueError, "no plane of this model"):
            g.set_plane_total(1)
        self.assertEqual(before, bytes(self.sf[airgroups.PLANE_SECTION].data))

    def japanese_group(self):
        return next(g.id for g in self.groups.values() if g.side == "Japanese")

    # ---- individual planes (group 4020 has maintenance and damaged planes, group 3 only ready and reserve) ----

    def all_bytes(self):
        return {s.sid: bytes(s.data) for s in self.sf.sections}

    def test_plane_list_order_and_fields(self):
        g = self.groups[4020]
        planes = g.plane_list()
        self.assertEqual(len(planes), 20)
        raw = self.sf[airgroups.PLANE_SECTION].data
        for p in planes:
            pos = p.id * airgroups.PLANE_RECORD_SIZE
            self.assertEqual((p.status, p.damage, p.delay, p.fatigue), (raw[pos + 160], raw[pos + 161], raw[pos + 162], raw[pos + 185]))
        needing = [p for p in planes if p.status in (4, 1)]
        self.assertEqual(planes[:len(needing)], needing)
        self.assertEqual(len(needing), 9)
        delays = [p.delay for p in needing]
        self.assertEqual(delays, sorted(delays, reverse=True))
        chain = g._plane_chain(raw, len(raw) // airgroups.PLANE_RECORD_SIZE)
        self.assertEqual([p.id for p in planes[len(needing):]], [i for i in reversed(chain) if i not in {p.id for p in needing}])
        self.assertEqual([p.status_label for p in planes[:2]], ["Damaged", "Maintenance"])
        self.assertEqual(planes[-1].status_label, "Ready")

    def test_plane_list_of_ready_only_group_and_status_labels(self):
        planes = self.groups[3].plane_list()
        self.assertEqual(sorted(p.status_label for p in planes), ["Ready"] * 4 + ["Reserve"] * 2)
        self.assertEqual(self.groups[3].avg_repair_time, 0)
        self.sf[airgroups.PLANE_SECTION].data[planes[0].id * 304 + 160] = 9
        self.sf[airgroups.PLANE_SECTION].data[planes[1].id * 304 + 160] = 77
        labels = [p.status_label for p in self.groups[3].plane_list()]
        self.assertIn("Flying", labels)
        self.assertIn("Status 77", labels)

    def test_plane_list_refuses_a_group_that_has_not_arrived_or_a_broken_chain(self):
        with self.assertRaisesRegex(ValueError, "has not arrived"):
            self.groups[2].plane_list()
        g = self.groups[4020]
        struct_pos = g._offset + airgroups.GROUP_CHAIN_OFFSET
        g._data[struct_pos:struct_pos + 2] = (0).to_bytes(2, "little")
        with self.assertRaisesRegex(ValueError, "chain"):
            g.plane_list()

    def test_avg_repair_time_is_the_floored_average_over_needing_planes(self):
        self.assertEqual(self.groups[4020].avg_repair_time, 1)   # 14 // 9
        self.assertEqual(self.groups[3199].avg_repair_time, 2)   # 17 // 7
        self.assertEqual(self.groups[4205].avg_repair_time, 10)  # 10 // 1

    def test_edit_planes_sets_fields_and_moves_the_group_repair_time(self):
        g = self.groups[4020]
        first = g.plane_list()[0]
        self.assertEqual((first.status, first.delay), (airgroups.PLANE_DAMAGED, 3))
        g.edit_planes([first.id], damage=9, delay=7, fatigue=5)
        self.assertEqual((first.damage, first.delay, first.fatigue), (9, 7, 5))
        self.assertEqual(g._i16(airgroups.REPAIR_OFFSET), 14 + 4)
        g.edit_planes([first.id], delay=1)
        self.assertEqual(g._i16(airgroups.REPAIR_OFFSET), 12)
        self.assertEqual((first.damage, first.fatigue), (9, 5))
        back = self.roundtrip()
        again = {gr.id: gr for gr in airgroups.list_airgroups(back)}[4020]
        self.assertEqual([(p.id, p.damage, p.delay, p.fatigue) for p in again.plane_list() if p.id == first.id],
                         [(first.id, 9, 1, 5)])

    def test_edit_planes_validation_writes_nothing(self):
        g = self.groups[4020]
        planes = g.plane_list()
        ready = next(p for p in planes if p.status == airgroups.PLANE_READY)
        needing = planes[0]
        foreign = self.groups[3].plane_list()[0]
        before = self.all_bytes()
        cases = [([needing.id], dict(damage=100)), ([needing.id], dict(damage=-1)), ([needing.id], dict(fatigue=100)),
                 ([needing.id], dict(delay=256)), ([needing.id], dict(delay=-1)), ([needing.id], dict(damage="3")),
                 ([needing.id], dict(damage=True)), ([needing.id, foreign.id], dict(damage=1)),
                 ([needing.id, 0], dict(damage=1)), ([needing.id, ready.id], dict(delay=2, damage=1))]
        for ids, kwargs in cases:
            with self.assertRaises(ValueError, msg=repr((ids, kwargs))):
                g.edit_planes(ids, **kwargs)
        with self.assertRaisesRegex(ValueError, f"Plane {ready.id}"):
            g.edit_planes([ready.id], delay=1)
        self.assertEqual(self.all_bytes(), before)
        with self.assertRaisesRegex(ValueError, "has not arrived"):
            self.groups[2].edit_planes([], damage=1)

    def test_edit_planes_delay_zero_on_a_ready_plane_is_allowed(self):
        g = self.groups[4020]
        ready = next(p for p in g.plane_list() if p.status == airgroups.PLANE_READY)
        g.edit_planes([ready.id], delay=0, damage=4)
        self.assertEqual((ready.delay, ready.damage), (0, 4))
        self.assertEqual(g._i16(airgroups.REPAIR_OFFSET), 14)

    def test_bulk_plane_fatigue_modes(self):
        g = self.groups[4020]
        ids = [p.id for p in g.plane_list()]
        fatigue = lambda: {p.id: p.fatigue for p in g.plane_list()}
        old = fatigue()
        self.assertEqual(g.bulk_plane_fatigue(ids, "lower", 1), sum(v > 1 for v in old.values()))
        self.assertEqual(fatigue(), {i: min(v, 1) for i, v in old.items()})
        expected = sum(v >= 1 for v in fatigue().values())
        self.assertEqual(g.bulk_plane_fatigue(ids, "subtract", 1), expected)
        self.assertEqual(set(fatigue().values()), {0})
        self.assertEqual(g.bulk_plane_fatigue(ids[:3], "set", 40), 3)
        self.assertEqual(sorted(fatigue().values())[-3:], [40] * 3)
        self.assertEqual(g.bulk_plane_fatigue(ids[:3], "set", 40), 0)
        before = self.all_bytes()
        for args in ((ids, "raise", 1), (ids, "set", 100), (ids, "set", -1), (ids, "set", "3"), ([0], "set", 1)):
            with self.assertRaises(ValueError):
                g.bulk_plane_fatigue(*args)
        self.assertEqual(self.all_bytes(), before)

    def test_repair_planes_now_updates_counts_repair_time_and_records(self):
        g = self.groups[4020]
        planes = g.plane_list()
        picked = [p for p in planes if p.status in (4, 1)][:4] + [p for p in planes if p.status == 6][:2]
        counts = (g.ready, g.maintenance, g.damaged)
        removed = sum(p.delay for p in picked)
        n = g.repair_planes_now([p.id for p in picked])
        self.assertEqual(n, 4)
        self.assertEqual(g.ready, counts[0] + 4)
        self.assertEqual(g.maintenance + g.damaged, counts[1] + counts[2] - 4)
        self.assertEqual(g._i16(airgroups.REPAIR_OFFSET), 14 - removed)
        for p in picked:
            self.assertEqual((p.status, p.damage, p.delay), (6, 0, 0))
        self.assertTrue(self.check_group_consistent(self.roundtrip(), g))
        self.assertEqual(g.repair_planes_now([p.id for p in picked]), 0)

    def test_repair_planes_now_floors_a_stored_count_lower_than_the_records(self):
        # Real saves have groups whose stored counts disagree with their records; repair must not fail half way.
        g = self.groups[4020]
        needing = [p for p in g.plane_list() if p.status == airgroups.PLANE_MAINTENANCE]
        self.assertGreater(len(needing), 1)
        g._data[g._offset + airgroups.MAINTENANCE_OFFSET] = 1
        self.assertEqual(g.repair_planes_now([p.id for p in needing]), len(needing))
        self.assertEqual(g.maintenance, 0)
        for p in needing:
            self.assertEqual(p.status, airgroups.PLANE_READY)

    def test_repair_planes_now_everything_matches_repair_all(self):
        g = self.groups[4020]
        g.repair_planes_now([p.id for p in g.plane_list()])
        self.assertEqual((g.ready, g.maintenance, g.damaged, g.reserve), (20, 0, 0, 0))
        self.assertEqual(g._i16(airgroups.REPAIR_OFFSET), 0)
        self.assertEqual(g.avg_repair_time, 0)

    def test_clear_plane_damage_leaves_status_alone(self):
        g = self.groups[4020]
        planes = g.plane_list()
        ready = [p for p in planes if p.status == 6][:2]
        g.edit_planes([p.id for p in ready], damage=8)
        damaged = next(p for p in planes if p.status == 1)
        self.assertGreater(damaged.damage, 0)
        n = g.clear_plane_damage([p.id for p in ready] + [damaged.id])
        self.assertEqual(n, 2)
        self.assertEqual([(p.status, p.damage) for p in ready], [(6, 0), (6, 0)])
        self.assertGreater(damaged.damage, 0)
        self.assertEqual(damaged.status, 1)

    def test_flying_planes_are_never_changed_by_repair_or_the_counts(self):
        g = self.groups[4020]
        flier = next(p for p in g.plane_list() if p.status == 4)
        flier._data[flier._offset + 160] = airgroups.PLANE_FLYING
        before = bytes(g._data[g._offset:g._offset + airgroups.GROUP_RECORD_SIZE])
        record = bytes(flier._data[flier._offset:flier._offset + 304])
        self.assertEqual(g.repair_planes_now([flier.id]), 0)
        self.assertEqual(g.clear_plane_damage([flier.id]), 0)
        self.assertEqual(bytes(flier._data[flier._offset:flier._offset + 304]), record)
        self.assertEqual(bytes(g._data[g._offset:g._offset + airgroups.GROUP_RECORD_SIZE]), before)
        self.assertEqual(flier.status_label, "Flying")


class DateHelperTests(unittest.TestCase):
    def test_day_date_round_trip(self):
        for text, value in (("14 Dec 1943", 431214), ("1 Jan 1941", 410101), ("29 Feb 1944", 440229)):
            self.assertEqual(airgroups.parse_day_date(text), value)
            self.assertEqual(airgroups.format_day_date(value), text)

    def test_day_date_input_forms(self):
        self.assertEqual(airgroups.parse_day_date("14 dec 43"), 431214)
        self.assertEqual(airgroups.parse_day_date("  14 DEC 1943 "), 431214)
        for blank in ("", "  ", "-"):
            self.assertEqual(airgroups.parse_day_date(blank), 0)
        self.assertEqual(airgroups.format_day_date(0), "-")
        # The sentinel stored by many groups survives a display/parse round trip.
        self.assertEqual(airgroups.parse_day_date(airgroups.format_day_date(9999)), 9999)

    def test_day_date_errors(self):
        for bad in ("31 Feb 1943", "29 Feb 1943", "0 Jan 43", "32 Jan 43", "14 Foo 43", "14 December 43",
                    "14 Dec 2043", "14 Dec 1843", "14 Dec 143", "14 Dec", "Dec 14 1943", "x"):
            with self.assertRaises(ValueError, msg=bad):
                airgroups.parse_day_date(bad)

    def test_month_date(self):
        for text, value in (("Jul 1942", 4207), ("Jan 1944", 4401)):
            self.assertEqual(airgroups.parse_month_date(text), value)
            self.assertEqual(airgroups.format_month_date(value), text)
        self.assertEqual(airgroups.parse_month_date("jul 42"), 4207)
        self.assertEqual(airgroups.parse_month_date("-"), 0)
        self.assertEqual(airgroups.parse_month_date(""), 0)
        self.assertEqual(airgroups.format_month_date(0), "-")
        for bad in ("Foo 42", "Jul", "Jul 2042", "Jul 4", "42 Jul", "Jul 42 1"):
            with self.assertRaises(ValueError, msg=bad):
                airgroups.parse_month_date(bad)

    def test_valid_yymmdd(self):
        self.assertTrue(all(airgroups.valid_yymmdd(v) for v in (0, 431214, 440229, 9999)))
        self.assertFalse(any(airgroups.valid_yymmdd(v) for v in (430231, 431301, 431200, 1000000, 431232, 100)))


@unittest.skipUnless(os.path.exists(SAVE_015), "sample save missing")
class AirGroupScheduleTests(unittest.TestCase):
    def setUp(self):
        self.sf = SaveFile.load(SAVE_015)
        self.groups = {g.id: g for g in airgroups.list_airgroups(self.sf)}
        self.before = bytes(self.sf[airgroups.GROUP_SECTION].data)

    def diff(self, record_id):
        after = bytes(self.sf[airgroups.GROUP_SECTION].data)
        offsets = [i for i in range(len(after)) if after[i] != self.before[i]]
        self.assertTrue(all(i // airgroups.GROUP_RECORD_SIZE == record_id for i in offsets))
        return {i % airgroups.GROUP_RECORD_SIZE for i in offsets}

    def reload(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "out.pws")
            self.sf.save(path)
            other = SaveFile.load(path)
        return {g.id: g for g in airgroups.list_airgroups(other)}

    def test_reads(self):
        g = self.groups[1694]
        self.assertEqual(g.size_schedule(), [(4207, 36), (4401, 40), (4407, 42), (4501, 36), (0, 0)])
        self.assertEqual((g.formation, g.formation_label), (7, "Squadron"))
        self.assertEqual(g.get("max_size"), 27)
        self.assertEqual(self.groups[2587].size_schedule(), [(4410, 24)] + [(0, 0)] * 4)
        self.assertEqual(self.groups[4].get("withdraw"), 450701)
        self.assertEqual(self.groups[9].get("withdraw"), 440710)
        self.assertEqual(self.groups[9].get("return_date"), 450205)
        self.assertEqual(self.groups[4].get("return_date"), 9999)

    def test_related_groups(self):
        g = self.groups[7]
        self.assertEqual((g.parent_id, g.related_label(g.parent_id)), (6, "6 - Chitose Ku S-1"))
        g = self.groups[9]
        self.assertEqual((g.parent_id, g.related_label(0), g.return_as_id), (0, "-", 355))
        self.assertTrue(g.related_label(355).startswith("355 - K-701 Hikotai"))
        self.assertEqual(g.related_label(29999), "29999")

    def test_formation_labels(self):
        by_formation = {}
        for g in self.groups.values():
            by_formation.setdefault(g.formation, g.formation_label)
        self.assertEqual((by_formation[7], by_formation[8], by_formation[9]), ("Squadron", "Flight", "Section"))
        self.assertEqual(by_formation[3], "3")

    def test_set_fields_round_trip(self):
        g = self.groups[1694]
        g.set_many({"withdraw": 431214, "return_date": 440215, "max_size": 30})
        # Byte 246, the near-copy of max_size, is never written.
        self.assertTrue(self.diff(1694) <= {245, 392, 393, 394, 395, 396, 397, 398, 399})
        self.assertIn(245, self.diff(1694))
        other = self.reload()[1694]
        self.assertEqual((other.get("withdraw"), other.get("return_date"), other.get("max_size")),
                         (431214, 440215, 30))

    def test_max_size_writes_only_245(self):
        self.groups[1694].set("max_size", 40)
        self.assertEqual(self.diff(1694), {245})

    def test_clear_dates(self):
        g = self.groups[9]
        g.set_many({"withdraw": 0, "return_date": 0})
        self.assertEqual((g.get("withdraw"), g.get("return_date")), (0, 0))

    def test_bad_field_values_change_nothing(self):
        g = self.groups[1694]
        for values in ({"withdraw": 430231}, {"return_date": 431301}, {"withdraw": 431214, "return_date": 12},
                       {"max_size": 256}, {"max_size": -1}, {"max_size": True}, {"withdraw": True},
                       {"withdraw": 431214, "max_size": 256}, {"withdraw": "431214"}):
            with self.assertRaises(ValueError, msg=values):
                g.set_many(values)
            self.assertEqual(bytes(self.sf[airgroups.GROUP_SECTION].data), self.before, values)

    def test_set_size_schedule(self):
        g = self.groups[1694]
        new = [(4208, 30), (4301, 33), (0, 0), (0, 0), (0, 0)]
        g.set_size_schedule(new)
        self.assertTrue(self.diff(1694) <= set(range(446, 456)) | set(range(456, 461)))
        self.assertEqual(g.size_schedule(), new)
        self.assertEqual(self.reload()[1694].size_schedule(), new)

    def test_set_size_schedule_changes_only_changed_bytes(self):
        g = self.groups[1694]
        entries = g.size_schedule()
        entries[1] = (4401, 41)
        g.set_size_schedule(entries)
        self.assertEqual(self.diff(1694), {457})

    def test_schedule_keeps_given_order(self):
        g = self.groups[2587]
        entries = [(4501, 20), (4401, 22), (0, 0), (0, 0), (0, 0)]
        g.set_size_schedule(entries)
        self.assertEqual(g.size_schedule(), entries)

    def test_bad_schedules_change_nothing(self):
        g = self.groups[1694]
        ok = [(4207, 36), (4401, 40), (4407, 42), (4501, 36), (0, 0)]
        none4 = [(0, 0)] * 4
        cases = {
            "size without date": [(4207, 36), (0, 5)] + [(0, 0)] * 3,
            "size too big": [(4207, 256)] + none4,
            "bad month": [(4213, 20)] + none4,
            "month zero": [(4200, 20)] + none4,
            "year too big": [(10001, 20)] + none4,
            "bool": [(True, 20)] + none4,
            "too few": ok[:4],
            "too many": ok + [(0, 0)],
            "later bad": ok[:4] + [(4601, 300)],
        }
        for label, entries in cases.items():
            with self.assertRaises(ValueError, msg=label):
                g.set_size_schedule(entries)
            self.assertEqual(bytes(self.sf[airgroups.GROUP_SECTION].data), self.before, label)

    def test_every_stored_schedule_is_accepted_unchanged(self):
        # Includes gaps (58th Sentai 1059) and dated size-0 entries (VS-2 1696).
        before = bytes(self.sf[airgroups.GROUP_SECTION].data)
        for g in self.groups.values():
            g.set_size_schedule(g.size_schedule())
        self.assertEqual(bytes(self.sf[airgroups.GROUP_SECTION].data), before)
        self.assertEqual(self.groups[1059].size_schedule()[:2], [(0, 0), (4403, 27)])
        self.assertEqual(self.groups[1696].size_schedule()[:2], [(4201, 18), (4303, 0)])

    def test_schedule_gap_and_size_zero_are_written(self):
        g = self.groups[2587]
        entries = [(0, 0), (4501, 0), (0, 0), (4602, 12), (0, 0)]
        g.set_size_schedule(entries)
        self.assertEqual(g.size_schedule(), entries)

    def test_schedule_fully_used_and_empty(self):
        g = self.groups[1694]
        full = [(4207 + k, 10 + k) for k in range(5)]
        g.set_size_schedule(full)
        self.assertEqual(g.size_schedule(), full)
        g.set_size_schedule([(0, 0)] * 5)
        self.assertEqual(g.size_schedule(), [(0, 0)] * 5)


if __name__ == "__main__":
    unittest.main()
