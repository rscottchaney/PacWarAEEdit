import os
import struct
import tempfile
import unittest

from witpae import bases, mapview, shiprecords, taskforces, terrain
from witpae.container import SaveFile

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
SAVE_015 = os.path.join(DATA_DIR, "going2_411210.pws")
SHIPS, LOCS, TFS = 0x08, 0x13, 0x46
SHIP_SIZE, LOC_SIZE, TF_SIZE = 464, 1172, 556
BASE, TASK_FORCE, NEXT, PREV, COUNT, LAST, FLAG = 60, 62, 64, 66, 656, 818, 44
PEARL = 584
MINESWEEPERS, PATROL, YMS = 14409, 14416, 14417
SOUTHARD, DORSEY, LONG, ELLIOT, ZANE = 4315, 4324, 4326, 4342, 4319
LONE_SHIP = 3684  # only ship of Pearl Harbor Patrol
FAR_TF = 14001  # not at Pearl Harbor
DESTROYERS = 14402  # Alden, Edsall (damaged), John D. Edwards, Whipple; all at 345 of 385 fuel
DESTROYER_SHIPS = [3664, 3668, 3669, 3680]
EDSALL = 3668
MS_FLAG = (TFS, (MINESWEEPERS - 14000) * TF_SIZE + FLAG)


def u16(save, section, pos):
    return struct.unpack_from("<H", save[section].data, pos)[0]


def hex_map(*not_sea):
    """A pwhexe.dat image that is all sea except the given (x, y) hexes, which are land-only; an inland hex
    list entry (x, y, 'edge') is off the map."""
    data = bytearray(terrain.FILE_SIZE)
    for x, y in not_sea:
        data[(x * terrain.ROWS + y) * terrain.RECORD_SIZE + terrain.TERRAIN_OFFSET] = 2
    return terrain.HexMap(bytes(data))


def snapshot(save):
    return {s.sid: bytes(s.data) for s in save.sections}


def changes(save, before):
    """Set of (section, even offset) whose u16 differs from the snapshot."""
    out = set()
    for s in save.sections:
        old, new = before[s.sid], bytes(s.data)
        assert len(old) == len(new)
        if old != new:
            out |= {(s.sid, i & ~1) for i in range(len(old)) if old[i] != new[i]}
    return out


def ship_at(sid, off):
    return (SHIPS, sid * SHIP_SIZE + off)


def loc_at(lid, off):
    return (LOCS, lid * LOC_SIZE + off)


