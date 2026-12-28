"""Air groups (section 0x14), their pilots (0x16) and commanders (0x15).

Group records are indexed by the group number shown in the game and have
encrypted names like base names. Pilots and commanders have plain names. Views
read and write the section bytearrays in place. Both stored copies of each
pilot skill (65..76 and 78..89) are written; the byte at 122 is left alone
because its purpose is unknown.
"""

import calendar
import struct

from .aircraft import AIRCRAFT_RECORD_SIZE, AIRCRAFT_SECTION, RECORD_COUNT as AIRCRAFT_RECORD_COUNT
from .aircraft import SIDE_OFFSET as AIRCRAFT_SIDE_OFFSET
from .bases import (
    LOCATION_SECTION, NAME_SIZE, RECORD_SIZE, SIDES, Base, Field, decode_name, is_place, place_side_id,
)
from .factories import _plain_name

GROUP_SECTION = 0x14
GROUP_RECORD_SIZE = 680
GROUP_RECORD_COUNT = 30001
# 0 = Japanese, 1 = Allied; matches the side of the base for every group at one.
SIDE_OFFSET = 26
LOCATION_OFFSET = 40
# The group's base ("Based at" on its screen). Detachments keep their parent's base or
# carrier here while they sit elsewhere.
BASE_OFFSET = 42
# Values from here up are ship id + SHIP_LOCATION_BASE (carrier and tender groups).
SHIP_LOCATION_BASE = 18000
# Ships in play, one record per ship; the name is plain text.
SHIP_SECTION = 0x08
SHIP_RECORD_SIZE = 464
SHIP_RECORD_COUNT = 20000
LEADER_SECTION = 0x15
LEADER_RECORD_SIZE = 180
LEADER_RECORD_COUNT = 50000
PILOT_SECTION = 0x16
PILOT_RECORD_SIZE = 180
PILOT_RECORD_COUNT = 70000

AIRCRAFT_OFFSET = 30
# Upgrade target, stored twice (copies); both equal the current aircraft when no upgrade is pending.
UPGRADE_OFFSET = 308
UPGRADE_COPY_OFFSET = 574
LEADER_OFFSET = 32
PLANES_OFFSET = 210
# Days until a group that has not arrived (location 0) shows up; many store 9999 or a large value.
ARRIVAL_DAYS_OFFSET = 220
# For a group that has arrived, ready + maintenance + reserve + damaged == planes (the total).
# Byte 208 is not part of this and is never written.
READY_OFFSET = 204
MAINTENANCE_OFFSET = 206
RESERVE_OFFSET = 207
DAMAGED_OFFSET = 209
# The game rebuilds the four counts above from the per-plane records and ignores edits to
# them alone, so the plane records are the source of truth. Unused records have group 0.
PLANE_SECTION = 0x17
PLANE_RECORD_SIZE = 304
PLANE_RECORD_COUNT = 70000
PLANE_GROUP_OFFSET = 10
PLANE_STATUS_OFFSET = 160
PLANE_DAMAGE_OFFSET = 161
PLANE_REPAIR_OFFSET = 162
# The group's first plane record (0 = none); each plane's PLANE_NEXT_OFFSET gives the next one,
# 0 ends the chain. Chain links are u16, so only the first 65536 plane records can be chained.
GROUP_CHAIN_OFFSET = 252
MAX_SIZE_OFFSET = 245
PLANE_PILOT_OFFSET = 4
PLANE_NEXT_OFFSET = 176
PLANE_PEER_OFFSET = 172
PLANE_FREED_OFFSET = 180
# Pilot record: the plane record the pilot is assigned to (0 = none).
PILOT_PLANE_OFFSET = 28
# Plane status codes in the per-plane record.
PLANE_READY, PLANE_MAINTENANCE, PLANE_DAMAGED, PLANE_RESERVE = 6, 4, 1, 2
# Airborne planes: not in the four group counts (the group's u8 @201 counts them and is never written).
PLANE_FLYING = 9
PLANE_FATIGUE_OFFSET = 185
PLANE_STATUS_LABELS = {PLANE_READY: "Ready", PLANE_MAINTENANCE: "Maintenance", PLANE_DAMAGED: "Damaged",
                       PLANE_RESERVE: "Reserve", PLANE_FLYING: "Flying"}
# (damage, repair time) written to a plane whose status changes; the pairs are the
# most common real values for each status.
PLANE_NEW_STATE = {PLANE_READY: (0, 0), PLANE_MAINTENANCE: (0, 1), PLANE_DAMAGED: (1, 1), PLANE_RESERVE: (0, 0)}
# Equals the sum of the repair times of the group's plane records.
REPAIR_OFFSET = 402
FORMATION_OFFSET = 28
PARENT_OFFSET = 38
RETURN_AS_OFFSET = 400
# Size changes: up to five entries, dates (u16 YYMM, 0 = unused) then new sizes (u8).
SCHEDULE_DATE_OFFSET = 446
SCHEDULE_SIZE_OFFSET = 456
SCHEDULE_COUNT = 5
FORMATIONS = {7: "Squadron", 8: "Flight", 9: "Section"}
PILOT_COUNT_OFFSET = 546
# Manual 16.2: a group's base passes the first replacement rule with an airfield of 1+ and over 20,000 supplies.
REPLACEMENT_AIRFIELD = 1
REPLACEMENT_SUPPLY = 20000
PILOT_GROUP_OFFSET = 32
PILOT_AGE_OFFSET = 43
# 1 active, 2 wounded in action, 3 missing in action, 4 killed in action (all four confirmed in game).
PILOT_STATUS_OFFSET = 46
PILOT_STATUS_LABELS = {1: "Active", 2: "WIA", 3: "MIA", 4: "KIA"}
# u16 delay: a pilot with a nonzero value has not joined the group yet and the game's pilot list leaves him out
# (verified: two squadrons with 112-114 status-1 pilots show 25 in the game, exactly the delay-0 ones). Seen values
# run from 96 to 1040; the unit (probably days) is unconfirmed.
PILOT_DELAY_OFFSET = 48
# u16 kills, as in the game's Leading Pilots list (verified against ten pilots in save 59).
PILOT_KILLS_OFFSET = 38
LEADER_RANK_OFFSET = 25

