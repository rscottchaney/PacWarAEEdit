"""Air group rest report: the most fatigued air groups and rear-area replacements to swap them with.

Group fatigue is the average pilot fatigue (and experience) over the group's joined pilots (active, delay 0), the
pilots the game lists. Verified on a real save: 25 pilots, fatigue 20.16, experience 46.92 for a group whose
screen showed "Average Experience: 47, Average Fatigue: 20". A group with no joined pilots has no fatigue and is
left out. Only arrived, land based groups (AirGroup.can_move) take part.

Role families group aircraft types that can stand in for each other. Only type codes 0 (Fighter) and 3 (Dive
Bomber) are confirmed; the rest are guesses (see aircraft.GUESSED_TYPES). A code outside every family is a family of
its own.

Distance is the hex distance from the group's place to the nearest base or town of the other side (straight line,
ignoring terrain and sea). Standing down means Train % + Rest % >= STAND_DOWN_PCT; the game's primary mission byte
is not mapped, so it is not used.

A replacement must be at least MIN distance hexes from the enemy (the rear filter) and is ranked nearest to the tired
group, own air force first; the air force is the nation of the aircraft the group flies (aircraft nation, u8 at 284).

exchange_locations swaps the locations of two groups through AirGroup.move_to. It models no political points, HQ
restrictions or airfield-size limits; exchange_warnings only notes a level bomber or maritime group going to a smaller
airfield. Nothing here has been verified in the game yet.
"""

from collections import namedtuple

from . import aircraft, airgroups, bases, mapview
from .nations import nation_label

TOP_COUNT = 25
DEFAULT_MAX_FATIGUE = 10
DEFAULT_MIN_DISTANCE = 10
STAND_DOWN_PCT = 50
SIDE_IDS = {name: side_id for side_id, name in bases.SIDES.items()}

FAMILIES = {
    "Fighters": (0, 1, 2),
    "Attack": (3, 12),
    "Level bombers": (4,),
    "Maritime": (9, 10, 11),
    "Recon": (5,),
    "Transport": (8,),
}
FAMILY_OF = {code: name for name, codes in FAMILIES.items() for code in codes}
# Families whose aircraft need a runway of at least the size they left (a heavy bomber or flying boat).
AIRFIELD_FAMILIES = ("Level bombers", "Maritime")

# nation_id is the nation of the aircraft the group flies (its "air force"); hex is the place's (x, y).
Row = namedtuple("Row", "group aircraft_name type_id type_label family location_id location_name planes pilots "
                        "fatigue experience train rest enemy_distance nation_id nation hex")


def family(type_id):
    """Role family name of an aircraft type code; an unlisted code (or None) is a family of its own."""
    if type_id is None:
        return "Unknown"
    return FAMILY_OF.get(type_id, f"Type {type_id}")


def _model(save, aircraft_id):
    data = save[aircraft.AIRCRAFT_SECTION].data
    if not 0 <= aircraft_id < len(data) // aircraft.AIRCRAFT_RECORD_SIZE:
        return None
    return aircraft.Aircraft(save, aircraft_id, "")


def type_id_of(save, aircraft_id):
    """Aircraft type code of a model id, or None when the id is not an aircraft record."""
    model = _model(save, aircraft_id)
    return None if model is None else model.type_id


def hexes_away(row, other):
    """Hex distance between the places of two rows."""
    return mapview.hex_distance(row.hex, other.hex)


def standing_down(row):
    return row.train + row.rest >= STAND_DOWN_PCT


def group_stats(pilots):
    """(joined pilot count, average fatigue, average experience) of a list of pilots; None averages for none."""
    joined = [p for p in pilots if p.joined]
    if not joined:
        return 0, None, None
    n = len(joined)
    return n, sum(p.get("fatigue") for p in joined) / n, sum(p.get("experience") for p in joined) / n


def enemy_distances(save, side_id, place_ids, places=None):
    """{place id: hexes to the nearest base or town of the other side} for the given places.

    The nearest enemy is found once per place (and once per hex), not per group. A place gets None when the
    other side has no places at all.
    """
    places = bases.list_places(save) if places is None else places
    enemy = sorted({(p.x, p.y) for p in places if p.side_id in bases.SIDES and p.side_id != side_id})
    by_hex = {}
    out = {}
    for place_id in place_ids:
        hex_ = bases.place_hex(save, place_id)
        if hex_ not in by_hex:
            by_hex[hex_] = min((mapview.hex_distance(hex_, e) for e in enemy), default=None)
        out[place_id] = by_hex[hex_]
    return out