@unittest.skipUnless(os.path.exists(SAVE_015), "sample save missing")
class TaskForceTests(unittest.TestCase):
    def setUp(self):
        self.sf = SaveFile.load(SAVE_015)

    def g(self, where):
        return u16(self.sf, *where)

    def roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "out.pws")
            self.sf.save(path)
            return SaveFile.load(path)

    def assert_consistent(self, save):
        """Walk every TF and port: links, counts, last ship, membership, flagship."""
        for tf in taskforces.list_task_forces(save):
            ships = tf.ships  # raises on a broken chain
            self.assertIn(tf.flagship, ships, tf.id)
        for p in bases.list_places(save):
            taskforces.chain(save, p.id)
        # Every ship with a TF or base is in the chain it names.
        for i in range(20000):
            if not save[SHIPS].data[i * SHIP_SIZE]:
                continue
            owner = u16(save, SHIPS, i * SHIP_SIZE + TASK_FORCE) or u16(save, SHIPS, i * SHIP_SIZE + BASE)
            if owner:
                self.assertIn(i, taskforces.chain(save, owner), i)

    def assert_refused(self, ship, dest, pattern):
        before = snapshot(self.sf)
        with self.assertRaisesRegex(ValueError, pattern):
            taskforces.move_ship(self.sf, ship, dest)
        self.assertEqual(snapshot(self.sf), before)

    def test_anchors(self):
        tf = taskforces.TaskForce(self.sf, MINESWEEPERS)
        self.assertEqual(tf.name, "USN minesweepers")
        self.assertEqual(tf.ships, [SOUTHARD, DORSEY, LONG, ELLIOT])
        self.assertEqual(tf.flagship, ELLIOT)
        self.assertEqual(tf.hex, bases.place_hex(self.sf, PEARL))
        self.assertEqual(tf.side, "Allied")
        self.assertEqual(taskforces.TaskForce(self.sf, PATROL).name, "Pearl Harbor Patrol")
        self.assertEqual(taskforces.TaskForce(self.sf, PATROL).ships, [LONE_SHIP])

    def test_save_is_consistent(self):
        self.assert_consistent(self.sf)
        self.assertEqual(len(taskforces.list_task_forces(self.sf)), 236)

    def test_move_tf_to_port_like_game(self):
        old_last = self.g(loc_at(PEARL, LAST))
        pearl_count = self.g(loc_at(PEARL, COUNT))
        before = snapshot(self.sf)
        taskforces.move_ship(self.sf, ELLIOT, PEARL)
        self.assertEqual(self.g(ship_at(LONG, NEXT)), 0)
        self.assertEqual(self.g(ship_at(ELLIOT, PREV)), old_last)
        self.assertEqual(self.g(ship_at(old_last, NEXT)), ELLIOT)
        self.assertEqual(self.g(ship_at(ELLIOT, NEXT)), 0)
        self.assertEqual((self.g(ship_at(ELLIOT, BASE)), self.g(ship_at(ELLIOT, TASK_FORCE))), (PEARL, 0))
        self.assertEqual((self.g(loc_at(MINESWEEPERS, COUNT)), self.g(loc_at(MINESWEEPERS, LAST))), (3, LONG))
        self.assertEqual((self.g(loc_at(PEARL, COUNT)), self.g(loc_at(PEARL, LAST))), (pearl_count + 1, ELLIOT))
        self.assertEqual(self.g(MS_FLAG), LONG)
        self.assertEqual(changes(self.sf, before), {
            ship_at(LONG, NEXT), ship_at(ELLIOT, BASE), ship_at(ELLIOT, TASK_FORCE), ship_at(ELLIOT, PREV),
            ship_at(old_last, NEXT), loc_at(MINESWEEPERS, COUNT), loc_at(MINESWEEPERS, LAST),
            loc_at(PEARL, COUNT), loc_at(PEARL, LAST), MS_FLAG})
        self.assert_consistent(self.sf)
        other = self.roundtrip()
        self.assert_consistent(other)
        for sid in (SHIPS, LOCS, TFS):
            self.assertEqual(bytes(other[sid].data), bytes(self.sf[sid].data))
        self.assertEqual(taskforces.TaskForce(other, MINESWEEPERS).ships, [SOUTHARD, DORSEY, LONG])
        self.assertEqual(shiprecords.list_ship_records(other)[0].id, shiprecords.list_ship_records(self.sf)[0].id)

    def test_move_port_to_tf_like_game(self):
        self.assertEqual((self.g(ship_at(ZANE, BASE)), self.g(ship_at(ZANE, TASK_FORCE))), (PEARL, 0))
        prev, nxt = self.g(ship_at(ZANE, PREV)), self.g(ship_at(ZANE, NEXT))
        self.assertTrue(prev and nxt)
        pearl_count = self.g(loc_at(PEARL, COUNT))
        pearl_last = self.g(loc_at(PEARL, LAST))
        before = snapshot(self.sf)
        taskforces.move_ship(self.sf, ZANE, MINESWEEPERS)
        self.assertEqual(taskforces.TaskForce(self.sf, MINESWEEPERS).ships, [SOUTHARD, ZANE, DORSEY, LONG, ELLIOT])
        self.assertEqual((self.g(ship_at(ZANE, PREV)), self.g(ship_at(ZANE, NEXT))), (SOUTHARD, DORSEY))
        self.assertEqual((self.g(ship_at(prev, NEXT)), self.g(ship_at(nxt, PREV))), (nxt, prev))
        self.assertEqual((self.g(ship_at(ZANE, BASE)), self.g(ship_at(ZANE, TASK_FORCE))), (0, MINESWEEPERS))
        self.assertEqual((self.g(loc_at(PEARL, COUNT)), self.g(loc_at(MINESWEEPERS, COUNT))), (pearl_count - 1, 5))
        self.assertEqual(self.g(loc_at(PEARL, LAST)), pearl_last)
        self.assertEqual(self.g(loc_at(MINESWEEPERS, LAST)), ELLIOT)
        self.assertEqual(taskforces.TaskForce(self.sf, MINESWEEPERS).flagship, ELLIOT)
        self.assertEqual(changes(self.sf, before), {
            ship_at(prev, NEXT), ship_at(nxt, PREV), ship_at(ZANE, BASE), ship_at(ZANE, TASK_FORCE),
            ship_at(ZANE, NEXT), ship_at(ZANE, PREV), ship_at(SOUTHARD, NEXT), ship_at(DORSEY, PREV),
            loc_at(PEARL, COUNT), loc_at(MINESWEEPERS, COUNT)})
        self.assert_consistent(self.sf)
        self.assert_consistent(self.roundtrip())

    def test_move_last_of_port_chain_updates_last(self):
        last = taskforces.chain(self.sf, PEARL)[-1]
        self.assertEqual(self.g(loc_at(PEARL, LAST)), last)
        taskforces.move_ship(self.sf, last, MINESWEEPERS)
        self.assertNotEqual(self.g(loc_at(PEARL, LAST)), last)
        self.assertIn(last, taskforces.TaskForce(self.sf, MINESWEEPERS).ships)
        self.assert_consistent(self.sf)

    def test_move_tf_to_tf_same_hex(self):
        yms = taskforces.TaskForce(self.sf, YMS)
        ships, flagship = yms.ships, yms.flagship
        before = snapshot(self.sf)
        taskforces.move_ship(self.sf, SOUTHARD, YMS)  # head of its chain
        self.assertEqual(taskforces.TaskForce(self.sf, MINESWEEPERS).ships, [DORSEY, LONG, ELLIOT])
        self.assertEqual(taskforces.TaskForce(self.sf, YMS).ships, [s for s in ships if s < SOUTHARD] + [SOUTHARD] + [s for s in ships if s > SOUTHARD])
        self.assertEqual((self.g(ship_at(SOUTHARD, TASK_FORCE)), self.g(ship_at(SOUTHARD, BASE))), (YMS, 0))
        self.assertEqual(taskforces.TaskForce(self.sf, YMS).flagship, flagship)
        self.assertEqual(taskforces.TaskForce(self.sf, MINESWEEPERS).flagship, ELLIOT)
        self.assertEqual(changes(self.sf, before) & {(TFS, o) for o in range(len(before[TFS]))}, set())
        self.assert_consistent(self.sf)
        # Moving the flagship out makes the new last ship the flagship.
        taskforces.move_ship(self.sf, ELLIOT, YMS)
        self.assertEqual(taskforces.TaskForce(self.sf, MINESWEEPERS).flagship, LONG)
        self.assertEqual(taskforces.TaskForce(self.sf, YMS).flagship, flagship)
        self.assert_consistent(self.sf)
        self.assert_consistent(self.roundtrip())

    def test_move_into_one_ship_tf(self):
        taskforces.move_ship(self.sf, ELLIOT, PATROL)
        self.assertEqual(taskforces.TaskForce(self.sf, PATROL).ships, [ELLIOT, LONE_SHIP] if ELLIOT < LONE_SHIP
                         else [LONE_SHIP, ELLIOT])
        self.assert_consistent(self.sf)

    def test_destinations(self):
        out = taskforces.destinations(self.sf, ELLIOT)
        hexxy = bases.place_hex(self.sf, PEARL)
        expected = {t.id for t in taskforces.list_task_forces(self.sf)
                    if t.hex == hexxy and t.side == "Allied" and t.id != MINESWEEPERS}
        self.assertEqual({d.id for d in out if d.kind == "tf"}, expected)
        self.assertIn(PATROL, expected)
        self.assertEqual([d for d in out if d.kind == "port"][0],
                         taskforces.Destination(PEARL, "Pearl Harbor (port)", "port"))
        self.assertEqual({d.id: d.label for d in out}[PATROL], "TF 14416 Pearl Harbor Patrol (1 ships)")
        for d in out[:8] + out[-2:]:  # offers are movable (a sample, the list is long), and the original is left alone
            copy = SaveFile.from_bytes(self.sf.to_bytes())
            taskforces.move_ship(copy, ELLIOT, d.id)
            self.assert_consistent(copy)
        # A docked ship can join the TFs of its hex, and go to any other Allied port, listed after them by name.
        docked = taskforces.destinations(self.sf, ZANE)
        self.assertIn(MINESWEEPERS, {d.id for d in docked})
        ports = [d for d in docked if d.kind == "port"]
        self.assertEqual([d.kind for d in docked], ["tf"] * (len(docked) - len(ports)) + ["port"] * len(ports))
        expected = {p.id for p in bases.list_places(self.sf) if p.side_id == 1 and p.id != PEARL and p.name
                    and taskforces.port_size(self.sf, p.id) >= 1}
        self.assertEqual({d.id for d in ports}, expected)
        self.assertEqual([d.label.lower() for d in ports], sorted(d.label.lower() for d in ports))
        midway = next(d for d in ports if d.label.startswith("Midway Island"))
        self.assertRegex(midway.label, r"^Midway Island \(port \d+, hex \d+,\d+\)$")
        # A ship in a TF is offered the same far ports as a docked one: its hex first, then the rest by name.
        in_tf = taskforces.destinations(self.sf, ELLIOT)
        tf_ports = [d for d in in_tf if d.kind == "port"]
        self.assertEqual(tf_ports[0].id, PEARL)
        self.assertEqual({d.id for d in tf_ports}, expected | {PEARL})
        self.assertEqual([d.label.lower() for d in tf_ports[1:]], sorted(d.label.lower() for d in tf_ports[1:]))
        self.assertIn("Midway Island (port", {d.id: d.label for d in tf_ports}[midway.id])
        self.assertEqual([d.kind for d in in_tf], ["tf"] * (len(in_tf) - len(tf_ports)) + ["port"] * len(tf_ports))

    def test_no_destinations(self):
        self.assertEqual(taskforces.destinations(self.sf, LONE_SHIP), [])  # last ship of its TF
        self.assertEqual(taskforces.destinations(self.sf, 0), [])
        self.assertEqual(taskforces.destinations(self.sf, 19999), [])

    def test_refuse_last_ship_of_tf(self):
        self.assert_refused(LONE_SHIP, PEARL, "last ship")
        self.assert_refused(LONE_SHIP, MINESWEEPERS, "last ship")

    def test_refuse_different_hex(self):
        self.assertNotEqual(taskforces.TaskForce(self.sf, FAR_TF).hex, bases.place_hex(self.sf, PEARL))
        self.assert_refused(ELLIOT, FAR_TF, "same hex")
        self.assert_refused(ZANE, FAR_TF, "same hex")

    def test_refuse_other_side(self):
        self.sf[SHIPS].data[ELLIOT * SHIP_SIZE + shiprecords.NATION_OFFSET] = 1  # IJN
        self.assertEqual(taskforces.ship_side(self.sf, ELLIOT), "Japanese")
        self.assert_refused(ELLIOT, PEARL, "other side")
        self.assert_refused(ELLIOT, YMS, "other side")
        # Only the Japanese side's ports are left (no Allied TF or port).
        out = taskforces.destinations(self.sf, ELLIOT)
        self.assertTrue(out and all(d.kind == "port" and bases.place_side_id(self.sf, d.id) == 0 for d in out))

    def test_refuse_enemy_port(self):
        enemy = next(p for p in bases.list_places(self.sf) if p.side_id == 0)
        # Put the Allied TF on a Japanese place's hex so only the side check can refuse.
        struct.pack_into("<2h", self.sf[LOCS].data, MINESWEEPERS * LOC_SIZE + bases.X_OFFSET, enemy.x, enemy.y)
        self.assert_refused(ELLIOT, enemy.id, "other side")

    def test_refuse_at_sea_alone(self):
        pos = ELLIOT * SHIP_SIZE + TASK_FORCE
        self.sf[SHIPS].data[pos:pos + 2] = bytes(2)
        self.assert_refused(ELLIOT, PEARL, "at sea")
        self.assertEqual(taskforces.destinations(self.sf, ELLIOT), [])

    def test_refuse_not_arrived(self):
        data = self.sf[SHIPS].data
        ship = next(i for i in range(20000) if data[i * SHIP_SIZE]
                    and struct.unpack_from("<I", data, i * SHIP_SIZE + shiprecords.ARRIVAL_OFFSET)[0])
        self.assert_refused(ship, PEARL, "not arrived")
        self.assertEqual(taskforces.destinations(self.sf, ship), [])
        struct.pack_into("<I", data, ELLIOT * SHIP_SIZE + shiprecords.ARRIVAL_OFFSET, 3)
        self.assert_refused(ELLIOT, PEARL, "not arrived")

    def test_refuse_same_chain_and_port_to_port(self):
        self.assert_refused(ELLIOT, MINESWEEPERS, "already")
        self.assert_refused(ZANE, PEARL, "already")
        no_port = next(p for p in bases.list_places(self.sf)
                       if p.side_id == 1 and p.name and taskforces.port_size(self.sf, p.id) < 1)
        self.assert_refused(ZANE, no_port.id, "has no port")
        enemy = next(p.id for p in bases.list_places(self.sf)
                     if p.side_id == 0 and taskforces.port_size(self.sf, p.id) >= 1)
        self.assert_refused(ZANE, enemy, "other side")
        self.assert_refused(ELLIOT, no_port.id, "has no port")  # a TF ship needs a port in a far hex too
        self.assert_refused(ELLIOT, enemy, "other side")

    def test_move_port_to_far_port(self):
        far = next(p for p in bases.list_places(self.sf) if p.name == "Midway Island")
        self.assertNotEqual((far.x, far.y), bases.place_hex(self.sf, PEARL))
        prev, nxt = self.g(ship_at(ZANE, PREV)), self.g(ship_at(ZANE, NEXT))
        pearl_count, far_count = self.g(loc_at(PEARL, COUNT)), self.g(loc_at(far.id, COUNT))
        far_last = self.g(loc_at(far.id, LAST))
        pearl_ships = taskforces.chain(self.sf, PEARL)
        before = snapshot(self.sf)
        taskforces.move_ship(self.sf, ZANE, far.id)
        self.assertEqual((self.g(ship_at(ZANE, BASE)), self.g(ship_at(ZANE, TASK_FORCE))), (far.id, 0))
        self.assertEqual(taskforces.chain(self.sf, PEARL), [s for s in pearl_ships if s != ZANE])
        self.assertEqual(taskforces.chain(self.sf, far.id)[-1], ZANE)
        self.assertEqual((self.g(loc_at(PEARL, COUNT)), self.g(loc_at(far.id, COUNT))), (pearl_count - 1, far_count + 1))
        self.assertEqual(self.g(loc_at(far.id, LAST)), ZANE)
        expected = {ship_at(ZANE, BASE), ship_at(ZANE, PREV), ship_at(ZANE, NEXT), ship_at(prev, NEXT),
                    ship_at(nxt, PREV), loc_at(PEARL, COUNT), loc_at(far.id, COUNT), loc_at(far.id, LAST)}
        if far_last:
            expected.add(ship_at(far_last, NEXT))
        self.assertEqual(changes(self.sf, before) - expected, set())
        self.assert_consistent(self.sf)
        other = self.roundtrip()
        self.assert_consistent(other)
        self.assertEqual(taskforces.chain(other, far.id)[-1], ZANE)

    def test_move_tf_ship_to_far_port(self):
        far = next(p for p in bases.list_places(self.sf) if p.name == "Midway Island")
        self.assertNotEqual((far.x, far.y), bases.place_hex(self.sf, MINESWEEPERS))
        tf_ships = taskforces.chain(self.sf, MINESWEEPERS)
        far_count = self.g(loc_at(far.id, COUNT))
        before = snapshot(self.sf)
        taskforces.move_ship(self.sf, ELLIOT, far.id)  # the flagship
        self.assertEqual((self.g(ship_at(ELLIOT, BASE)), self.g(ship_at(ELLIOT, TASK_FORCE))), (far.id, 0))
        self.assertEqual(taskforces.chain(self.sf, MINESWEEPERS), [s for s in tf_ships if s != ELLIOT])
        self.assertEqual(taskforces.chain(self.sf, far.id)[-1], ELLIOT)
        self.assertEqual(self.g(loc_at(far.id, COUNT)), far_count + 1)
        self.assertEqual(self.g(MS_FLAG), tf_ships[-2])  # a new flagship
        self.assertEqual(self.g(loc_at(MINESWEEPERS, COUNT)), len(tf_ships) - 1)
        self.assertTrue(changes(self.sf, before))
        self.assert_consistent(self.sf)
        self.assert_consistent(self.roundtrip())
        # Nothing of the TF's own position or orders moved.
        for off in (bases.X_OFFSET, bases.Y_OFFSET, taskforces.LOC_DEST_OFFSET):
            self.assertNotIn((LOCS, MINESWEEPERS * LOC_SIZE + off), changes(self.sf, before))

    def test_refuse_bad_ids(self):
        self.assert_refused(19999, PEARL, "not a ship")
        self.assert_refused(True, PEARL, "not a ship")
        self.assert_refused(ELLIOT, 13999, "not a task force")
        self.assert_refused(ELLIOT, "584", "not a destination")
        self.assert_refused(ELLIOT, 0, "not a task force")

    def test_refuse_broken_chains(self):
        data, locs = self.sf[SHIPS].data, self.sf[LOCS].data

        def poke(section_data, pos, value):
            old = struct.unpack_from("<H", section_data, pos)[0]
            struct.pack_into("<H", section_data, pos, value)
            return old

        # Link broken inside the source TF.
        old = poke(data, DORSEY * SHIP_SIZE + NEXT, 0)
        self.assert_refused(ELLIOT, PEARL, "broken")
        poke(data, DORSEY * SHIP_SIZE + NEXT, old)
        # Count disagrees with the walked destination chain.
        pos = PEARL * LOC_SIZE + COUNT
        old = poke(locs, pos, self.g(loc_at(PEARL, COUNT)) + 1)
        self.assert_refused(ELLIOT, PEARL, "ships but its count")
        poke(locs, pos, old)
        # Last ship is not the end of the destination chain.
        port = taskforces.chain(self.sf, PEARL)
        poke(locs, PEARL * LOC_SIZE + LAST, port[-2])
        self.assert_refused(ELLIOT, PEARL, "broken")
        poke(locs, PEARL * LOC_SIZE + LAST, port[-1])
        # Flagship is not a member of the source TF.
        old = poke(self.sf[TFS].data, MS_FLAG[1], 4)
        self.assert_refused(ELLIOT, PEARL, "flagship")
        poke(self.sf[TFS].data, MS_FLAG[1], old)
        # A ship in a chain that does not record it.
        poke(data, LONG * SHIP_SIZE + TASK_FORCE, YMS)
        self.assert_refused(ELLIOT, PEARL, "not recorded")
        poke(data, LONG * SHIP_SIZE + TASK_FORCE, MINESWEEPERS)
        taskforces.move_ship(self.sf, ELLIOT, PEARL)  # every repair restored a valid save

    # ---- flagship ------------------------------------------------------

    def test_set_flagship(self):
        self.assertEqual(self.g(MS_FLAG), ELLIOT)
        before = snapshot(self.sf)
        taskforces.set_flagship(self.sf, MINESWEEPERS, LONG)
        self.assertEqual(taskforces.TaskForce(self.sf, MINESWEEPERS).flagship, LONG)
        self.assertEqual(changes(self.sf, before), {MS_FLAG})
        for section in (SHIPS, LOCS, TFS):
            old, new = before[section], bytes(self.sf[section].data)
            diff = [i for i in range(len(old)) if old[i] != new[i]]
            if section == TFS:
                self.assertEqual(diff, [MS_FLAG[1]])  # low byte of 4342 -> 4326 only
            else:
                self.assertEqual(diff, [])
        self.assert_consistent(self.sf)
        other = self.roundtrip()
        self.assertEqual(taskforces.TaskForce(other, MINESWEEPERS).flagship, LONG)
        # Setting the current flagship again writes nothing.
        again = snapshot(self.sf)
        taskforces.set_flagship(self.sf, MINESWEEPERS, LONG)
        self.assertEqual(snapshot(self.sf), again)

    def test_set_flagship_refused(self):
        before = snapshot(self.sf)
        cases = [(MINESWEEPERS, ZANE), (MINESWEEPERS, 0), (MINESWEEPERS, 19999), (MINESWEEPERS, True),
                 (MINESWEEPERS, "4326"), (PEARL, LONG), (13999, LONG), (True, LONG), ("14409", LONG)]
        for tf_id, ship_id in cases:
            with self.assertRaises(ValueError, msg=(tf_id, ship_id)):
                taskforces.set_flagship(self.sf, tf_id, ship_id)
        self.assertEqual(snapshot(self.sf), before)
        # A TF whose chain is inconsistent is refused too.
        struct.pack_into("<H", self.sf[SHIPS].data, DORSEY * SHIP_SIZE + NEXT, 0)
        before = snapshot(self.sf)
        with self.assertRaisesRegex(ValueError, "broken"):
            taskforces.set_flagship(self.sf, MINESWEEPERS, LONG)
        self.assertEqual(snapshot(self.sf), before)

    # ---- repair / refuel -----------------------------------------------

    def ship_values(self, ids):
        return {i: {n: shiprecords.ShipRecord(self.sf, i, "x").get(n) for n in ("fuel", *shiprecords.DAMAGE_FIELDS)}
                for i in ids}

    def test_repair_task_force(self):
        # Edsall is the only damaged ship of the destroyer TF (system 1, engine 1).
        self.assertEqual(taskforces.TaskForce(self.sf, DESTROYERS).ships, DESTROYER_SHIPS)
        self.assertEqual(self.ship_values([EDSALL])[EDSALL]["sys_dmg"], 1)
        before = snapshot(self.sf)
        self.assertEqual(taskforces.repair_task_force(self.sf, DESTROYERS), [EDSALL])
        self.assertEqual(changes(self.sf, before), {ship_at(EDSALL, 332), ship_at(EDSALL, 334)})  # sys and eng u8s
        self.assertEqual(sum(self.ship_values([EDSALL])[EDSALL][n] for n in shiprecords.DAMAGE_FIELDS), 0)
        again = snapshot(self.sf)
        self.assertEqual(taskforces.repair_task_force(self.sf, DESTROYERS), [])
        self.assertEqual(snapshot(self.sf), again)
        # The minesweepers have one damaged ship (Dorsey) and nothing else changes.
        before = snapshot(self.sf)
        self.assertEqual(taskforces.repair_task_force(self.sf, MINESWEEPERS), [DORSEY])
        self.assertEqual({o for s, o in changes(self.sf, before)}, {DORSEY * SHIP_SIZE + 332})
        self.assert_consistent(self.sf)

    def test_refuel_task_force(self):
        for s in DESTROYER_SHIPS:
            self.assertEqual(self.ship_values([s])[s]["fuel"], 345)
            self.assertEqual(shiprecords.ShipRecord(self.sf, s, "x").max_fuel, 385)
        # One ship above its class fuel is never lowered.
        shiprecords.ShipRecord(self.sf, DESTROYER_SHIPS[0], "x").set("fuel", 400)
        before = snapshot(self.sf)
        self.assertEqual(taskforces.refuel_task_force(self.sf, DESTROYERS), DESTROYER_SHIPS[1:])
        self.assertEqual([self.ship_values([s])[s]["fuel"] for s in DESTROYER_SHIPS], [400, 385, 385, 385])
        self.assertEqual(changes(self.sf, before), {ship_at(s, 56) for s in DESTROYER_SHIPS[1:]})  # fuel u16
        again = snapshot(self.sf)
        self.assertEqual(taskforces.refuel_task_force(self.sf, DESTROYERS), [])
        self.assertEqual(snapshot(self.sf), again)
        # Ships already full are untouched.
        self.assertEqual(taskforces.refuel_task_force(self.sf, MINESWEEPERS), [])
        self.assertEqual(snapshot(self.sf), again)

    def test_quick_edits_refused_for_bad_tf(self):
        before = snapshot(self.sf)
        for fn in (taskforces.repair_task_force, taskforces.refuel_task_force):
            for bad in (PEARL, 13999, True, "14402"):
                with self.assertRaises(ValueError):
                    fn(self.sf, bad)
            struct.pack_into("<H", self.sf[LOCS].data, DESTROYERS * LOC_SIZE + COUNT, 9)
            with self.assertRaisesRegex(ValueError, "count"):
                fn(self.sf, DESTROYERS)
            struct.pack_into("<H", self.sf[LOCS].data, DESTROYERS * LOC_SIZE + COUNT, 4)
        self.assertEqual(snapshot(self.sf), before)


    # ---- orders ------------------------------------------------------------

    LAHAINA, BOISE, AKITA = 577, 501, 222  # Allied port, Allied town/base without a port, Japanese port

    def tf_at(self, off):
        return (TFS, (MINESWEEPERS - 14000) * TF_SIZE + off)

    def test_orders_read_view(self):
        tf = taskforces.TaskForce(self.sf, MINESWEEPERS)
        self.assertEqual((tf.mission, tf.mission_label, tf.home_port, tf.destination), (2, "Surface Combat", PEARL, 0))
        self.assertEqual(u16(self.sf, LOCS, MINESWEEPERS * LOC_SIZE + 660), PEARL)
        self.sf[TFS].data[self.tf_at(349)[1]] = 99
        self.assertEqual(tf.mission_label, "Unknown (99)")

    def test_set_mission_writes_only_the_mission_byte(self):
        before = snapshot(self.sf)
        taskforces.set_mission(self.sf, MINESWEEPERS, 23)
        self.assertEqual(changes(self.sf, before), {self.tf_at(348)})
        self.assertEqual(self.sf[TFS].data[self.tf_at(349)[1]], 23)
        old = bytes(before[TFS])
        new = bytes(self.sf[TFS].data)
        self.assertEqual([i for i in range(len(old)) if old[i] != new[i]], [self.tf_at(349)[1]])
        again = snapshot(self.sf)
        taskforces.set_mission(self.sf, MINESWEEPERS, 23)
        self.assertEqual(snapshot(self.sf), again)
        back = self.roundtrip()
        self.assertEqual(taskforces.TaskForce(back, MINESWEEPERS).mission_label, "Local Minesweeper")
        self.assert_consistent(back)

    def test_set_mission_refusals(self):
        before = snapshot(self.sf)
        for tf_id, code in ((MINESWEEPERS, 0), (MINESWEEPERS, 26), (MINESWEEPERS, -1), (MINESWEEPERS, True),
                            (MINESWEEPERS, "5"), (MINESWEEPERS, 5.0), (PEARL, 5), (13999, 5), (True, 5)):
            with self.assertRaises(ValueError, msg=(tf_id, code)):
                taskforces.set_mission(self.sf, tf_id, code)
        self.assertEqual(snapshot(self.sf), before)

    def test_set_home_port(self):
        before = snapshot(self.sf)
        taskforces.set_home_port(self.sf, MINESWEEPERS, self.LAHAINA)
        expected = {self.tf_at(o) for o in (54, 8, 322, 490)}
        self.assertEqual(changes(self.sf, before), expected)
        self.assertEqual(self.g(self.tf_at(54)), self.LAHAINA)
        self.assertEqual(self.sf[TFS].data[self.tf_at(8)[1]] & 0x50, 0x50)
        self.assertEqual(self.g(self.tf_at(322)) & 2, 2)
        self.assertEqual(self.g(self.tf_at(490)), 2)
        again = snapshot(self.sf)
        taskforces.set_home_port(self.sf, MINESWEEPERS, self.LAHAINA)
        self.assertEqual(snapshot(self.sf), again)
        back = self.roundtrip()
        self.assertEqual(taskforces.TaskForce(back, MINESWEEPERS).home_port, self.LAHAINA)

    def test_set_home_port_refusals(self):
        before = snapshot(self.sf)
        self.assertEqual(bases.place_side_id(self.sf, self.AKITA), 0)
        self.assertEqual(taskforces.port_size(self.sf, self.BOISE), 0)
        self.assertEqual(bases.place_side_id(self.sf, self.BOISE), 1)
        for tf_id, place in ((MINESWEEPERS, self.AKITA), (MINESWEEPERS, self.BOISE), (MINESWEEPERS, 14400),
                             (MINESWEEPERS, 0), (MINESWEEPERS, True), (MINESWEEPERS, "577"), (PEARL, self.LAHAINA)):
            with self.assertRaises(ValueError, msg=(tf_id, place)):
                taskforces.set_home_port(self.sf, tf_id, place)
        self.assertEqual(snapshot(self.sf), before)

    def test_set_destination(self):
        before = snapshot(self.sf)
        taskforces.set_destination(self.sf, MINESWEEPERS, self.LAHAINA)
        expected = {self.tf_at(o) for o in (56, 58, 118, 122, 124, 318, 320, 8, 322, 490)}  # 120 (y 107) is unchanged here
        expected |= {loc_at(MINESWEEPERS, o) for o in (660, 662, 664, 760, 762)}
        self.assertEqual(changes(self.sf, before), expected)
        tf = taskforces.TaskForce(self.sf, MINESWEEPERS)
        self.assertEqual(tf.destination, self.LAHAINA)
        self.assertEqual(self.g(self.tf_at(58)), self.LAHAINA)
        self.assertEqual([self.g(self.tf_at(118 + 2 * k)) for k in range(4)], [180, 107, 182, 108])
        self.assertEqual((self.g(self.tf_at(320)), self.g(self.tf_at(318))), (2, 0))
        self.assertEqual(self.sf[TFS].data[self.tf_at(8)[1]] & 0xA0, 0xA0)
        self.assertEqual(self.g(self.tf_at(322)) & 4, 4)
        self.assertEqual(self.g(self.tf_at(490)), 2)
        loc = [self.g(loc_at(MINESWEEPERS, o)) for o in (660, 662, 664, 760, 762)]
        self.assertEqual(loc, [self.LAHAINA, 182, 108, 182, 108])
        again = snapshot(self.sf)
        taskforces.set_destination(self.sf, MINESWEEPERS, self.LAHAINA)
        self.assertEqual(snapshot(self.sf), again)
        back = self.roundtrip()
        self.assertEqual(taskforces.TaskForce(back, MINESWEEPERS).destination, self.LAHAINA)
        self.assert_consistent(back)

    def test_set_destination_enemy_base_allowed(self):
        taskforces.set_destination(self.sf, MINESWEEPERS, self.AKITA)
        self.assertEqual(taskforces.TaskForce(self.sf, MINESWEEPERS).destination, self.AKITA)

    def test_set_destination_refusals(self):
        before = snapshot(self.sf)
        for tf_id, place in ((MINESWEEPERS, PEARL), (MINESWEEPERS, 14400), (MINESWEEPERS, 0),
                             (MINESWEEPERS, True), (MINESWEEPERS, "577"), (PEARL, self.LAHAINA)):
            with self.assertRaises(ValueError, msg=(tf_id, place)):
                taskforces.set_destination(self.sf, tf_id, place)
        self.assertEqual(snapshot(self.sf), before)


    # ---- moving a whole task force --------------------------------------

    def tf_state(self, tf_id):
        loc = self.sf[LOCS].data
        base = tf_id * LOC_SIZE
        i16 = lambda off: struct.unpack_from("<h", loc, base + off)[0]
        return {"hex": (i16(36), i16(38)), "pixel": bases.place_pixel(self.sf, tf_id),
                "dest": (taskforces._tf_u16(self.sf, tf_id, 56), taskforces._tf_u16(self.sf, tf_id, 58)),
                "route": taskforces._tf_u16(self.sf, tf_id, 320), "loc_dest": i16(660),
                "dest_hex": (i16(662), i16(664)), "dest_hex_copy": (i16(760), i16(762))}

    def sea_tf(self):
        """An Allied TF with ships whose hex holds no place."""
        places = {(p.x, p.y) for p in bases.list_places(self.sf)}
        return next(t for t in taskforces.list_task_forces(self.sf) if t.side == "Allied" and t.hex not in places)

    def test_task_force_pixel_rule_matches_the_game(self):
        # TFs with no orders; one under way is drawn between hexes (65 of these 78 sit on the rule exactly).
        stopped = [t for t in taskforces.list_task_forces(self.sf)
                   if not t.destination and not self.g(loc_at(t.id, taskforces.LOC_DEST_OFFSET))]
        ok = sum(bases.place_pixel(self.sf, t.id) == tuple(v + d for v, d in zip(mapview.hex_to_pixel(*t.hex), (6, 5)))
                 for t in stopped)
        self.assertGreater(ok, 0.8 * len(stopped))

    def test_move_task_force_to_sea_hex(self):
        tf = self.sea_tf()
        x, y = tf.hex[0] + 2, tf.hex[1]
        orders_before = {off: taskforces._tf_u16(self.sf, tf.id, off) for off in (8, 54, 322, 349, 490)}
        ships, flagship = tf.ships, tf.flagship
        before = snapshot(self.sf)
        taskforces.move_task_force(self.sf, tf.id, (x, y), hex_map())
        px, py = mapview.hex_to_pixel(x, y)
        self.assertEqual(self.tf_state(tf.id), {
            "hex": (x, y), "pixel": (px + 6, py + 5), "dest": (0, 0), "route": 0, "loc_dest": 0,
            "dest_hex": (x, y), "dest_hex_copy": (x, y)})
        # Home port, mission, order flags, ships and flagship are as they were.
        self.assertEqual({off: taskforces._tf_u16(self.sf, tf.id, off) for off in orders_before}, orders_before)
        self.assertEqual((tf.ships, tf.flagship), (ships, flagship))
        row, pix = tf.id * LOC_SIZE, tf.id * 20
        allowed = {(LOCS, row + off) for off in (36, 38, 660, 662, 664, 760, 762)}
        allowed |= {(0x12, pix + off) for off in (0, 2, 4, 6)}
        allowed |= {(TFS, (tf.id - 14000) * TF_SIZE + off) for off in (56, 58, 320)}
        self.assertEqual(changes(self.sf, before) - allowed, set())
        self.assertIn((LOCS, row + 36), changes(self.sf, before))
        self.assert_consistent(self.roundtrip())
        self.assertEqual(taskforces.TaskForce(self.roundtrip(), tf.id).hex, (x, y))

    def test_move_task_force_clears_orders(self):
        tf = taskforces.TaskForce(self.sf, MINESWEEPERS)
        far = next(p for p in bases.list_places(self.sf) if p.name == "Midway Island")
        taskforces.set_destination(self.sf, MINESWEEPERS, far.id)
        self.assertEqual(tf.destination, far.id)
        taskforces.move_task_force(self.sf, MINESWEEPERS, (far.x + 1, far.y), hex_map())
        state = self.tf_state(MINESWEEPERS)
        self.assertEqual((state["dest"], state["route"], state["loc_dest"]), ((0, 0), 0, 0))
        self.assertEqual(state["dest_hex"], (far.x + 1, far.y))
        self.assertEqual(tf.destination, 0)

    def test_move_task_force_to_own_port(self):
        tf = self.sea_tf()
        port = next(p for p in bases.list_places(self.sf) if p.name == "Midway Island")
        home = taskforces.TaskForce(self.sf, tf.id).home_port
        ships = tf.ships
        taskforces.move_task_force(self.sf, tf.id, port.id, hex_map())
        px, py = bases.place_pixel(self.sf, port.id)
        state = self.tf_state(tf.id)
        self.assertEqual((state["hex"], state["pixel"], state["dest"]), ((port.x, port.y), (px, py), (0, 0)))
        self.assertEqual(taskforces.TaskForce(self.sf, tf.id).home_port, home)
        # The ships are not docked: they stay in the TF chain.
        self.assertEqual(taskforces.chain(self.sf, tf.id), ships)
        self.assertEqual(self.g(ship_at(ships[0], BASE)), 0)
        # A TF can also be moved by hex tuple onto an own port's hex.
        other = self.sea_tf()
        taskforces.move_task_force(self.sf, other.id, (port.x, port.y), hex_map())
        self.assertEqual(taskforces.TaskForce(self.sf, other.id).hex, (port.x, port.y))

    def test_move_task_force_from_a_port(self):
        taskforces.move_task_force(self.sf, MINESWEEPERS, (60, 60), hex_map())
        self.assertEqual(taskforces.TaskForce(self.sf, MINESWEEPERS).hex, (60, 60))
        self.assertEqual(taskforces.chain(self.sf, PEARL), taskforces.chain(SaveFile.load(SAVE_015), PEARL))

    def test_move_task_force_refusals_write_nothing(self):
        tf = self.sea_tf()
        enemy = next(p for p in bases.list_places(self.sf) if p.side_id == 0)
        own = next(p for p in bases.list_places(self.sf) if p.side_id == 1 and p.name == "Midway Island")
        x, y = tf.hex[0] + 2, tf.hex[1]
        land = hex_map((x, y))
        off_map = terrain.HexMap(bytes(terrain.FILE_SIZE)[:35] + b"\xff" + bytes(terrain.FILE_SIZE - 36))
        empty = PATROL  # a TF whose ships are all gone
        taskforces._put_loc(self.sf, empty, COUNT, 0)
        taskforces._put_loc(self.sf, empty, LAST, 0)
        inland = hex_map((own.x, own.y))
        sea = hex_map()
        cases = [(tf.id, (x, y), land, "no sea"),
                 (tf.id, (0, 0), off_map, "no sea"),
                 (tf.id, (232, 10), sea, "no sea"),
                 (tf.id, (-1, 10), sea, "no sea"),
                 (tf.id, (enemy.x, enemy.y), sea, "other side"),
                 (tf.id, enemy.id, sea, "other side"),
                 (tf.id, tf.hex, sea, "already in hex"),
                 (tf.id, own.id, inland, "no sea"),
                 (tf.id, 0, sea, "not a base or town"),
                 (tf.id, "584", sea, "not a valid"),
                 (tf.id, (1, 2, 3), sea, "not a hex"),
                 (tf.id, (1.5, 2), sea, "not a hex"),
                 (empty, (x, y), sea, "no ships"),
                 (584, (x, y), sea, "not a task force")]
        for tf_id, dest, hexmap, text in cases:
            before = snapshot(self.sf)
            with self.assertRaisesRegex(ValueError, text, msg=str((tf_id, dest))):
                taskforces.move_task_force(self.sf, tf_id, dest, hexmap)
            self.assertEqual(snapshot(self.sf), before, (tf_id, dest))

    def test_move_task_force_to_current_port_hex_refused(self):
        taskforces.TaskForce(self.sf, MINESWEEPERS)
        before = snapshot(self.sf)
        with self.assertRaisesRegex(ValueError, "already in hex"):
            taskforces.move_task_force(self.sf, MINESWEEPERS, PEARL, hex_map())
        self.assertEqual(snapshot(self.sf), before)

if __name__ == "__main__":
    unittest.main()