# fmt is a struct code: B = u8, H = u16.
GROUP_FIELDS = [
    Field("morale", "Morale", 184, "B", True, True, 0, 99),
    # The game probably recalculates this from the pilots.
    Field("experience", "Average experience", 185, "B", True, True, 0, 99),
    Field("altitude", "Current altitude", 212, "H", True, True, 0, 50000),
    Field("range", "Maximum range setting", 304, "B", True, True, 0, 99),
    # Patrol levels, in the order of the game's patrol box. ASW, Search, Train and
    # Rest were confirmed by a probe edit; CAP and LRcap follow that order.
    Field("cap", "CAP patrol %", 560, "B", True, False, 0, 100),
    Field("lrcap", "LRcap patrol %", 561, "B", True, False, 0, 100),
    Field("asw", "ASW patrol %", 562, "B", True, True, 0, 100),
    Field("search", "Search patrol %", 563, "B", True, True, 0, 100),
    Field("train", "Train patrol %", 564, "B", True, True, 0, 100),
    Field("rest", "Rest %", 565, "B", True, True, 0, 100),
    # Search arc in degrees, clockwise from start to end; stored in tens of degrees.
    Field("arc_start", "Search arc start (deg)", 630, "B", True, True, 0, 350),
    Field("arc_end", "Search arc end (deg)", 631, "B", True, True, 0, 350),
    # Mapped against game screens; edits not yet tested in-game. Dates are YYMMDD integers here;
    # the byte at 246 (a near-copy of max_size) is left alone.
    Field("withdraw", "Withdraw (remove by)", 392, "I", True, True, 0, 991231),
    Field("return_date", "Return date", 396, "I", True, True, 0, 991231),
    Field("max_size", "Maximum group size", 245, "B", True, True, 0, 255),
]
ARC_FIELDS = {"arc_start", "arc_end"}
DATE_FIELDS = {"withdraw", "return_date"}

# 527 groups in the sample save store 9999 as their return date (meaning unknown, possibly "never").
# It is kept as is, shown as "9999", and accepted as input so that unrelated edits do not fail.
DATE_SENTINEL = 9999

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def _parse_month(text):
    try:
        return [m.lower() for m in MONTHS].index(text.lower()) + 1
    except ValueError:
        raise ValueError(f"unknown month {text!r}; use Jan..Dec") from None


def _parse_year(text):
    """A 2-digit year is taken as is; a 4-digit year must be 1900..1999. Returns yy."""
    if not text.isdigit() or len(text) not in (2, 4):
        raise ValueError(f"year must have 2 or 4 digits (got {text!r})")
    year = int(text)
    if len(text) == 4 and not 1900 <= year <= 1999:
        raise ValueError("year must be between 1900 and 1999")
    return year % 100


def valid_yymmdd(value):
    """True for 0 (no date), the 9999 sentinel or a real calendar date stored as YYMMDD (years 1900-1999)."""
    if value in (0, DATE_SENTINEL):
        return True
    yy, rest = divmod(value, 10000)
    month, day = divmod(rest, 100)
    return 0 <= yy <= 99 and 1 <= month <= 12 and 1 <= day <= calendar.monthrange(1900 + yy, month)[1]


def parse_day_date(text):
    """Parse "14 Dec 1943" or "14 Dec 43" into YYMMDD; blank or "-" mean no date (0)."""
    text = text.strip()
    if text in ("", "-"):
        return 0
    if text == str(DATE_SENTINEL):
        return DATE_SENTINEL
    parts = text.split()
    if len(parts) != 3 or not parts[0].isdigit():
        raise ValueError(f"date must look like 14 Dec 1943 (got {text!r})")
    month, yy = _parse_month(parts[1]), _parse_year(parts[2])
    day = int(parts[0])
    if not 1 <= day <= calendar.monthrange(1900 + yy, month)[1]:
        raise ValueError(f"{text!r} is not a real date")
    return yy * 10000 + month * 100 + day


def format_day_date(value):
    if value == 0:
        return "-"
    if value == DATE_SENTINEL or not valid_yymmdd(value):
        return str(value)
    yy, rest = divmod(value, 10000)
    month, day = divmod(rest, 100)
    return f"{day} {MONTHS[month - 1]} {1900 + yy}"


def parse_month_date(text):
    """Parse "Jul 42" or "Jul 1942" into YYMM; blank or "-" mean unused (0)."""
    text = text.strip()
    if text in ("", "-"):
        return 0
    parts = text.split()
    if len(parts) != 2:
        raise ValueError(f"date must look like Jul 42 (got {text!r})")
    return _parse_year(parts[1]) * 100 + _parse_month(parts[0])


def format_month_date(value):
    if value == 0:
        return "-"
    yy, month = divmod(value, 100)
    if not 1 <= month <= 12 or yy > 99:
        return str(value)
    return f"{MONTHS[month - 1]} {1900 + yy}"

SKILLS = ["Air", "NavB", "NavT", "NavS", "Recn", "ASW", "Tran", "GrdB", "LowN", "LowG", "Staf", "Defn"]
# Full names for the game's abbreviations, used where there is room for them.
SKILL_NAMES = {"Air": "Air combat", "NavB": "Naval bombing", "NavT": "Naval torpedo", "NavS": "Naval search",
               "Recn": "Reconnaissance", "ASW": "Anti-submarine", "Tran": "Transport", "GrdB": "Ground bombing",
               "LowN": "Low-level naval", "LowG": "Low-level ground", "Staf": "Strafing", "Defn": "Defensive"}