def build_rows(save, side, pilot_index=None, groups=None, places=None):
    """One Row per eligible group of the side (Allied or Japanese) that has joined pilots."""
    if side not in SIDE_IDS:
        raise ValueError(f"unknown side {side!r}")
    pilot_index = airgroups.pilots_by_group(save) if pilot_index is None else pilot_index
    groups = airgroups.list_airgroups(save) if groups is None else groups
    mine = [g for g in groups if g.can_move and g.side == side]
    distance = enemy_distances(save, SIDE_IDS[side], {g.location_id for g in mine}, places)
    rows = []
    for g in mine:
        count, fatigue, experience = group_stats(pilot_index.get(g.id, []))
        if not count:
            continue
        model = _model(save, g.aircraft_id)
        type_id = None if model is None else model.type_id
        nation_id = None if model is None else model.nation_id
        rows.append(Row(g, g.aircraft_name, type_id, "" if type_id is None else aircraft.type_label(type_id),
                        family(type_id), g.location_id, g.location_name, g.planes, count, fatigue, experience,
                        g.get("train"), g.get("rest"), distance[g.location_id], nation_id,
                        "" if nation_id is None else nation_label(nation_id), bases.place_hex(save, g.location_id)))
    return rows


def most_fatigued(rows, limit=TOP_COUNT):
    """The most fatigued groups, highest first; ties go to the group with more planes, then the lower id."""
    return sorted(rows, key=lambda r: (-r.fatigue, -r.planes, r.group.id))[:limit]


def candidate_key(row, tired):
    """Sort key of a replacement for the Row `tired`: same air force, nearest, standing down, same type, rested, id."""
    return (row.nation_id != tired.nation_id, hexes_away(row, tired), not standing_down(row),
            row.type_id != tired.type_id, row.fatigue, row.group.id)


def candidates(rows, tired, max_fatigue=DEFAULT_MAX_FATIGUE, min_distance=DEFAULT_MIN_DISTANCE):
    """Replacements for the fatigued Row `tired` from rows of the same side, best first.

    Same family, another location, fatigue no higher than max_fatigue and at least min_distance hexes from the enemy
    (a side with no enemy places counts as far enough). Order: same air force (aircraft nation) first, then the nearest
    to the tired group, then standing down, the same aircraft type, lower fatigue and id.
    """
    out = [r for r in rows
           if r.group.id != tired.group.id and r.family == tired.family and r.location_id != tired.location_id
           and r.fatigue <= max_fatigue and (r.enemy_distance is None or r.enemy_distance >= min_distance)]
    out.sort(key=lambda r: candidate_key(r, tired))
    return out


def _airfield(save, place_id):
    return bases.Base(save, place_id, "").get("airfield")


def exchange_warnings(g1, g2):
    """Non-blocking notes for an exchange: a level bomber or maritime group going to a smaller airfield."""
    save = g1._save
    out = []
    for g, other in ((g1, g2), (g2, g1)):
        fam = family(type_id_of(save, g.aircraft_id))
        if fam not in AIRFIELD_FAMILIES:
            continue
        here, there = _airfield(save, g.location_id), _airfield(save, other.location_id)
        if there < here:
            out.append(f"{g.name} ({fam.lower()}) goes from {g.location_name} (airfield {here}) to "
                       f"{other.location_name} (airfield {there}), a smaller airfield")
    return out


def check_exchange(g1, g2):
    """Raise ValueError unless the two groups' locations can be swapped; writes nothing."""
    if g1.id == g2.id:
        raise ValueError("Choose two different groups")
    for g in (g1, g2):
        if g.move_blocker:
            raise ValueError(f"{g.name} cannot be moved: {g.move_blocker}")
    if g1.side != g2.side:
        raise ValueError(f"{g1.name} and {g2.name} are on different sides")
    if g1.location_id == g2.location_id:
        raise ValueError(f"{g1.name} and {g2.name} are already at {g1.location_name}")
    save = g1._save
    for g, dest in ((g1, g2.location_id), (g2, g1.location_id)):
        if not bases.is_place(save, dest):
            raise ValueError(f"{dest!r} is not a base or town")
        if bases.place_side_id(save, dest) != bases.place_side_id(save, g.location_id):
            raise ValueError(f"{g.name} can only move to a place on its own side")


def exchange_locations(g1, g2):
    """Swap the locations of two groups, each moving like AirGroup.move_to; returns the airfield warnings."""
    check_exchange(g1, g2)
    warnings = exchange_warnings(g1, g2)
    loc1, loc2 = g1.location_id, g2.location_id
    g1.move_to(loc2)
    g2.move_to(loc1)
    return warnings