# The game's pilot list shows the second copy of the skills (78..89); the first
# copy (65..76) is normally identical and is kept in step on every write.
SKILL_OFFSET = 78
SKILL_MIRROR_OFFSET = 65
# Fatigue has a single copy (no mirror); the game's pilot list shows it as Fatigue.
_SKILL_FIELD_LIST = [
    Field("skill_" + name.lower(), f"{SKILL_NAMES[name]} ({name})", SKILL_OFFSET + k, "B", True, True, 0, 99)
    for k, name in enumerate(SKILLS)
]
PILOT_FIELDS = [Field("experience", "Experience", 44, "B", True, True, 0, 99),
                Field("fatigue", "Fatigue", 45, "B", True, True, 0, 99)] + _SKILL_FIELD_LIST
SKILL_FIELDS = [f.name for f in _SKILL_FIELD_LIST]
BULK_MODES = ("set", "raise", "add")
# Fatigue is lowered, not raised, so it has its own modes.
FATIGUE_BULK_MODES = ("set", "lower", "subtract")

LEADER_FIELDS = [
    Field(name.lower(), name, 26 + k, "B", True, True, 0, 99)
    for k, name in enumerate(["Leadership", "Inspiration", "Naval", "Air", "Land", "Admin", "Aggression"])
]


class Record:
    """A record in a fixed-size table, with get/validate/set over a Field table."""
    section = record_size = None
    fields = ()

    def __init__(self, save, record_id, name):
        self._save = save
        self.id = record_id
        self.name = name

    @property
    def _data(self):
        return self._save[self.section].data

    @property
    def _offset(self):
        return self.id * self.record_size

    def _field(self, name):
        for f in self.fields:
            if f.name == name:
                return f
        raise ValueError(f"unknown field {name!r}")

    def get(self, name):
        f = self._field(name)
        return struct.unpack_from("<" + f.fmt, self._data, self._offset + f.offset)[0]

    def validate(self, name, value):
        """Return value as a checked int, or raise ValueError naming the field."""
        f = self._field(name)
        if not f.editable:
            raise ValueError(f"{f.label} is read-only")
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError(f"{f.label} must be an integer")
        if not f.min <= value <= f.max:
            raise ValueError(f"{f.label} must be between {f.min} and {f.max}")
        return value

    def set(self, name, value):
        value = self.validate(name, value)
        f = self._field(name)
        struct.pack_into("<" + f.fmt, self._data, self._offset + f.offset, value)
        mirror = self._mirror(f)
        if mirror is not None:
            struct.pack_into("<" + f.fmt, self._data, self._offset + mirror, value)

    def _mirror(self, field):
        return None

    def set_many(self, values):
        """Validate everything first so a bad value never leaves a partial edit."""
        checked = {name: self.validate(name, v) for name, v in values.items()}
        for name, v in checked.items():
            self.set(name, v)

    def _i16(self, pos):
        return struct.unpack_from("<h", self._data, self._offset + pos)[0]

    def _u8(self, pos):
        return self._data[self._offset + pos]


class AirGroup(Record):
    section, record_size, fields = GROUP_SECTION, GROUP_RECORD_SIZE, GROUP_FIELDS

    def get(self, name):
        value = super().get(name)
        return value * 10 if name in ARC_FIELDS else value

    def validate(self, name, value):
        value = super().validate(name, value)
        if name in ARC_FIELDS and value % 10:
            raise ValueError(f"{self._field(name).label} must be a multiple of 10")
        if name in DATE_FIELDS and not valid_yymmdd(value):
            raise ValueError(f"{self._field(name).label} must be a valid YYMMDD date or 0")
        return value

    def set(self, name, value):
        if name not in ARC_FIELDS:
            super().set(name, value)
            return
        value = self.validate(name, value)
        self._data[self._offset + self._field(name).offset] = value // 10

    @property
    def aircraft_id(self):
        return self._i16(AIRCRAFT_OFFSET)

    @property
    def aircraft_name(self):
        return self._aircraft_name(self.aircraft_id)

    def _aircraft_name(self, aid):
        data = self._save[AIRCRAFT_SECTION].data
        if not 0 <= aid < len(data) // AIRCRAFT_RECORD_SIZE:
            return ""
        return _plain_name(data, aid * AIRCRAFT_RECORD_SIZE)

    @property
    def leader_id(self):
        return self._i16(LEADER_OFFSET)

    @property
    def location_id(self):
        return self._i16(LOCATION_OFFSET)

    @property
    def location_name(self):
        loc = self.location_id
        if is_place(self._save, loc):
            start = loc * RECORD_SIZE
            return decode_name(self._save[LOCATION_SECTION].data[start:start + NAME_SIZE])
        if loc >= SHIP_LOCATION_BASE:
            ship_id = loc - SHIP_LOCATION_BASE
            data = self._save[SHIP_SECTION].data
            start = ship_id * SHIP_RECORD_SIZE
            name = _plain_name(data, start) if ship_id < SHIP_RECORD_COUNT and start < len(data) else ""
            return name or f"ship #{ship_id}"
        return ""

    @property
    def move_blocker(self):
        """Why the group cannot be moved, or "" when it can."""
        if is_place(self._save, self.location_id):
            return ""
        if self.location_id >= SHIP_LOCATION_BASE:
            return "aboard a ship"
        return "not arrived"

    @property
    def can_move(self):
        return not self.move_blocker

    @property
    def side(self):
        return SIDES.get(self._u8(SIDE_OFFSET), "Unknown")

    def move_to(self, place_id):
        """Move to a base or town on the same side; the base follows unless it already differed."""
        if self.move_blocker:
            raise ValueError(f"{self.name} cannot be moved: {self.move_blocker}")
        if not is_place(self._save, place_id):
            raise ValueError(f"{place_id!r} is not a base or town")
        if place_side_id(self._save, place_id) != place_side_id(self._save, self.location_id):
            raise ValueError(f"{self.name} can only move to a place on its own side")
        if self._i16(BASE_OFFSET) == self.location_id:
            struct.pack_into("<h", self._data, self._offset + BASE_OFFSET, place_id)
        struct.pack_into("<h", self._data, self._offset + LOCATION_OFFSET, place_id)

    @property
    def formation(self):
        return self._u8(FORMATION_OFFSET)

    @property
    def formation_label(self):
        return FORMATIONS.get(self.formation, str(self.formation))

    @property
    def parent_id(self):
        return struct.unpack_from("<H", self._data, self._offset + PARENT_OFFSET)[0]

    @property
    def return_as_id(self):
        return struct.unpack_from("<H", self._data, self._offset + RETURN_AS_OFFSET)[0]

    def group_name(self, group_id):
        """Name of another group by id, or "" when out of range or unnamed."""
        start = group_id * GROUP_RECORD_SIZE
        data = self._data
        if group_id >= GROUP_RECORD_COUNT or start + NAME_SIZE > len(data):
            return ""
        return decode_name(data[start:start + NAME_SIZE])

    def related_label(self, group_id):
        """"n - name" for a related group id, or "-" for 0."""
        if group_id == 0:
            return "-"
        name = self.group_name(group_id)
        return f"{group_id} - {name}" if name else str(group_id)

    def size_schedule(self):
        """The five size changes as [(yymm, new size)]; (0, 0) is an unused entry."""
        return [(struct.unpack_from("<H", self._data, self._offset + SCHEDULE_DATE_OFFSET + 2 * k)[0],
                 self._u8(SCHEDULE_SIZE_OFFSET + k)) for k in range(SCHEDULE_COUNT)]

    def set_size_schedule(self, entries):
        """Replace all five size changes. An unused entry is (0, 0).

        Real saves have gaps (an unused entry before a used one) and dated entries with
        size 0 (VS-2..VS-8 shrink to 0 in Mar 43), so both are allowed. Validates
        everything before writing; only bytes of changed values are written.
        """
        entries = list(entries)
        if len(entries) != SCHEDULE_COUNT:
            raise ValueError(f"Size changes need exactly {SCHEDULE_COUNT} entries")
        for k, entry in enumerate(entries, 1):
            date, size = entry
            if any(isinstance(v, bool) or not isinstance(v, int) for v in (date, size)):
                raise ValueError(f"Size change {k} must be integers")
            if date == 0:
                if size != 0:
                    raise ValueError(f"Size change {k} has a size but no date")
                continue
            yy, month = divmod(date, 100)
            if not (0 <= yy <= 99 and 1 <= month <= 12):
                raise ValueError(f"Size change {k} date must be a valid YYMM")
            if not 0 <= size <= 255:
                raise ValueError(f"Size change {k} size must be between 0 and 255")
        for k, (date, size) in enumerate(entries):
            struct.pack_into("<H", self._data, self._offset + SCHEDULE_DATE_OFFSET + 2 * k, date)
            self._data[self._offset + SCHEDULE_SIZE_OFFSET + k] = size

    @property
    def upgrade_id(self):
        return self._i16(UPGRADE_OFFSET)

    @property
    def upgrade_name(self):
        return self._aircraft_name(self.upgrade_id)

    def set_aircraft(self, aircraft_id):
        """Change the aircraft type (the editor's "Air Class") to a model of the group's own side.

        Writes only the aircraft id; plane counts and the upgrade target are untouched.
        """
        self._check_aircraft(aircraft_id)
        struct.pack_into("<h", self._data, self._offset + AIRCRAFT_OFFSET, aircraft_id)

    def set_upgrade(self, aircraft_id):
        """Set the upgrade target to a model of the group's own side; writes both stored copies."""
        self._check_aircraft(aircraft_id)
        for pos in (UPGRADE_OFFSET, UPGRADE_COPY_OFFSET):
            struct.pack_into("<h", self._data, self._offset + pos, aircraft_id)

    def _check_aircraft(self, aircraft_id):
        """Raise ValueError unless this is a named aircraft record of the group's side."""
        if isinstance(aircraft_id, bool) or not isinstance(aircraft_id, int):
            raise ValueError("aircraft id must be an integer")
        data = self._save[AIRCRAFT_SECTION].data
        if not 0 < aircraft_id < min(AIRCRAFT_RECORD_COUNT, len(data) // AIRCRAFT_RECORD_SIZE):
            raise ValueError(f"{aircraft_id!r} is not an aircraft")
        start = aircraft_id * AIRCRAFT_RECORD_SIZE
        if not _plain_name(data, start):
            raise ValueError(f"{aircraft_id!r} is not an aircraft")
        if data[start + AIRCRAFT_SIDE_OFFSET] != self._u8(SIDE_OFFSET):
            raise ValueError(f"{aircraft_id} is not an {self.side} aircraft")

    @property
    def planes(self):
        return self._u8(PLANES_OFFSET)

    @property
    def days_to_arrival(self):
        return self._i16(ARRIVAL_DAYS_OFFSET)

    @property
    def pilot_count(self):
        return self._u8(PILOT_COUNT_OFFSET)

    @property
    def arrived(self):
        return self.location_id != 0

    @property
    def base_takes_replacements(self):
        """Whether the group's own base meets the manual's first replacement rule (16.2).

        True when the group is at a base or town with an airfield of size 1 or more holding over
        REPLACEMENT_SUPPLY supplies, False when it is at one that does not, None when it is not at a
        place (not arrived or aboard a ship). The HQ-based rules and the float-plane exception are not
        checked, so False does not prove the group gets no replacements.
        """
        loc = self.location_id
        if not is_place(self._save, loc):
            return None
        base = Base(self._save, loc, "")
        return base.get("airfield") >= REPLACEMENT_AIRFIELD and base.get("supply") > REPLACEMENT_SUPPLY

    @property
    def ready(self):
        return self._i16(READY_OFFSET)

    @property
    def maintenance(self):
        return self._u8(MAINTENANCE_OFFSET)

    @property
    def reserve(self):
        return self._u8(RESERVE_OFFSET)

    @property
    def damaged(self):
        return self._u8(DAMAGED_OFFSET)

    def set_plane_status(self, ready, maintenance, damaged, reserve):
        """Split the group's planes between the four states; the total is unchanged.

        Validates everything before writing. Writes the four count fields, the group's total
        repair time (402) and, in the plane section, only the records whose status changes.
        """
        counts = (ready, maintenance, damaged, reserve)
        if any(isinstance(c, bool) or not isinstance(c, int) for c in counts):
            raise ValueError("Plane counts must be integers")
        if any(c < 0 for c in counts):
            raise ValueError("Plane counts cannot be negative")
        if not self.arrived:
            raise ValueError(f"{self.name} has not arrived")
        total = self.planes
        if sum(counts) != total:
            raise ValueError(f"Ready, maintenance, damaged and reserve must add up to {total}")
        records = self._plane_records()
        if len(records) != total:
            raise ValueError(f"{self.name} has {len(records)} plane records but {total} planes")
        planes = self._save[PLANE_SECTION].data
        room = {PLANE_READY: ready, PLANE_MAINTENANCE: maintenance, PLANE_DAMAGED: damaged, PLANE_RESERVE: reserve}
        old_repair = sum(planes[pos + PLANE_REPAIR_OFFSET] for pos in records)
        surplus = []
        for pos in records:
            status = planes[pos + PLANE_STATUS_OFFSET]
            if room.get(status, 0) > 0:
                room[status] -= 1
            else:
                surplus.append(pos)
        # What is left in room is exactly what the surplus records must become.
        targets = [status for status, n in room.items() for _ in range(n)]
        for pos, status in zip(surplus, targets):
            planes[pos + PLANE_STATUS_OFFSET] = status
            planes[pos + PLANE_DAMAGE_OFFSET], planes[pos + PLANE_REPAIR_OFFSET] = PLANE_NEW_STATE[status]
        # Apply the change in the sum rather than the sum itself: a few groups in real saves
        # (9 in the test save) have a stored total that is off from their records.
        new_repair = sum(planes[pos + PLANE_REPAIR_OFFSET] for pos in records)
        repair = max(0, self._i16(REPAIR_OFFSET) + new_repair - old_repair)
        struct.pack_into("<h", self._data, self._offset + REPAIR_OFFSET, repair)
        struct.pack_into("<h", self._data, self._offset + READY_OFFSET, ready)
        self._data[self._offset + MAINTENANCE_OFFSET] = maintenance
        self._data[self._offset + RESERVE_OFFSET] = reserve
        self._data[self._offset + DAMAGED_OFFSET] = damaged

    def set_plane_total(self, total):
        """Change the group's number of planes; the aircraft pool is not touched.

        Raising needs total <= max_size (lowering is always allowed) and adds ready planes copied
        from a ready plane of the group (else any plane of the group, else a plane of the same model
        anywhere). New records go in never-used slots, after the last record with any data, and are
        prepended to the group's chain. Lowering removes damaged, then maintenance, then reserve,
        then ready planes; within a status, in chain order (newest first). A removed plane is
        unlinked, its pilot's assignment (pilot 28) and any plane 172 reference are cleared and its
        record is zeroed. Validates everything before writing; the group's counts and repair time
        (adjusted by the change in the planes' summed repair time) are updated.
        """
        if isinstance(total, bool) or not isinstance(total, int):
            raise ValueError("Plane total must be an integer")
        if total < 0:
            raise ValueError("Plane total cannot be negative")
        if not self.arrived:
            raise ValueError(f"{self.name} has not arrived")
        old_total = self.planes
        if total > old_total and total > self._u8(MAX_SIZE_OFFSET):
            raise ValueError(f"{self.name} has a maximum size of {self._u8(MAX_SIZE_OFFSET)}")
        if total > 255:
            raise ValueError("Plane total cannot exceed 255")
        records = self._plane_records()
        if len(records) != old_total:
            raise ValueError(f"{self.name} has {len(records)} plane records but {old_total} planes")
        if total == old_total:
            return
        planes = self._save[PLANE_SECTION].data
        limit = min(PLANE_RECORD_COUNT, len(planes) // PLANE_RECORD_SIZE, 0x10000)
        chain = self._plane_chain(planes, limit)
        if sorted(chain) != sorted(pos // PLANE_RECORD_SIZE for pos in records):
            raise ValueError(f"{self.name}'s plane chain does not match its plane records")
        size = PLANE_RECORD_SIZE
        status_of = lambda i: planes[i * size + PLANE_STATUS_OFFSET]
        old_repair = sum(planes[i * size + PLANE_REPAIR_OFFSET] for i in chain)
        new_records, victims = {}, []
        if total > old_total:
            need = total - old_total
            first = (len(bytes(planes[:limit * size]).rstrip(b"\0")) - 1) // size + 1
            slots = list(range(max(first, 1), limit))
            if len(slots) < need:
                raise ValueError("The plane section has no free plane records")
            template = self._plane_template(planes, chain, limit)
            for index in slots[:need]:
                record = bytearray(planes[template * size:(template + 1) * size])
                struct.pack_into("<h", record, PLANE_GROUP_OFFSET, self.id)
                record[PLANE_STATUS_OFFSET] = PLANE_READY
                record[PLANE_DAMAGE_OFFSET], record[PLANE_REPAIR_OFFSET] = PLANE_NEW_STATE[PLANE_READY]
                for pos in (PLANE_PILOT_OFFSET, PLANE_PEER_OFFSET, PLANE_FREED_OFFSET):
                    record[pos:pos + 2] = b"\0\0"
                new_records[index] = record
            order = sorted(new_records, reverse=True) + chain
        else:
            for status in (PLANE_DAMAGED, PLANE_MAINTENANCE, PLANE_RESERVE, PLANE_READY):
                victims += [i for i in chain if status_of(i) == status]
            victims = victims[:old_total - total]
            order = [i for i in chain if i not in victims]
        # Everything is valid; write.
        for index, record in new_records.items():
            planes[index * size:(index + 1) * size] = record
        if victims:
            self._unreference_planes(set(victims), chain)
            for i in victims:
                planes[i * size:(i + 1) * size] = bytes(size)
        # Rewriting every link also covers the head and predecessors of removed planes.
        struct.pack_into("<H", self._data, self._offset + GROUP_CHAIN_OFFSET, order[0] if order else 0)
        for i, nxt in zip(order, order[1:] + [0]):
            struct.pack_into("<H", planes, i * size + PLANE_NEXT_OFFSET, nxt)
        counts = {PLANE_READY: 0, PLANE_MAINTENANCE: 0, PLANE_DAMAGED: 0, PLANE_RESERVE: 0}
        for i in order:
            if status_of(i) in counts:
                counts[status_of(i)] += 1
        new_repair = sum(planes[i * size + PLANE_REPAIR_OFFSET] for i in order)
        repair = max(0, self._i16(REPAIR_OFFSET) + new_repair - old_repair)
        struct.pack_into("<h", self._data, self._offset + REPAIR_OFFSET, repair)
        struct.pack_into("<h", self._data, self._offset + READY_OFFSET, counts[PLANE_READY])
        self._data[self._offset + MAINTENANCE_OFFSET] = counts[PLANE_MAINTENANCE]
        self._data[self._offset + RESERVE_OFFSET] = counts[PLANE_RESERVE]
        self._data[self._offset + DAMAGED_OFFSET] = counts[PLANE_DAMAGED]
        self._data[self._offset + PLANES_OFFSET] = total

    def _plane_chain(self, planes, limit):
        """Plane record indexes in chain order (group 252, then each plane's 176); ValueError if broken."""
        chain, seen = [], set()
        index = struct.unpack_from("<H", self._data, self._offset + GROUP_CHAIN_OFFSET)[0]
        while index:
            if index >= limit or index in seen:
                raise ValueError(f"{self.name}'s plane chain is broken")
            seen.add(index)
            chain.append(index)
            index = struct.unpack_from("<H", planes, index * PLANE_RECORD_SIZE + PLANE_NEXT_OFFSET)[0]
        return chain

    def _plane_template(self, planes, chain, limit):
        """Index of the plane record to copy for a new plane."""
        size = PLANE_RECORD_SIZE
        for i in chain:
            if planes[i * size + PLANE_STATUS_OFFSET] == PLANE_READY:
                return i
        if chain:
            return chain[0]
        aircraft = self._i16(AIRCRAFT_OFFSET)
        fallback = None
        for i in range(1, limit):
            pos = i * size
            if (planes[pos + PLANE_GROUP_OFFSET] or planes[pos + PLANE_GROUP_OFFSET + 1]) \
                    and struct.unpack_from("<H", planes, pos)[0] == aircraft:
                if planes[pos + PLANE_STATUS_OFFSET] == PLANE_READY:
                    return i
                if fallback is None:
                    fallback = i
        if fallback is None:
            raise ValueError("There is no plane of this model to copy")
        return fallback

    def _unreference_planes(self, victims, chain):
        """Clear pilot 28 and plane 172 links that point at the planes about to be removed."""
        pilots = self._save[PILOT_SECTION].data
        for p in range(min(PILOT_RECORD_COUNT, len(pilots) // PILOT_RECORD_SIZE)):
            pos = p * PILOT_RECORD_SIZE + PILOT_PLANE_OFFSET
            if struct.unpack_from("<H", pilots, pos)[0] in victims:
                pilots[pos:pos + 2] = b"\0\0"
        planes = self._save[PLANE_SECTION].data
        for i in chain:
            pos = i * PLANE_RECORD_SIZE + PLANE_PEER_OFFSET
            if struct.unpack_from("<H", planes, pos)[0] in victims:
                planes[pos:pos + 2] = b"\0\0"

    def _plane_records(self):
        """Byte offsets of this group's records in the plane section, in record order."""
        data = self._save[PLANE_SECTION].data
        count = min(PLANE_RECORD_COUNT, len(data) // PLANE_RECORD_SIZE)
        end = count * PLANE_RECORD_SIZE
        low = data[PLANE_GROUP_OFFSET:end:PLANE_RECORD_SIZE]
        high = data[PLANE_GROUP_OFFSET + 1:end:PLANE_RECORD_SIZE]
        want_low, want_high = self.id & 0xFF, (self.id >> 8) & 0xFF
        return [i * PLANE_RECORD_SIZE for i, (a, b) in enumerate(zip(low, high))
                if a == want_low and b == want_high]

    @property
    def avg_repair_time(self):
        """The game's "Av. repair time": the group's repair total over its maintenance + damaged planes (floored)."""
        needing = self.maintenance + self.damaged
        return max(0, self._i16(REPAIR_OFFSET)) // needing if needing else 0

    def _plane_ids(self):
        """Plane record indexes in chain order; ValueError if the group has not arrived or its chain is broken."""
        if not self.arrived:
            raise ValueError(f"{self.name} has not arrived")
        planes = self._save[PLANE_SECTION].data
        limit = min(PLANE_RECORD_COUNT, len(planes) // PLANE_RECORD_SIZE, 0x10000)
        chain = self._plane_chain(planes, limit)
        if sorted(chain) != sorted(pos // PLANE_RECORD_SIZE for pos in self._plane_records()):
            raise ValueError(f"{self.name}'s plane chain does not match its plane records")
        return chain

    def plane_list(self):
        """The group's planes in the order of the game's Planes screen.

        Maintenance and damaged planes come first, longest est delay first; the others follow in
        reverse chain order. Raises ValueError for a group that has not arrived or has a broken chain.
        """
        chain = self._plane_ids()[::-1]
        out = [Plane(self._save, i) for i in chain]
        needing = sorted((p for p in out if p.status in (PLANE_MAINTENANCE, PLANE_DAMAGED)),
                         key=lambda p: -p.delay)
        return needing + [p for p in out if p.status not in (PLANE_MAINTENANCE, PLANE_DAMAGED)]

    def _select_planes(self, ids):
        """Plane views for ids (each must belong to the group), without repeats, in the given order."""
        members = set(self._plane_ids())
        out, seen = [], set()
        for i in ids:
            if isinstance(i, bool) or not isinstance(i, int) or i not in members:
                raise ValueError(f"Plane {i} does not belong to {self.name}")
            if i not in seen:
                seen.add(i)
                out.append(Plane(self._save, i))
        return out

    def _add_repair(self, change):
        repair = max(0, self._i16(REPAIR_OFFSET) + change)
        struct.pack_into("<h", self._data, self._offset + REPAIR_OFFSET, repair)

    def edit_planes(self, ids, damage=None, delay=None, fatigue=None):
        """Set damage (0-99), est delay (0-255 days) and/or fatigue (0-99) on the given planes.

        None leaves a field unchanged. A delay above 0 is only allowed on Maintenance and Damaged
        planes. Everything is validated before anything is written; the group's repair time (402)
        moves by the change in the planes' summed delays.
        """
        selected = self._select_planes(ids)
        for name, value, high in (("Damage", damage, 99), ("Est delay", delay, 255), ("Fatigue", fatigue, 99)):
            if value is None:
                continue
            if isinstance(value, bool) or not isinstance(value, int):
                raise ValueError(f"{name} must be an integer")
            if not 0 <= value <= high:
                raise ValueError(f"{name} must be between 0 and {high}")
        if delay:
            for p in selected:
                if p.status not in (PLANE_MAINTENANCE, PLANE_DAMAGED):
                    raise ValueError(f"Plane {p.id} is {p.status_label}; only Maintenance or Damaged planes can have a delay")
        change = 0
        for p in selected:
            if damage is not None:
                p._data[p._offset + PLANE_DAMAGE_OFFSET] = damage
            if delay is not None:
                change += delay - p.delay
                p._data[p._offset + PLANE_REPAIR_OFFSET] = delay
            if fatigue is not None:
                p._data[p._offset + PLANE_FATIGUE_OFFSET] = fatigue
        if change:
            self._add_repair(change)

    def bulk_plane_fatigue(self, ids, mode, amount):
        """Change the fatigue of the given planes (modes as FATIGUE_BULK_MODES); return how many changed."""
        selected = self._select_planes(ids)
        _check_fatigue_bulk(mode, amount)
        count = 0
        for p in selected:
            new = _bulk_fatigue_value(p.fatigue, mode, amount)
            if new != p.fatigue:
                p._data[p._offset + PLANE_FATIGUE_OFFSET] = new
                count += 1
        return count

    def repair_planes_now(self, ids):
        """Make the given Maintenance/Damaged planes Ready (damage 0, delay 0); return how many.

        Other planes in ids are skipped. The group's counts are updated and its repair time (402) moves
        by the change in the planes' summed delays.
        """
        todo = [p for p in self._select_planes(ids) if p.status in (PLANE_MAINTENANCE, PLANE_DAMAGED)]
        # Counts are worked out before any write and floored at 0: a stored count can be lower than the records
        # say, and a byte going negative half way through would leave the group partly changed.
        maintenance = max(0, self.maintenance - sum(1 for p in todo if p.status == PLANE_MAINTENANCE))
        damaged = max(0, self.damaged - sum(1 for p in todo if p.status == PLANE_DAMAGED))
        self._data[self._offset + MAINTENANCE_OFFSET] = maintenance
        self._data[self._offset + DAMAGED_OFFSET] = damaged
        change = 0
        for p in todo:
            change -= p.delay
            p._data[p._offset + PLANE_STATUS_OFFSET] = PLANE_READY
            p._data[p._offset + PLANE_DAMAGE_OFFSET] = 0
            p._data[p._offset + PLANE_REPAIR_OFFSET] = 0
        if todo:
            struct.pack_into("<h", self._data, self._offset + READY_OFFSET, self.ready + len(todo))
            self._add_repair(change)
        return len(todo)

    def clear_plane_damage(self, ids):
        """Set damage to 0 on the given Ready/Reserve planes; return how many changed. Status is unchanged."""
        count = 0
        for p in self._select_planes(ids):
            if p.status in (PLANE_READY, PLANE_RESERVE) and p.damage:
                p._data[p._offset + PLANE_DAMAGE_OFFSET] = 0
                count += 1
        return count

    def repair_all(self):
        """Move maintenance and damaged planes into ready; reserve is unchanged."""
        if not self.arrived:
            raise ValueError(f"{self.name} has not arrived")
        if self.maintenance == 0 and self.damaged == 0:
            return
        self.set_plane_status(self.ready + self.maintenance + self.damaged, 0, 0, self.reserve)


class Plane:
    """One record of the plane section; `id` is the record index."""

    def __init__(self, save, plane_id):
        self.id = plane_id
        self._data = save[PLANE_SECTION].data
        self._offset = plane_id * PLANE_RECORD_SIZE

    @property
    def status(self):
        return self._data[self._offset + PLANE_STATUS_OFFSET]

    @property
    def status_label(self):
        return PLANE_STATUS_LABELS.get(self.status, f"Status {self.status}")

    @property
    def damage(self):
        return self._data[self._offset + PLANE_DAMAGE_OFFSET]

    @property
    def delay(self):
        """Est delay in days."""
        return self._data[self._offset + PLANE_REPAIR_OFFSET]

    @property
    def fatigue(self):
        return self._data[self._offset + PLANE_FATIGUE_OFFSET]


class Pilot(Record):
    section, record_size, fields = PILOT_SECTION, PILOT_RECORD_SIZE, PILOT_FIELDS

    def _mirror(self, field):
        if field.name.startswith("skill_"):
            return field.offset - SKILL_OFFSET + SKILL_MIRROR_OFFSET
        return None

    @property
    def group_id(self):
        return self._i16(PILOT_GROUP_OFFSET)

    @property
    def age(self):
        return self._u8(PILOT_AGE_OFFSET)

    @property
    def status(self):
        return self._u8(PILOT_STATUS_OFFSET)

    @property
    def status_label(self):
        return PILOT_STATUS_LABELS.get(self.status, f"Status {self.status}")

    @property
    def delay(self):
        return struct.unpack_from("<H", self._data, self._offset + PILOT_DELAY_OFFSET)[0]

    @property
    def kills(self):
        return struct.unpack_from("<H", self._data, self._offset + PILOT_KILLS_OFFSET)[0]

    @property
    def joined(self):
        """Active and already with the group: the pilots the game lists and counts."""
        return self.status == 1 and self.delay == 0


class Leader(Record):
    section, record_size, fields = LEADER_SECTION, LEADER_RECORD_SIZE, LEADER_FIELDS

    @property
    def rank_code(self):
        """Rank code; the text is `leaders.rank_label`."""
        return self._u8(LEADER_RANK_OFFSET)


def list_airgroups(save):
    data = save[GROUP_SECTION].data
    out = []
    for group_id in range(min(GROUP_RECORD_COUNT, len(data) // GROUP_RECORD_SIZE)):
        start = group_id * GROUP_RECORD_SIZE
        name = decode_name(data[start:start + NAME_SIZE])
        if name:
            out.append(AirGroup(save, group_id, name))
    return out


def pilots_by_group(save):
    """{group id: [Pilot, ...]} for every named pilot, built in one scan of the table."""
    data = save[PILOT_SECTION].data
    index = {}
    for pilot_id in range(min(PILOT_RECORD_COUNT, len(data) // PILOT_RECORD_SIZE)):
        start = pilot_id * PILOT_RECORD_SIZE
        if data[start] == 0:
            continue
        name = _plain_name(data, start)
        if name:
            group = struct.unpack_from("<h", data, start + PILOT_GROUP_OFFSET)[0]
            index.setdefault(group, []).append(Pilot(save, pilot_id, name))
    return index


def bulk_edit_pilots(pilots, field_names, mode, amount):
    """Apply one change to the named pilot fields of every pilot; return how many pilots changed.

    mode "set" writes amount, "raise" lifts values below amount (never lowers) and "add" adds amount
    (negative lowers), clamped to the field's range. All new values are checked before anything is written.
    """
    if mode not in BULK_MODES:
        raise ValueError(f"unknown bulk edit mode {mode!r}")
    if isinstance(amount, bool) or not isinstance(amount, int):
        raise ValueError("Amount must be an integer")
    low, high = (-99, 99) if mode == "add" else (0, 99)
    if not low <= amount <= high:
        raise ValueError(f"Amount must be between {low} and {high}")
    plan = []
    for pilot in pilots:
        values = {}
        for name in field_names:
            f = pilot._field(name)
            current = pilot.get(name)
            if mode == "set":
                new = amount
            elif mode == "raise":
                new = max(current, amount)
            else:
                new = min(max(current + amount, f.min), f.max)
            if new != current:
                values[name] = new
        if values:
            plan.append((pilot, values))
    for pilot, values in plan:
        pilot.set_many(values)
    return len(plan)


def _check_fatigue_bulk(mode, amount):
    if mode not in FATIGUE_BULK_MODES:
        raise ValueError(f"unknown fatigue edit mode {mode!r}")
    if isinstance(amount, bool) or not isinstance(amount, int):
        raise ValueError("Amount must be an integer")
    if not 0 <= amount <= 99:
        raise ValueError("Amount must be between 0 and 99")


def _bulk_fatigue_value(current, mode, amount):
    if mode == "set":
        return amount
    if mode == "lower":
        return min(current, amount)
    return max(current - amount, 0)


def bulk_edit_fatigue(pilots, mode, amount):
    """Apply one fatigue change to every pilot; return how many pilots changed.

    mode "set" writes amount, "lower" caps fatigue at amount (never raises) and "subtract" removes amount,
    flooring at 0. All new values are checked before anything is written.
    """
    _check_fatigue_bulk(mode, amount)
    plan = []
    for pilot in pilots:
        current = pilot.get("fatigue")
        new = _bulk_fatigue_value(current, mode, amount)
        if new != current:
            plan.append((pilot, {"fatigue": new}))
    for pilot, values in plan:
        pilot.set_many(values)
    return len(plan)


def get_leader(save, leader_id):
    """The commander with this id, or None for 0, an out-of-range id or an unnamed record."""
    data = save[LEADER_SECTION].data
    if not 0 < leader_id < min(LEADER_RECORD_COUNT, len(data) // LEADER_RECORD_SIZE):
        return None
    name = _plain_name(data, leader_id * LEADER_RECORD_SIZE)
    return Leader(save, leader_id, name) if name else None
