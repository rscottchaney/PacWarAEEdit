# WitP:AE base editor

A small savegame editor for War in the Pacific: Admiral's Edition, focused on
bases. Python 3.8+, standard library only (tkinter for the GUI).

## Run

    python witpae_editor.py [path\to\save.pws]

File > Open defaults to `..\SAVE`. Pick a base, edit its fields, press Apply
(edited rows are highlighted), then File > Save As. Saving over an existing
file asks first and copies the old file to `<name>.bak`. The open file's name is in the window title. The save title
can also be edited (under 1000 bytes, latin-1) in File > Save properties, which also shows the full path and the
key variant.

In any record form, Enter in a field does the same as that form's Apply button. A field you have typed in but not
applied turns yellow. The window title starts with `*` and shows how many records were changed since the last
save, for example `*wpae059.pws (3 records changed)`. Save As, closing the window and opening another save warn
about typed values that have not been applied.
Esc in a field of a record form puts every typed, unapplied field of that form back to its text.

Shortcuts: Ctrl+O open, Ctrl+S save as, Alt+Left back, Ctrl+F focus the search box of the page on show (Reports and
Air Groups: of the visible sub-page, when it has one), Ctrl+1 to Ctrl+9 the first nine tabs (Bases to Reports). A
dagger (†) after a detail panel label marks a field that has not yet been checked in the game; hover it for the note.
Fields the editor cannot change are shown as plain text or greyed entries. A detail panel with nothing selected
shows a grey "Select ..." message. The Aircraft list has an Active only box too: it hides the models dimmed because
they are not yet available at the game date. Big supply and fuel amounts in the Bases list have thousands separators.

Following references: a blue, underlined value in a detail panel (hand cursor) and a linked cell in a list
(hand cursor too) jump to the record it names, in its own tab, when you click the value or double-click the cell.
Alt+Left goes back to where you were, up to 50 jumps. Linked list cells: Ships (Class, Location), Task Forces
(Location when in port, Destination, Flagship), Air Groups (Aircraft, Location) and Land Units (HQ, Location). Linked
detail values: ship Class, Current base and Task force; task force Location, Home port, Destination and its ship
list (double-click); air group Aircraft, Upgrade to, Commander, Location, Parent group and Returns as; land unit HQ,
Location and Commander; the air group and land unit commander names; aircraft Upgrade. A jump clears a search, side
or Active only filter only when it hides the record.

PBEM games (title starting with `(PBEM)` when loaded) can be browsed, but saving them is
refused, even after a retitle, because an edited copy would desynchronise the other player.

Small and high-DPI screens: the window shrinks to fit the screen's work area at start-up. On the list and detail tabs
(Bases, Aircraft, Ship Classes, Ships, Task Forces, Air Groups, Land Units, Leaders) the detail panel on the right
scrolls (scrollbar or mouse wheel) when the window is too short for it, and the divider between the list and the panel
can be dragged. The editor declares itself DPI aware on Windows, so 150% and 200% display scaling give a sharp window,
with wider table columns and taller rows to match; the map and chart images are not scaled.

Tests: `python -m unittest discover -s tests -v`

## Fields

| Field | Status |
|---|---|
| Supply, Fuel, Resource storage, Oil storage, Port size, Airfield size, Forts | verified in-game, editable |
| Port max, Airfield max (the bracketed sizes) | values verified in-game, editable |
| Fuel requested, Value to Japan/Allies multipliers, Port damage, Airfield runway/service damage | verified in-game, editable |
| Build/expand switches (Port, Airfield, Forts; off writes 0, on restores the saved value as the game does) | verified in-game, editable |
| Stockpile Yes/No switches (Supply, Fuel, Resources, Oil; one bitfield byte, other bits preserved) | verified in-game, editable |
| Factories (per base, 20 slots: size, damage, production Yes/No, repair Yes/No; production cannot be switched off for Oil, Resources, Manpower, Repair Shipyard, Light Industry) | verified, editable |
| Factory Keep/Upgd switch (aircraft and engine factories) and aircraft availability date | verified in-game; switch editable, date display only |
| Factory model (aircraft factories): the "Model" box under the factory table lists the aircraft models of the same side as the factory's current model, shown as `name (#id)`; "Set model" writes the new type (2000 + aircraft id) to both the type array (offset 136 + 2 x slot) and the original-type array (336 + 2 x slot) and keeps size, damage and the switches. Refused for industry and engine factories, for a model of the other side, for the model it already builds and for a missing model. In the game only the Japanese player can convert factories and the game damages a factory when it converts; the editor does not damage it | not yet tested in-game |
| Supply cap (the "max" on the base screen), Garrison required (Allied) | values verified against game screens, editable (edit not yet tested in-game) |
| Garrison required (Japanese) | unverified (not yet checked on a Japanese-held base), editable |
| Supply required, Aviation support, Ships in port, Aircraft at base | verified, display only (recalculated by the game) |
| Supply shortage: bases, towns and minor places whose supply is below supply required are listed in red with the Supply cell reading "have / required" (e.g. 568 / 1531; the column still sorts on supply), as land units are | display only; uses the stored requirement, so it updates when supply is edited |

Towns are listed in the Bases tab too (Type column) and edited the same way, except
that towns have no port, so Port size, Port max, Port damage and the Port build
switch are read-only for them.

Minor places (Type "Minor", for example Kofu, Corunna Downs, Sholapur) are listed
too. Their Supply, Fuel, Resource and Oil storage, Forts, value multipliers, supply
cap, garrison, stockpile switches and factories are editable. They have no port or
airfield, so every port and airfield field (size, max, damage) and the Port and
Airfield build switches are read-only for them. Edits to minor places are not yet
tested in-game. Minor places are not move destinations for units, air groups or
task forces.

Name, side and hex coordinates are read-only. The field table is in
`witpae/bases.py`; adding a field is one line.

## Aircraft

The Aircraft tab lists the aircraft table (section 0x20) with search and
sortable columns. Several models share a name (one per nation), so always check
the ID. Edits use the same Apply button, row highlight and Save As as bases.
Models whose "from" availability date is after the game date are dimmed (the
"to" date is not a retirement date, so it is ignored).

| Field | Status |
|---|---|
| Max speed, Cruise speed, Climb, Maneuver, Armor, Durability, Load | verified in-game, editable |
| Production rate, In pool (side-wide aircraft pool) | verified in-game for Allied models, editable. The pool and used tables hold a (Japan, Allies) pair per model and each model reads its own side's half; Japanese values are not yet checked in-game |
| Used, produced last turn, produced this month | verified in-game, read-only |
| Max altitude | verified in-game, editable |
| Max range (hexes, miles) | verified in-game, editable |
| Normal/extended radius and the drop-tank variants of max range and radii (hexes, miles; stored and shown independently, 0/0 = none) | values verified as displayed, editable |
| Endurance (the game ignores the stored value and calculates it from range and cruise speed) | calculated, read-only |
| Available from / to, entered as `m/yy` like the game database ("12/41"); `0/0` or `-` means no date (many records store it for "to") | verified in-game, editable |
| Carrier capable (one bit of a flag byte, other bits preserved) | verified in-game, editable |
| Type: Fighter and Dive Bomber verified; other labels are guesses and end in `?` | read-only |
| Nation: IJA, IJN, USN, USA, NZ verified; USMC (6), CW (15, Commonwealth) and Phil (16, Philippines) named from the game; other labels are guesses and end in `?`; unknown codes show the number | read-only |
| Weapons (max load and reduced load: name, count, facing F/TR/C/XT), gun value, maneuver modifiers per altitude band | verified, read-only |
| Engines: the engine is weapon slot 9, a device id (i16 at offset 60) and a count (u8 at offset 100; the reduced-load copies at 80 and 120 are not used). Japanese models name a specific engine device (A6M2 Zero: 1 x Nakajima Ha-35; Ki-21-Ic Sally: 2 x Nakajima Ha-5), Allied models use the generic device 1852 "Engine" and show "2 engines" | read-only |
| Picture number (u16 at 26): the model's side-view picture, counted from 1, see below | verified (I-15-III, B5N2 Kate, Spitfire PR.IV, P-38G, PBY-5 checked against neighbouring tiles), read-only. Versions before 2026-11-08 showed tile n instead of n - 1, so most models showed the next picture on the sheet: often a close variant, sometimes a BLANK placeholder |
| Upgrade (u16 at 192: the model it upgrades to; its own id or 0 means none, shown as `-`) | checked on a few models (SBD-3 -> SBD-5, P-38G -> P-38H, A6M2 Zero -> A6M2 Sen Baku; P-40E has none), labelled unverified, read-only. Earlier versions read offset 26 here, which is the picture number, so they showed unrelated models (the A6M2 Zero "upgraded" to a B-25D) |

The top of the detail pane shows the model's side-view picture (150 x 60), and the buttons "Compare as A" and
"Compare as B" send the selected model to the Aircraft comparison report.

Pictures are not part of the editor and not stored in saves: they are read at run time from the game's ART
folder, `A_PlaneSide.bmp` (Allied) and `J_PlaneSide.bmp` (Japanese), uncompressed 24-bit BMP sheets of 150 x 60
tiles, 4 per row. Picture numbers count from 1: picture n is tile n - 1, at x = ((n - 1) % 4) x 150,
y = ((n - 1) // 4) x 60, and 0 means no picture.
The editor looks for the ART folder next to the folder of the loaded save (`<game>\ART` for `<game>\SAVE`), then
next to the editor (`<game>\SaveEditor`). Without one, the picture area says "No picture" and nothing else
changes. The code is in `witpae/planeart.py`.

The field table is in `witpae/aircraft.py`.

## Ship Classes

The Ship Classes tab lists the ship class table (section 0x1B). Several records share
a name because they are refit stages of one class (Lexington is #674 to #679),
so check the ID and date.

| Field | Status |
|---|---|
| Fuel, Endurance, Speed, Cruise speed, Maneuver, Durability, Belt/Deck/Tower armor | verified in-game, editable |
| Aircraft capacity (was "Capacity"), Troop capacity, Cargo capacity, Fuel/oil capacity | values verified against game screens, editable (edit not yet tested in-game) |
| Weapon and electronics slots: Num, Face (F, C, R, RS, LS, A; other codes are kept as numbers), Mount, Armor, Ammo | verified in-game, editable per slot (Apply weapon); the device itself is read-only |
| Type (abbreviations from the game executable; 15 is E, Escort, confirmed in game; DE, TB, PG, LB are guesses ending in `?`) | read-only |
| Nation (shared with aircraft) | read-only |
| Displacement, refit date (`m/yy`) | unverified, read-only |

The field table is in `witpae/ships.py`. Nation labels in `witpae/nations.py`
are verified except China and India, which end in `?`.

## Ships

The Ships tab lists the ships in play (section 0x08, one record per ship, indexed
by ship id; records with an empty name are unused). Ships that have not arrived
(days to arrival not 0: reinforcements, and sunk ships) are dimmed; "Active only" hides them. Search by name and
filter by
side; the side comes from the ship's nation (IJA and IJN are Japanese, all
others Allied). The Location column shows the current base, `TF n` for a ship at
sea in a task force, or `at sea`. Offsets were mapped against game screens;
edits have not been tested in-game yet, so try them on a copy.

| Field | Status |
|---|---|
| Experience (day, night), 0..99 | values verified against game screens, edit not yet verified in-game |
| Fuel, 0..32767 | verified in-game (edit) |
| Fires, system damage, flotation damage, major flotation damage, engine damage, major engine damage (0..99) | values verified against game screens; clearing system and engine damage verified in-game, other edits not yet |
| Major flotation damage cannot exceed flotation damage, nor major engine damage engine damage; checked on the final values of an Apply and only when the apply changes that pair (existing ships may already break it, for example sinking ships) | rule enforced by the editor |
| Repair all (sets fires and all six damage values to 0; writes nothing when there is no damage) | verified in-game (through the Task Forces tab's Repair all) |
| Weapon and electronics slots: Num and Ammo (0..999), only slots that hold a device | values verified against game screens, edit not yet verified in-game |
| Weapon device, Face, Mount, Armor | read-only |
| Nation, class (name and type from the ship class table), current base, task force, days to arrival | read-only |
| AA and ASW list columns, the ship screen's Anti-Aircraft and Anti-Submarine ratings from the ship's own weapon slots. AA: effect x num over AA Rocket, Flak and DP Gun slots, halved, an odd sum rounded down (damaged mounts are not subtracted). ASW: the num of ASW (type 20) slots; 0 is "None" on the game screen | read-only; verified against game screens (Chicago AA 282, ASW None; Sims AA 140, ASW 4; Bagley AA 147 from 295, ASW 2); effect of damaged mounts not yet checked |
| Task force and port moves ("Move to" on the ship form): TF to another TF, TF to a port, port to a TF, port to port. Rules: the destination must be on the ship's side and, except for a move to a port, in the same hex (a ship in a TF can also go to a far port, see the Task Forces tab); a TF moves only to a TF that has ships; a TF ship goes to a base or town of its side in the TF's hex, or to a port (size 1 or more) of its side in another hex (no dropping ships at sea; the far move is not yet verified in game); a docked ship joins only a TF in its port's hex, but can go to any port (port size 1 or more) of its side anywhere on the map: the ship record holds no map position, so only its base (u16 at 60) and the two port chains change; the ports in its hex are listed first, then the others by name with port size and hex. Refused: the last ship of a TF, ships that have not arrived, ships in no TF or port, moving to where the ship already is, a port move to a place without a port, and any save whose ship chains are inconsistent (nothing is written). A TF takes the ship in ascending ship-id order and a port at the end; if the moved ship was the flagship of its old TF, the TF's new last ship becomes flagship. | layout mapped from in-game saves; editor moves verified in-game (TF to TF, TF to port with the flagship, port to TF; post-turn not yet checked; port to port verified in game) |

The field table is in `witpae/shiprecords.py`; the chain logic for moves is in `witpae/taskforces.py`.

## Task Forces

The Task Forces tab lists every task force that has ships (location records of
type 12 from section 0x13, with a row in the TF table, section 0x46). Search by
name and filter by side (taken from the TF's ships). The Location column shows
the name of the base or town in the TF's hex as `<name> (in port)`, else
`at sea x,y`; the Mission and Destination columns show its orders. Select a TF to see its ships in chain order with their fuel
(current/class maximum), system, flotation and engine damage and fires; the
flagship is marked. Any edit highlights the TF row and the affected ships in the
Ships tab.

| Feature | Status |
|---|---|
| TF list and ship grid | read-only data |
| Flagship (combobox and Set flagship; u16 at offset 44 of the TF table row) | verified in-game |
| Move the selected ship ("Move to" and Add ship from port) | verified in-game, same rules as the Ships tab moves; Add ship from port offers ships docked at the base in the TF's hex that may join |
| Ship to a far port: a ship in a TF can also go to any base or town of its side with port size 1 or more, in any hex (the Move list shows them after the same-hex entries, by name, as `Name (port N, hex x,y)`). The write is the same as a TF to port move in the same hex: the ship's TF and base fields, both chains and counts, and the flagship if it was the flagship; the ship has no position of its own, so carrier air groups (location = ship id + 18000) and embarked land units follow it without being touched. The last ship of a TF and the other refusals above still apply | not yet verified in game |
| Move task force to (box with the ports of the TF's side, or typed coordinates `112,44`; Enter moves; `taskforces.move_task_force`): the whole TF goes to a sea hex (`pwhexe.dat` byte 30 of 0 or 1) or to a coastal base or town of its side. Writes the hex (i16 at 36 and 38 of the location record) and the map position (`mapview.hex_to_pixel` + (6, 5), two i32 in the index section 0x12), and leaves the TF stopped with no orders as the game stores such a TF: destination (u16 at 56 and 58 of the TF row), route length (320) and the location record's destination (u16 at 660) are 0, and its destination hexes (662/664 and 760/762) are its own hex. The home port, mission and order flag bytes (8, 322, 490) are kept. Ships, carrier air groups and embarked land units follow the TF and are not touched; the ships are not docked at a port (the TF just sits in the port's hex). Refused: a land-only or off-map hex, an inland base, a place of the other side, the TF's current hex, a TF with no ships; without `pwhexe.dat` the row says so and refuses | not yet verified in game |
| Repair all ships (clears fires and damage of every ship; ships without damage are untouched) | verified in-game |
| Refuel all ships (sets each ship's fuel to its class's fuel; never lowers fuel, ships already full are untouched) | verified in-game |
| Mission (combobox `NN - label` and Set; u8 at offset 349 of the TF table row, only that byte changes). Codes: 1 Air Combat, 2 Surface Combat, 3 Bombardment?, 4 Fast Transport?, 5 Transport, 6 Replenishment, 7 Mine Laying?, 8 Sub Patrol, 9 Sub Minelaying?, 10 Sub Transport?, 11 Cargo, 12 Barge, 13 Air Transport, 14 CV Escort?, 15 Amphibious, 16 ASW Combat, 17 PT Boat, 18 Tanker, 19 Mine Sweeping?, 20 Landing Craft?, 21 Midget Submarine, 22 Support, 23 Local Minesweeper, 24 Midget Sub Carrier, 25 Follow?. A "?" marks a code whose label was not seen in a game save. A stored code outside 1..25 is shown as its number and kept | verified in-game |
| Home port (combobox of the bases and towns of the TF's side that have a port, and Set; u16 at 54, plus the flag bits the game sets with it at 8, 322 and 490) | verified in-game |
| Destination (a text filter, a combobox of every base and town of either side, and Set; refused for the place in the TF's own hex). The editor writes a two-hex route (the TF's hex, then the destination's) and the game plans the real path itself | verified in-game, with a docked TF and a TF at sea |

The model functions are in `witpae/taskforces.py` (`set_flagship`, `set_mission`, `set_home_port`, `set_destination`, `repair_task_force`, `refuel_task_force`, `move_ship`).

## Air Groups

The Air Groups tab lists the air group table (section 0x14; the ID is the group
number shown in the game). Select a group to edit it, its pilots (section
0x16) and its commander (section 0x15). Groups that have not arrived are
dimmed; "Active only" hides them. Editing a pilot or commander
highlights the group row. The Side filter uses the group's side byte
(offset 26), so groups aboard ships or not yet arrived are filtered too.
The Pilots column counts the group's joined pilots (active and delay 0, the ones
the game lists); Gap is planes minus joined pilots (positive: planes without a
pilot, negative: spare pilots). Sort by Gap
to find the groups shortest of pilots. Base repl is Yes when the group's own
base passes the manual's first rule for replacement aircraft (section 16.2: an
airfield of size 1 or more and over 20,000 supplies), No when it does not, and
blank for groups aboard ships or not arrived. Only that rule is checked: a group
marked No can still get replacements through its HQ or command HQ base when that
base is within transfer range and has over 20,000 supplies.

| Field | Status |
|---|---|
| Group morale, maximum range setting, current altitude | verified in-game, editable |
| Group average experience | verified in-game for a group without pilots, editable; the game probably recalculates it from the pilots |
| Group patrol levels: ASW, Search, Train, Rest % | verified in-game, editable |
| Group patrol levels: CAP, LRcap % | follow the game's order, CAP value matched; edit unverified, editable |
| Search arc start/end (degrees, clockwise; stored in tens) | verified in-game, editable |
| Location (Move button) | verified in-game, editable: only to bases and towns on the same side; groups aboard ships (the Location column shows the ship name) or not yet arrived are read-only. A move also sets the group's base ("Based at") when it matched the location; detachments based elsewhere keep their base. Moves to towns verified in-game |
| Pilot count byte (often disagrees with the pilot table), commander link | read-only |
| Ready, maintenance, damaged, reserve planes (Apply planes / Repair all) | editable for arrived groups (including groups aboard ships); the four must add up to the aircraft total (change the total with Set total, below). Groups not yet arrived are read-only. Repair all moves maintenance and damaged planes into ready. The game rebuilds these counts from the per-plane records (section 0x17) on load, so the editor changes the status of only as many plane records as needed and keeps the group counts and total repair time in step. Verified in-game (ready, maintenance and damaged on CNAC) |
| Plane status (u8 at 160 of a plane record): 6 Ready, 4 Maintenance, 1 Damaged, 2 Reserve, 9 Flying. Flying planes are not in the four group counts; the group's u8 at 201 is the number of Flying planes and is never written, and a Flying plane's status is never changed | values verified against the game's Planes screen (5 groups); Repair (to Ready) verified in game |
| Plane damage (u8 at 161) and est delay (u8 at 162, days; above 0 only on Maintenance and Damaged planes), plane fatigue (u8 at 185, 0..99) | values verified against the game's Planes screen; single-plane edits, Repair (damage and delay to 0) and bulk Fatigue verified in game |
| Group repair time (i16 at 402) = the sum of the est delays of its planes. The game's "Av. repair time" is that sum divided by the number of Maintenance + Damaged planes, floored (17 / 2 gives 8, 19 / 4 gives 4); shown read-only as Avg repair time in the Planes box. Plane edits move the stored total by the change in the summed delays instead of recomputing it, because a few groups have stored totals that are off | rule verified against the game's Planes screen; the total after Repair verified in game |
| Planes tab (the Pilots box has two tabs, Pilots and Planes): lists the group's planes in the game's order: Maintenance and Damaged planes first (shown red), longest est delay first, then the others in reverse chain order (Flying planes dimmed). Select one plane to edit its Est delay, Damage and Fatigue (Apply plane). Bulk edits apply to the selected planes, or to all planes of the group when none are selected: Fatigue (Set to, Lower to at most, Subtract, 0..99), Repair (selected Maintenance and Damaged planes become Ready with damage 0 and delay 0; the group's counts and repair time follow) and Clear damage (damage 0 on Ready and Reserve planes; status unchanged). Groups not yet arrived, or with a broken plane chain, show an empty list | list order verified against the game's Planes screen; Apply plane, Repair, Clear damage and bulk Fatigue verified in game |
| Total planes (Set total button) | editable for arrived groups: lowering is always allowed, raising only up to the maximum size (u8 at 245). The aircraft pool is not touched. Each group's planes form a chain in section 0x17: the group record (u16 at 252) holds the first plane record, each plane's u16 at 176 the next one, 0 ends it. Added planes are ready copies of a ready plane of the group (else any plane of the group, else a plane of the same model elsewhere; u16 at 0 is the model) with no pilot (plane u16 at 4, u16 at 172 and u16 at 180 cleared), placed in never-used records after the last record with any data (records the game freed are never reused) and prepended to the chain. Planes are removed damaged first, then maintenance, then reserve, then ready (newest first within a status): the plane is unlinked, its pilot's assignment (pilot record u16 at 28) and any plane's u16 at 172 pointing to it are cleared, and its record is zeroed. The four counts, the total and the group's repair time are kept in step. Chain links are 16-bit, so only the first 65536 plane records can be used. The game itself does not seem to enforce the maximum size, so a group can hold more planes than it; the editor still refuses to raise a total above the maximum (such a group can only be lowered) | Verified in game |
| Aircraft (Change button) | verified in-game (kept after a turn), editable, own side only (aircraft side byte 228); writes only the aircraft id, like the AE Editor's Air Class. Plane counts and the upgrade target are unchanged, so set the upgrade too if the old target would be a step backwards. |
| Upgrade to (Set upgrade button) | verified in-game, editable, own side only: the model the game swaps in when the pool has enough planes; both stored copies (@308, @574) are written. |
| Withdraw (remove by) and Return date, entered as `14 Dec 1943` or `14 Dec 43`; blank or `-` means none (stored as YYMMDD u32 @392 and @396). Many groups store 9999 as the return date, meaning unknown; it is kept and shown as `9999` | values verified against game screens; clearing the withdraw date verified in game (the group is no longer due for removal), other edits not yet verified in-game; editable |
| Maximum group size (the bracketed size, u8 @245; the near-copy at @246 is never written) | values verified against game screens, edits not yet verified in-game; editable |
| Size changes (5 entries: date as `Jul 42` or `Jul 1942`, new size 0..255; YYMM u16 @446 and u8 @456; an entry without a date has size 0; gaps are allowed, as in the game data; own Apply button). Also editable for groups not yet arrived | values verified against game screens, edits not yet verified in-game; editable |
| Formation (7 Squadron, 8 Flight, 9 Section; @28), parent group (@38, detachments), returns-as group (@400) | values verified against game screens; read-only |
| Pilot status (1 = Active, 2 = WIA, 3 = MIA, 4 = KIA, verified in game; the game shows a pilot's status only once he has 4 or more kills, so the editor is the only place to see it for the rest; any other value is shown as "Status n") | read-only; the Pilots list column counts active pilots that have joined (delay 0) |
| Pilot kills (u16 at 38; Kills column) | read-only; values verified against the game's Leading Pilots list (ten pilots, save 59) |
| Pilot delay (u16 at 48; Delay column, delayed pilots dimmed but still editable) | read-only. A pilot with a nonzero delay has not joined the group yet and the game's pilot list leaves him out; counts verified on two squadrons (112-114 active pilots in the table, 25 with delay 0, 25 in the game). Seen values 96..1040; the unit (probably days) is unconfirmed |
| Pilot experience | verified in-game, editable |
| Pilot fatigue (0..99, one byte, no second copy; Fat column and the pilot editor) | values verified against the game's pilot list; edit verified in game (bulk edit, kept after a turn); editable |
| Pilot 12 skills (Air, NavB, NavT, NavS, Recn, ASW, Tran, GrdB, LowN, LowG, Staf, Defn) | verified in-game, editable; written to both stored copies |
| Bulk pilot edit (Bulk edit row under the pilot list): experience, all skills or one skill; Set to, Raise to at least (never lowers) or Add (negative lowers, clamped to 0..99); applies to the selected pilots (Ctrl or Shift click), or to every joined pilot of the group (delay 0) when none are selected | editable; uses the same writes as the single-pilot editor |
| Bulk fatigue edit (Fatigue row under the Bulk edit row): Set to, Lower to at most (never raises) or Subtract (floors at 0), amount 0..99; same scope as the bulk edit: the selected pilots, or every joined pilot of the group (delay 0) when none are selected | editable, verified in game (kept after a turn); uses the same writes as the single-pilot editor |
| Commander leadership, inspiration, naval, air, land, admin, aggression | verified in-game, editable |
| Pilot "Age?" | unverified, read-only |
| Commander rank (shown as text and code, for example `LTC (37)`; same decoding as the Leaders tab) | read-only |

Each pilot skill is stored twice (bytes 65..76 and 78..89). The game's pilot
list shows the second copy, so edits write both. The byte at 122 is left
alone because its purpose is unknown. The commander box is disabled for groups without a commander.

### Pilot pool

The Air Groups tab has a second page, Pilot pool, with one row per nation
(section 0x01, nations 1..18). Nations with no pool, no monthly rate and no pilots in training are hidden
(their experience still shows a default such as 35) unless "Show empty nations" is ticked; the Side filter treats IJA and IJN as Japanese
and every other nation as Allied. Select a row, change the entries and press
Apply pilot pool; edited rows are highlighted. Invalid input shows an error and
writes nothing.

| Column | Stored as |
|---|---|
| Pool (pilots available) | i16 at 65132 + 2 x (nation - 1) |
| Exp (pool experience) | i16 at 65168 + 16 x nation |
| Rate/month | i16 at 65482 + 16 x nation |
| T1..T12 (training intakes, shown as `count (experience)`) | block at 97918 + 72 x (nation - 1): 12 x i16 counts (bytes 0..23), 12 x u8 experience (bytes 48..59); the other bytes are never written |
| In training | sum of the 12 counts, read-only |

Counts and the pool are limited to 0..32767 and experience to 0..99. Experience
rises with the intake index, so T1 (index 0) is presumably the newest intake.

These offsets were taken from WitPTracker's code and the values look right on
three saves, but they are NOT yet checked against the game: compare with the
game's Pilot Pool / Experience screen before relying on edits. Nations 3 and 17
have no confirmed name and are shown by number (nation 3 is skipped by
WitPTracker and is normally empty).

## Land Units

The Land Units tab lists land units (record types INF, ART, ENG, CD, HQ and the
guessed AA and ARM) from the same location table as bases, so the ID is the
location id. Names are shown with the game's unit-kind suffix where the unit
class is known (otherwise the category in brackets), and the HQ column shows
game-style HQ names.

| Field | Status |
|---|---|
| Experience, morale, fatigue (0..99), supplies | verified in-game, editable |
| Disruption (0..99; same offset as runway damage on bases) | verified in-game, editable |
| Equipment count and disabled count per slot (disabled cannot exceed count) | verified in-game, editable |
| Support and support required (stored values, snapshots the game recalculates each turn) | approximate, read-only |
| Support required (estimate) and Raise support to estimate: the estimate is the count of every equipment element that is not Support, Motorized Support, Aviation Support or Naval Support (the manual's one support squad per element), compared with the count of Support plus Motorized Support. The button adds the shortfall to the unit's Support slot (else Motorized Support, else Support in the first empty slot); it never lowers anything | estimate only: matches the stored value exactly on roughly half of units; not checked in-game, editable |
| Aviation support at location and Raise aviation support: the manual (section 15.4) requires one Aviation Support point per aircraft operating at an airbase. The row shows the active Aviation Support squads (count minus disabled) of all the side's arrived land units at the unit's place against the aircraft there (all planes of the side's air groups based at the place, not those aboard ships), e.g. `40 for 52 aircraft (12 short)`; blank when the unit has not arrived or the place has neither. The button adds the shortfall to the unit's Aviation Support slot (else Aviation Support in the first empty slot); it never lowers anything | verified in game, editable |
| Location (Move button) | editable. Move to a base or town of the unit's side, verified in-game (towns too); the move also sets the unit's hex, its target and its map position (the game names the location after the nearest base to that position). The Move box also takes typed coordinates (`112,44` or `112 44`) for any land hex, see Moving land units below. Units not yet arrived, units aboard a ship (location 0 with hex 0,0) and units whose location record is not a base or town are read-only, with the reason in the gray note. Moves to hexes, and moves of units in the field or on the march, are not yet verified in game |
| Operations mode (Mode column; Operations mode box, Set mode and Set for all in hex buttons): u8 at 906 of the location record (0 Combat, 1 Move, 2 Strategic, 3 Reserve, 4 Rest/Training; other codes are shown as the number with `?`), u8 at 843 = 1 for Reserve (pursuit), u8 at 954 the pack/unpack days left. Settable: Combat, Move, Reserve, Reserve (pursuit), Rest/Training; only 906 and 843 are written. Strategic cannot be set or left (it needs a pack delay whose rule is unknown). Units not yet arrived, aboard a ship, in Strategic mode, packing or unpacking, or with an unknown code are read-only, with the reason in the gray note. Reserve needs another arrived friendly land unit (not aboard a ship) in the hex, as a unit alone in Reserve reverts to Combat. Set for all in hex applies the chosen mode to every arrived friendly land unit in the selected unit's hex (not those aboard a ship), skips blocked units (it works even when the selected unit is itself blocked, e.g. in Strategic) and refuses the Reserve modes | codes verified on the game screen; editing not yet verified in game |
| Add equipment (Add box, count, disabled): only devices that some land unit of the same side already uses (current or TOE); written to the first empty slot with no TOE entry | verified in-game (kept after a turn), editable |
| Fill to TOE, TOE +10%, TOE +25% (Equipment box): raises every slot that has a TOE entry to its TOE count, rounded up (never lowers a count; clears the disabled count; an empty slot gets the TOE device, a slot with an older device keeps it); slots without a TOE entry are untouched | editable; counts above TOE are kept by the game (seen with manual count edits); the fill buttons themselves not yet checked in-game |
| Commander box (the unit's leader, u16 at 128 of the location record, shown read-only; Leadership, Inspiration, Naval, Air, Land, Admin, Aggression, 0..99, same rules and Apply commander button as Air Groups; edits show in the Leaders tab; a read-only Suited for line gives rear area, combat or assault unit from the lower of the Land and Aggression bands (<= 40, 41-50, >= 51), a rule derived from the game's Choose Commander screen for non-HQ units, so it is blank for HQs) | ratings verified in-game via the Air Groups and Leaders tabs, editable; the land unit leader link not yet checked against the land unit screen in game; who commands the unit cannot be changed |
| HQ, target, supplies required (recalculated by the game), the device of an existing slot, TOE device and TOE count | verified, read-only |
| Not-arrived units (reinforcements and units not yet scheduled: days to arrival, i16 at 564, not 0) are dimmed in the list, and a shortage is not flagged for them there; "Active only" beside the Side filter hides them | display only |
| Supply shortage: units whose supplies are below supplies required are listed in red with the Supplies cell reading "have / required" (e.g. 271 / 277; the column still sorts on supplies), and the detail panel shows the requirement in red with "(short)", as the game's unit screen does | display only; uses the stored requirement, so it updates when supplies are edited |
| List filters under Search and Side (ticked boxes combine, and combine with Search, Side and Active only): Supplies short (supplies below supplies required, as in red above), Support short (Support required (estimate) above the unit's support), Aviation support short (units at a base or town where the row Aviation support at location is short), each showing arrived units only; No Soviets hides units of nation 13 | display only; the nation is a u8 at 814 of the location record, same codes as ships and aircraft (all units under the Soviet commands hold 13, Japanese units only 1 IJA and 2 IJN) |
| Types HQ, INF, ART, ENG, CD verified; AA and ARM are guesses ending in `?` | read-only |

Load cost and AV are computed by the game.

### Moving land units

States of an arrived land unit (section 0x13 record): at a base (location = a base or town, hex = that place's hex); in the
field (location 0, own land hex, target 0 when stationary or a place id when marching); on the march from a base (location =
the place left, hex elsewhere); aboard a ship (location 0, hex 0,0; 92 in the sample save; read-only here). A few arrived
units have a location that is not a base or town; they stay read-only too.

Move to a place: location, hex and target are the place. Move to a hex: location 0, hex x,y, target 0. A move cancels a march
(the target is replaced). If a base or town of the unit's own side is in the typed hex the move is a move to that place; a
place of the other side in the hex refuses; so does a hex without land and a hex the unit already holds. Map position (two
i32 in the index section 0x12) = `mapview.hex_to_pixel(x, y)` + (6, 5) + the side's icon shift (`landunits.ICON_SHIFT`), as
places sit at `hex_to_pixel` + (6, 5); checked on all field units. Hex moves are not yet verified in game.

The land/sea test reads the game's `pwhexe.dat` (`witpae/terrain.py`), looked for in the game folder (the parent of the SAVE
folder) and then the editor's parent folder. It is 2,663,360 bytes: 47,560 records of 56 bytes, 232 columns (x 0..231)
by 205 rows (y 0..204), column-major (record number = x * 205 + y). Byte 30 is 0 for an all-sea hex, 1 for a coastal hex (land
and sea) and 2 for an all-land hex; byte 35 is 255 outside the playable map (the border frame). Byte 31 is nonzero for shallow
sea too, so it is not used. Every base and town hex has byte 30 of 1 or 2. Without the file, or if it cannot be read, hex moves
are refused with a note and moves to bases still work.

## Leaders

The Leaders tab lists every named leader (section 0x15, 50000 records of 180
bytes; the ID is the leader id that air groups, ships and land units refer to).
Filters: Side, Branch (Army, Navy, Air, from the rank), Type, Assigned, and a
Search box that matches the name or the unit the leader commands. All columns
sort. The Rating bar under the filters ranks leaders by a weighted sum of the seven ratings: set a
weight from -5 to 5 for each rating (changing one sorts the Rating column, highest first; the column is blank
while every weight is 0), or pick a preset (Submarine, Battleship, Fighter group, Bomber group, Training group,
Carrier TF, Surface combat TF, Bombardment TF, Land HQ, Air HQ), which sets the weights and the Type and Branch
filters. Clear zeroes the weights and leaves the filters. The presets and the weight range are ported from the
Leaders tab of WitpStaff (its leader-prefs.csv "good at" multipliers). Leaders who are not yet available (delay
above 0 days) are dimmed; "Active only" beside the Side filter hides them.
Select a leader to edit the ratings (same Apply, validation and row
highlight as the other tabs); double-click one that commands a unit to jump to
that unit in its tab (Air Groups, Ships, Task Forces or Land Units), with that
tab's filters cleared. Edits in the Air Groups commander box and in this tab
show in both.

| Field | Status |
|---|---|
| Leadership, Inspiration, Naval, Air, Land, Admin, Aggression (0..99; u8 at 26..32) | verified in-game, editable |
| Rank (u8 at 25, not age; text from the game's rank table: 0-9 and 32-42 Army, 10-31 Navy, 43-53 Air; other codes show `Rank n`) and Branch (from the rank) | decoded from WiTPTracker and ae-editor, checked on a save; read-only |
| Nation (u8 at 42, same codes as ships and aircraft; IJA and IJN are Japanese, everything else Allied) | read-only |
| Type (u8 at 49, the best command: None, Headquarters, Large/Small Ground Unit, Task Force, Ship, Air Group; other codes show `Type n`) | decoded, read-only |
| Delay (i32 at 44, days until the leader is available, 0 = available) | decoded, read-only |
| Political points (u8 at 48) | not verified in-game, read-only |

Who commands what is not stored on the leader, so the editor reads it from the
units, once per save load: air groups (i16 at 32 of the group record), ships
(u16 at 32 of the ship record) and location records (u16 at 128: task forces,
shown as `TF <id>`, and land units and HQs, shown by their game name). Only
used records (named, task forces with ships) count. A leader named by more than
one unit shows the first (air groups, then ships, then locations) and `+n`
for the others (70 leaders on the sample save, all of them ships). The unit
fields were checked on the sample save (for example 10,722 of 10,757 ships name
a leader of type Ship) but not in-game. Offset 38 is not used because it names
the unit only for some air group leaders. The code is in `witpae/leaders.py`;
edits go through `airgroups.Leader`.

## Reports

The Reports tab holds twenty reports, picked from a list on the left grouped as Game (Alerts, Inconsistencies,
Victory points, Losses), Air (Air group rest, Air production, Engines, Aircraft comparison), Naval (Ship repair,
Ship upgrades, Ship production, Ship class ratings, Minefields), Ground (LCU production, LCU targets, Withdrawals)
and Economy (Industry, Factories, Raw materials, Spoilage); the "sub-tabs" below are these pages. Only the bulk
switch buttons of Air production edit the save. It shows the game date (section 0x01: day at 42, month at 44, two-digit year at 46,
all i16) and refreshes whenever the tab is shown, so edits made in the Bases tab
are reflected. Double-click a row to jump to that base (Bases tab) or ship (Ships
tab); the target tab's search and side filter are cleared if they hide the row.

| Report | What it shows | Status |
|---|---|---|
| Alerts | The first sub-tab: the actionable problems of the other reports in one list, see below | built from the other reports, so it has no offsets of its own |
| Inconsistencies | The second sub-tab: data in the save that contradicts itself, see below | ported from WitpStaff, built from existing readers, so it has no offsets of its own |
| Withdrawals | The third sub-tab: land units and air groups scheduled to be withdrawn, see below | air group withdraw date u32 at 392; land unit days until withdrawal i32 at 908 (details below) |
| Spoilage | Bases and towns whose supply or fuel exceeds the spoilage limit, largest total excess first (columns can be re-sorted; Side filter; Region column). With s = port size + airfield size, the limit is supply 5000 + 3000 x s squared and fuel 1000 + 2000 x s squared (game manual 15.7); a base of size 1 gets 8000 / 3000, matching the base screen. "Over" is shown as `-` when not over | formula verified for size 1 (Bassein); the rule that there is no limit at s of 10 or more is from the manual and unverified (a patch note suggests the limit is shown below 9) |
| Ship upgrades | One row per arrived ship whose class has a further upgrade (ships not yet arrived are left out, because reinforcements arrive with the upgrades of their arrival date): current class, target class, type change (for example DD -> DE), the date the upgrade becomes available, months until then relative to the game date, and the Location. Search (ship or class name), Side and "Due within" (default 3 months) filters | link (ship class u16 at 256 = next class id, available on the target class's date) matches the game's "Upgrade on" dates for Maryland and Kanawha; chains end when the id is 0, the class itself or an unused record |
| Yard? column (target class i16 at 260) | the shipyard size shown for the upgrade target | unverified |

The code is in `witpae/reports.py`; the upgrade link and yard fields are in `witpae/ships.py`.

### Alerts

The "Alerts" sub-tab (first in the notebook) is read-only. It gathers the problems the other reports find into one
sortable table (Category, Side, Subject, Detail), worst first within each category. The top bar has a Side filter
(All, Allied, Japanese), a Category filter, a Search box (subject and detail), two thresholds ("Supply below %",
default 50, and "Pilot pool below", default 100; changing one recomputes the list, neither is saved) and a count such
as "37 alerts". A check that cannot read its part of the save is left out on its own and named in the count, for
example "(skipped: Pilots)". Double-click a row to open the base (Bases tab), ship (Ships tab), pilot pool (Air Groups
tab), aircraft model (Aircraft tab), engine (Engines report) or minefields (Minefields report); filters that hide the target are cleared.

- Low supply: a base or town whose supply is below the chosen share of its requirement (supply x 100 // required;
  places with no requirement are left out). The detail gives the supply, the requirement and, for a place that is
  worth victory points to its owner, the points it scores now of its full value (Victory points report). Worst first:
  most victory points lost, then the biggest shortfall.
- Spoilage: the Spoilage report's rows, with the supply and fuel over their limits; largest total excess first.
- Repair: a damaged ship in port that is above both the port's largest ship and its yard capacity (the Ship repair
  report's oversize rule; opens the ship), and a port whose Shipyard-mode queue is bigger than its repair yard (opens
  the port).
- Minefields: one alert per side, only when that side has unprotected mines in its own ports (hexes at sea and on
  enemy bases are left out). It sums mines less protected mines (each docked ACM protects 150) over those hexes and
  gives the number of ports and about how many mines are lost a day: the unprotected mines x 1% (the decay at a
  friendly port, manual 6.6.1.2). Double-click opens the Minefields
  report in By hex view with that side selected.
- Pilots: a nation that is not empty with a pilot pool below the threshold; the detail adds the monthly rate and the
  pilots in training.
- Aircraft: a model in production (planes a day above 0 in the Air production report) whose arrived air groups are
  missing more planes than the pool plus 30 days of production (Groups short above Pool + 30 x planes a day). Models
  nobody builds, such as obsolete or future types, never alert. Worst first: the biggest excess.
- Engines: a Japanese engine the factories build in fewer numbers than the aircraft factories use (net below 0 in the
  Engines report).
- The code is in `witpae/alerts.py`.

### Inconsistencies

The "Inconsistencies" sub-tab (after Alerts) is read-only. It ports the Inconsistencies tab of WitpStaff (manual 4.11),
which lists data in the save that contradicts itself, into a sortable table (Check, Side, Subject, Detail). The top bar
has a Check filter, a Side filter, an "Include not yet arrived" checkbox (off by default: land units, air groups and
ships that have not arrived, and leaders with a delay) and a count. Double-click a row to open the leader (Leaders
tab), air group, ship, task force, land unit or place (Bases tab). WitpStaff notes that leader data in saves "seems a
bit unreliable", so the rules are narrower than its list. Each check was measured on the sample save and on a real save
before it was kept (sample, real):

- Leader commands several units: a leader with more than one command, except exactly one ship plus one task force (a
  captain who also leads the TF; 70 and 86 leaders do). 0 and 0.
- Unit without a leader: leader 0 on an arrived air group (3 and 3), land unit or HQ (0 and 0: the 187 and 130 raw
  hits were all per-ship fragments of loaded units, which carry no leader and are skipped), ship (0 and 0; the 12
  and 16 ships with leader 0 have not arrived), or task force (2 and 10). Task forces are narrowed: 48 of 236 (84 of 284) have no leader, but every Cargo, Transport, Tanker, Replenishment, Barge and Air
  Transport TF has none, which is normal, so those missions are skipped.
- Leader of the other side: a unit whose leader's nation is of the other side, or whose leader id is an unused leader
  record. 0 and 0.
- Land unit HQ is not an HQ: an arrived land unit whose HQ id (i16 at 122) is non-zero and not an HQ record (type 4; an
  HQ naming itself is fine). Narrowed to arrived units, because all 730 units not yet arrived point at placeholder
  records and the unfiltered check would fire on 13% of land units. 0 and 0.
- Ship in missing task force: a ship whose task force id is non-zero but is not a task force. 0 and 0.
- Broken ship chain: any task force or port holding ships whose ship chain fails `taskforces.chain`; the detail is its
  error text. The editor refuses ship moves in such saves. 0 of 377 and 0 of 425 chains.
- Task force home port: a home port that is not a base or town, or belongs to the other side. 1 and 1 (the Japanese
  Guam Invasion TF names Guam, an Allied base).

Left out: WitpStaff's check for LCUs with the wrong suffix (the suffix table is only partly known). The code is in
`witpae/inconsistencies.py`.

### Withdrawals

The "Withdrawals" sub-tab (after Inconsistencies) is read-only. It lists the land units and air groups scheduled to be
withdrawn, overdue and soonest first, in a sortable table: Status, Kind, ID, Name, Side, Type, Location, Withdraw by,
Days (negative = overdue) and Returns (air groups; `-` when none). Click a heading to sort by it (again to reverse);
Withdraw by and Returns sort by date. The top bar has a Kind filter (All, Land units, Air groups), a Side filter, a
"Due within" window in days (7, 14, 30, 60, 90; default 30) for the Status column, an "Include not yet arrived"
checkbox (off by default) and a count. Status is Overdue (before the game date), Due (today up to the window) or
Scheduled; overdue rows are red and due rows dark orange. Double-click a row to open the unit in the Land Units tab or
the group in the Air Groups tab (the tab's filters are cleared if they hide it).

- Air groups: the withdraw field (u32 at 392, the game's "Remove by") is an absolute YYMMDD date, 0 = not scheduled.
  The Returns column is the return date (u32 at 396; 0 and the 9999 sentinel show as `-`). A few scenario dates have
  an invalid day (for example 440631) and are clamped to the last day of the month. An overdue group costs political
  points every day until it is withdrawn.
- Land units: i32 at offset 908 of the land unit record is the number of days until withdrawal, counted from the
  save's game date; 0 = not scheduled and 9999 or more are placeholders of units not yet scheduled to arrive (both
  skipped). It matches the Withdraw column of the scenario's land unit table for 249 of the 298 scheduled units of a
  real save (12 Dec 41) and decreases by exactly 1 a day for 370 units across three consecutive saves; a convoy unit
  holds its arrival day + 3. The counter never goes negative (a unit that reached 1 was removed by the game), so land
  units cannot show as overdue. Not yet compared with the game's Ground Withdrawal Schedule screen (hotkey G).

The code is in `witpae/withdrawals.py`.

### Air group rest

The "Air group rest" sub-tab (after Withdrawals) helps rotate tired air groups out of the front. Pick a Side (default
Allied). The top table always lists the 25 most fatigued groups of that side (no threshold), highest first (ties: more
planes, then lower id). Columns: ID, Group, Aircraft, Type, Air force, Location, Planes, Pilots, Fatigue, Exp, Train %,
Rest %, Enemy hexes. Select a group to list replacements below, with Max fatigue (default 10) and Min distance (default 10
hexes) filters and an Apply button. Double-click a row to open the group in the Air Groups tab.

- Group fatigue and experience are the averages over the group's joined pilots (active, delay 0). Verified: a group
  with 25 joined pilots gave fatigue 20.16 and experience 46.92, and the game showed "Average Experience: 47, Average
  Fatigue: 20". Groups with no joined pilots are left out. Only arrived, land based groups take part (not groups
  aboard ships).
- Role families are taken from the aircraft type code (u8 at 25): fighters (0 Fighter, 1 Fighter-Bomber, 2 Night
  Fighter), attack (3 Dive Bomber, 12 Torpedo Bomber), level bombers (4), maritime (9 Patrol, 10 Float Plane, 11 Float
  Fighter), recon (5), transport (8); any other code is a family of its own. Only codes 0 and 3 are confirmed, the
  rest are guesses (shown with "?").
- Enemy hexes is the straight line hex distance from the group's place to the nearest base or town of the other side;
  it ignores terrain and sea.
- Standing down means Train % + Rest % of 50 or more (both fields verified). The game's primary mission byte is not
  mapped, so it is not used.
- Air force is the nation of the aircraft the group flies (aircraft record nation, u8 at 284; a "?" marks guessed
  nation codes such as China).
- Replacements are groups of the same side and role family at another place, with fatigue up to Max fatigue and at
  least Min distance hexes from the enemy (the rear filter). They are sorted: same air force as the tired group first
  (marked "(same)"), then nearest to the tired group (Hexes away, the hex distance between the two places), then groups
  standing down, then the same aircraft type code (marked "(same)"), then lower fatigue, then id. The candidate table
  also shows Air force, Hexes away and Enemy hexes.
- Exchange locations swaps the two groups' locations after a confirmation, each as a normal Move (so "Based at" follows
  as it does there). It is refused for groups aboard ships or not arrived, groups on different sides, groups already
  at the same place, and destinations that are not on the group's own side. Political points, HQ restrictions and
  airfield size limits are not checked; the confirmation warns when a level bomber or maritime group goes to a place
  with a smaller airfield (airfield size, i16 at 426). Exchange verified in game (both groups shown at their new bases).

The code is in `witpae/airrest.py`.

### Ship class ratings

The "Ship class ratings" sub-tab (after Ship upgrades) is read-only. It ports WitpStaff's Ship Classes tab (manual
4.6) to help pick CV escorts: one sortable row per ship class record (a refit stage), with Type, Side, Date, Speed,
Endurance, Durability, Belt, Deck and the ratings below. The bar has a name Search, a Type filter, a Side filter,
Show ("With ships", the default, lists the stages that have at least one ship in the game; "All stages") and a count.
Double-click a row to open the class in the Ship Classes tab.

- Main guns: the Navy Gun or DP Gun device with the highest effect, the total num over every Navy/DP slot of that effect
  (mounts of equal effect merge, so Benson shows x5) and the smallest ammo of those slots as "(N salvoes)". The name
  is that of the device with the most guns among them. Sorts by effect, then num.
- Low AA / High AA: the sum of effect x num over Flak, DP Gun and AA Rocket slots, with a ceiling below / from 20000,
  halved as the game displays it. High AA also shows the highest ceiling of those slots and sorts by it.
- ASW (devices): WoOS' ASW rating, the sum of effect x accuracy / 100 x num over ASW devices (all depth charge racks,
  K-guns and mortars are type 20), with the number of devices in brackets. Sorts by the rating.
- Torpedoes (tubes): the sum of num x ammo over Torpedo slots (ammo is the shots per tube carried: Kagero 8 tubes x 2 =
  16), with the tubes in brackets.
- Specials: the radar (types 6, 8, 9, 10) and AA rocket (11) devices; every ship radar in the sample save is type 10.
- A/B/S: ships of the class record that are available (arrived), building or not yet arrived, and sunk (days to
  arrival 19999). Side is that of the class's ships, else from the class's nation as for ships.

Device offsets (type u8 at 26, effect i16 at 32, accuracy u8 at 36, ceiling u16 at 48) come from ae-editor's field map
and were matched against scenario data. The ceiling must be read unsigned (the 5in/38 DP gun is 37200). Lexington
(#674) shows 8in/55 Mk 9 Gun x8 (12 salvoes), Low AA 500 and High AA 324 (27400); Kagero (#1472) 12.7cm/50 3YT T. B.
x6 (18 salvoes), torpedoes 16. The code is in `witpae/shipratings.py`.

### Ship production

Japan only. The "Ship production" sub-tab (after Ship upgrades) is read-only and follows the game manual
(13.4, 13.4.1, 13.2.2.8):

- "Only the Japanese build ships; Allied reinforcements arrive on schedule." The report therefore lists the
  Japanese ship records (nation IJA or IJN) whose days to arrival (u32 at 36) is above 0.
- For a ship with durability D (its class's durability, u8 at 39) and delay L (days to arrival):
  - L over 30 x D is a "Blue print": 1 day of delay is removed free each day; it cannot be accelerated.
  - L over 10 x D up to 30 x D "Can accelerate": 1 day is removed free each day; accelerating removes 1 more
    day per day for D shipyard points.
  - L up to 10 x D is "Building": normal construction needs D shipyard points per day to remove 1 day;
    accelerated construction removes 2 days per day for 3 x D points.
- Midget submarines (class type 28, SSX) are not built with shipyard points. 86 of them sit in the sample save: 83
  at exactly 1 day to arrival in three consecutive saves (wpae003, the test save, autosave 014), where they
  never progress, and 3 at 19999; WitpStaff's readme says midget subs appear in saves like ships in production
  but use no build points. They get the status "Midget sub (no points)", are still listed, cost 0 points
  and are left out of the Building / Can accelerate / Blue print counts and of the points needed.
- Which points a ship needs depends on its class type. Naval shipyard points are used by types 1 CVB, 2 CV,
  3 CVL, 5 BB, 6 BC, 7 CB, 8 CA, 9 CL, 10 CLAA, 12 DD, 13, 14, 15, 16, 17 PF, 19 PC, 21 SC, 22 PT, 23 MTB,
  24 MGB, 25 ML, 26 SS, 27 SST, 28 SSX, 30 CM, 31 CMc, 32 DM, 33 DMS, 38 AVD, 39 AVP and 51 APD (the list
  is WitPTracker's); every other type, including 4 CVE, uses merchant shipyard points.
- Each Naval Shipyard (factory type 522) or Merchant Shipyard (523) size point with production on makes 1
  point per day for 3 HI (13.2.2.8). Only Japanese places count. The pools are the Japanese naval and
  merchant pools (section 0x01, see Industry reports).

Columns of the ship table: ID, Ship, Type, Class, Durability, Yard (Naval or Merchant), Delay, Arrives (game
date plus the delay, `-` when the game date cannot be read), Status, Starts costing in (days until L falls to
10 x D, 0 when Building), Points/day (D when Building, else 0), Points to finish (D x the smaller of L and
10 x D, at the normal rate) and Accelerated/day (3 x D when Building, D when Can accelerate, `-` for a Blue
print or a midget sub). Search (ship or class name), Yard, Status and Type filters; click a heading to sort; double-click
opens the ship in the Ships tab. The table above it gives, per yard, the points made per day (yard size
with production on), HI/day (3 per point), the pool, the points per day needed by the Building ships, the
net per day (made minus needed, ignoring the pool) and the number of ships in each status.

Two things are not known, so the report does not show or guess them: the game's per-ship Normal /
Accelerate / Halt setting (not located in the save yet; Points/day assumes normal construction), and which
Building ships are paid each day when the points run short (not in the manual; only the daily shortfall or
surplus per yard is shown). Not yet checked in-game. The code is in `witpae/shipproduction.py`.

### LCU production

The "LCU production" sub-tab (after Ship production) is read-only and follows the idea of WitPTracker's LCU
Production view: what land units lack against their TOE, what arriving reinforcements will need, what that costs
in armament, vehicle and manpower points, and how that compares with the pools and the daily production.

- Controls: Side (Japanese default, or Allied), Window (7, 14, 30 default, 60, 90, 180, 365 days or All), a
  Units / Devices view switch, a Status filter for the Units view (All, Active, Reinforcement, Not scheduled,
  Not arrived (no date)) and a Search box. Double-click a unit to jump to it in the Land Units tab (its filters
  are cleared if they hide it). The summary table on top has one row per point type: pool, production per day,
  points lacking in arrived units, points needed by the reinforcements in the window, and the days of production
  that cover both.
- Lack of an arrived unit, per slot with a TOE device: TOE count - current count when the slot holds the TOE
  device or is empty (never below 0); when the slot holds a different device (an older model awaiting upgrade)
  the whole TOE count is lacking. Disabled devices repair and are not counted.
- A unit not yet arrived with days to arrival 1..window needs its whole TOE (every slot's TOE count of its TOE
  device). Units that are not scheduled or have no date are listed with no cost.
- Costs, from manual 13.2.2.6 and 13.2.2.7 (checked against the manual's text): a squad costs 1
  armament point plus manpower equal to its load cost; a weapon costs armament points equal to its load cost plus
  the same manpower; a vehicle costs vehicle points equal to its load cost plus the same manpower. Squads are
  device types 23 Squad and 24 Engineer; vehicles are 22 AFV and 25 Vehicle; every other type is a weapon.
- Manual 13.7: Japanese reinforcements must be filled from production when they arrive, otherwise they arrive
  at 25% TOE without charge. Allied units are fed from their device pools, so the report shows Allied lacks and
  pools but daily production (Armament 525, Vehicle 526 and Manpower 520 factories with production on, 1, 1 and
  5 points per size point per day) is only given for the Japanese.
- Device pools: the side's i32 at 8184 + 8 x device + 4 x side of section 0x01, the same table as the HI,
  armament and vehicle pools of Industry reports.

Save offsets: the land unit's days to arrival is the i16 at 564 of the record (section 0x13), found by a
countdown search (it drops by exactly 1 per game day across saves of 8, 9 and 11 Dec 41 for 2272 units); 0
means arrived (or no date), and 9999, 19999 and 29999 are shown as "Not scheduled". Device records (section 0x1f,
236 bytes) hold the name in the first 24 bytes, the device type as u8 at 26 and the load cost as i16 at 28 (the
ae-editor field map marks the load cost unverified; the values look right: IJA Infantry Squad 17, Support 10).
Device types (WitPTracker's names): 0 Aircraft Cannon, 1 GA Rocket, 2 PGM, 3 GP Bomb, 4 AP Bomb, 5 Drop Tank,
6 Radar Detect, 7 Jammer, 8 Nav Radar, 9 Aircraft Radar, 10 Surface Radar, 11 AA Rocket, 12 Flak, 13 Balloon,
14 Factory Machine, 15 ELINT, 16 Torpedo, 17 DP Gun, 18 Navy Gun, 19 Army Weapon, 20 ASW, 21 Mine, 22 AFV,
23 Squad, 24 Engineer, 25 Vehicle, 26 Resource, 27 Engine Factory. None of this is checked in the game yet. The
code is in `witpae/lcuproduction.py`.

### LCU targets

The "LCU targets" sub-tab (after LCU production) is read-only and follows the idea of WitpStaff's LCU targets
tab: which land units are moving to, or preparing for, each base, and where they are now.

- Controls: Side (All default, Allied or Japanese; the units' side), Targets (All, Enemy bases, Own bases) and
  Status (All, Preparing, On the march, Aboard ship). The upper table has one row per target (owner, units,
  how many are preparing, marching or aboard, how many are fully prepared at 100 %, and the distance in hexes
  of the nearest unit); enemy targets come first, then the most units. The lower table lists the units of the
  selected target (all targets when none is selected) with status, location, prep % and distance. Double-click a
  unit to jump to it in the Land Units tab (its filters are cleared if they hide it) or a target to open the place.
  A unit loaded on several ships is stored as one record per ship (the original id plus fragments with ids 10000
  and up); the report shows it as one row with a Parts count and counts it once per target.
- Listed are arrived land units whose target is not 0 and not their own location (a unit whose target is its own
  location is preparing to defend it). A target is any location record with a name, so named minor places count.
- Status: Aboard ship when loaded on a transport, else On the march when the unit's hex is not its location's
  hex, else Preparing. An embarked unit is shown "aboard <ship>" and measured from the ship's hex (its task
  force, else its port). Distance is a straight line over the hexes.

Save offsets (land unit record, section 0x13): target i16 at 102, prep percent u8 at 104 (0-100), aboard a ship
u8 at 1115 (1 = aboard) and the ship id u16 at 666. These were read from saves and are not yet checked on a game
screen: prep rose 1-2 a day on stationary units, stayed frozen while a unit was aboard a ship and read 100 when
complete (saves of 11-13 Dec 41), and every embarked unit of one save pointed to a real transport. The code is in
`witpae/lcutargets.py`.

### Industry reports

Three more sub-tabs cover factories, using the Region column and filter described
below. They are computed from the factory slots of every named location of type
0, 1 or 5 and are recomputed whenever the Reports tab is shown.

| Report | What it shows |
|---|---|
| Industry | Side (Allied or Japanese; sums across sides are meaningless) and Region filters. One row per factory type present: factories (slots), size, damaged, size with production off, size with repair off, daily output and daily input. Below it a "Daily balance" table for Oil, Resources, Fuel, Supply, Manpower, HI, Armament, Vehicle, Naval and Merchant points: stored (the places' own stocks for the first four, the side's production pool for the rest; `?` if the pools cannot be read), produced/day (factories), allotted/day, used/day, net/day (produced + allotted - used) and days left (stored / -net when net is negative; `-` for the pool rows when a region is selected, since a pool is side-wide) |
| Factories | One row per factory slot: place, kind, side, region, slot, factory, size, damage, production and repair switches, daily output and input. Side, Region and Factory type filters and "Only damaged or switched off" (damage, production off or repair off). Double-click jumps to the place in the Bases tab |
| Raw materials | One row per place: oil, resources, fuel and supply stored, their net daily rate from that place's own factories, and "Shortest", the material that runs out first at that rate (for example `Resources: 3 days`, `-` when nothing runs down). Default sort is shortest first; the Allotment/day column and the /day columns include the place's daily allotment; "Only places with industry" (default on) keeps places with at least one producing factory or a daily allotment. Double-click jumps to the place in the Bases tab |

Production rules (game manual 13.2), per factory size point per day, only for
factories with production switched on (production off uses and makes nothing).
Size is the working size; damage is extra capacity awaiting repair, shown but not
subtracted.

| Factory | Uses | Makes |
|---|---|---|
| Oil (518) | - | 10 oil |
| Resources (519) | - | 20 resources |
| Manpower (520) | - | 5 manpower |
| Heavy Industry (521) | 20 resources, 2 fuel | 2 HI points, 2 supply |
| Light Industry (527) | 15 resources | 1 supply |
| Refinery (528) | 10 oil | 9 fuel, 1 supply |
| Naval Shipyard (522) | 3 HI | 1 naval point |
| Merchant Shipyard (523) | 3 HI | 1 merchant point |
| Armament (525) | 6 HI | 1 armament point |
| Vehicle (526) | 6 HI | 1 vehicle point |
| Repair Shipyard (524) | - | - |
| Aircraft (2000+) factories | 18 HI x engines per aircraft per aircraft built; Japanese aircraft also use one engine per engine fitted (Allied aircraft need none) | size / 30 aircraft |
| Engine factories (a device id such as 237 or 1932) | 18 HI per engine | size / 30 engines |

Aircraft and engine rules are manual 13.2.2.4 and 13.2.2.5 (not yet checked in-game): the size of an
aircraft factory is planes per month, so planes per day = size / 30, HI per day = planes per day x 18 x
engines per aircraft (see the Aircraft tab), and a Japanese aircraft also uses planes per day x engines
engines per day. An aircraft factory whose model is not yet available on the game date (the date shown as
"(yy/m)" in the Bases tab) is researching: it builds and uses nothing yet, so it adds nothing to the
Industry tab's Aircraft row or the HI used. The game date comes from section 0x01; if it cannot be read, no
factory counts as researching. On the sample save (10 Dec 1941) 27 of the 33 Allied aircraft factories
(size 796 of 856) are still researching, so the Allied aircraft HI is 67.8 per day; with every model
available it would be 1096.2. WitPTracker shows 361 HI per day for the Allied airframes of this save, which
these rules do not reproduce; its rule is unknown.

Side-wide production pools (section 0x01): an i32 little-endian at byte
`8184 + 8 * device + 4 * side`, side 0 = Japan, 1 = Allies. Devices: 520 manpower,
521 HI points, 522 naval shipyard points, 523 merchant shipyard points, 525 armament
points, 526 vehicle points. A missing or short section is a format error and the
pool rows then show `?`. The same formula gives the side's pool of an engine: the device id of the engine
(for example 239 Hitachi (early), 242 Mitsubishi Ha-31, 244 Mitsubishi Ha-33) in place of the point
devices, with side 0 for Japan. The offset was found by reading WitPTracker's code; the Japanese values on
the sample save (239: 332, 242: 245, 243: 43, 244: 119, 237: 0) are what it reads there.

Daily allotments: in each location record (section 0x13), u16 at offset 824 = daily
supply, 826 = daily fuel, 828 = daily oil (830 is always 0 in the sample and is not
used). They are fixed amounts the game adds to the place every day.

Both were located by reading WitPTracker's compiled classes and checked against its
screens for both sides of the sample save (for example Allied supply production
139,041 and oil difference -15,270 per day, which the Allied balance reproduces).

Not included: supply used by units and fuel used by ships. There is no "not
building" estimate. For the Allied side of the sample save the totals match
WitPTracker's factory counts and sizes (Resources 252 factories / size 25969,
Manpower 181 / 1174, Light Industry 138 / 17836).

### Aircraft comparison

The last sub-tab shows two aircraft models side by side, like WitPTracker's Aircraft Comparison. Each column (A
and B) has a Side filter (All, Allied, Japanese), a Type filter and a model list ("name (#id), nation", since
several models share a name); A starts as the first Japanese fighter and B as the first Allied fighter. Below
each list is the model's side-view picture (see the Aircraft section), and under both a table with one row
per property: Type, Nation, Available (from to to), Upgrade, Engines, Max speed, Cruise speed, Climb, Max
altitude, Maneuver and the five altitude-band maneuver values, Durability, Armor, Max load, Max range, Normal
radius and Extended radius in hexes (with drop tanks in brackets when the model has them), Endurance (calculated),
Gun value, Carrier capable, Pool, and the armament of the max load and of the reduced load, one weapon per row
(name x count, facing). In the rows where higher is better (speeds, climb, altitude, maneuver, durability,
armor, load, ranges, endurance, gun value) the better value of the two starts with a triangle; equal values are
not marked. Ranges are compared with the drop-tank value when there is one. Service rating is not stored in
saves (it comes from the scenario data), so it is not shown. The code is in `witpae/aircraft.py` (`compare_rows`).

### Air production and Engines

Two more sub-tabs, after Raw materials, report aircraft and engine production for the whole map (minor
places included). Both follow the rules above and are not yet tested in-game.

Air production lists one row per aircraft model, with Search, Side (All, Allied, Japanese) and "Only
models in production or use" (default on: the model has a factory, a pool or an air group). Click a
heading to sort. Columns: ID, Aircraft, Type, Side, Engines ("2 x Nakajima Ha-5" for Japanese models,
"2 engines" for Allied ones), Pool and Used (the side's aircraft pool and the number used), Factories
(slots building the model, all states), Size (planes per month of factories with production on whose
model is available), Research (size of factories whose model is not yet available), Damaged (sum of the
factories' damage), Prod off (size of available factories with production off), Repair off (size of
factories with repair off), Planes/day (size / 30), HI/day (planes/day x 18 x engines), Engines/day
(Japanese models only, `-` for Allied), Groups and In groups (air groups that have arrived flying the model
and the planes they hold), Short (sum over those groups of maximum size minus planes, when positive), Next
group (smallest days to arrival, offset 220, among groups of the model that have not arrived, `-` if none;
many groups store 9999 or a large value there), and Available (from and to dates). Group fields are in `witpae/airgroups.py` (aircraft id i16 at 30, location i16 at 40 with 0 = not
yet arrived, planes u8 at 210, maximum size u8 at 245).

Select a model to list the factories building it below the table: place, kind, side, region, slot, size,
damage, Production and Repair (Yes/No), Upgrade (Keep/Upgd) and the availability date. Double-click
opens the place in the Bases tab. The buttons "Production on", "Production off", "Repair on" and "Repair
off" set that switch in every factory building the selected model (size, damage and the other switches
are kept), mark those bases as edited and report in the status bar how many factories changed. Only the
production-off byte (offset 844 + slot) and the repair-off byte (870 + slot) are written, so factories
whose stored damage is above their size (capacity still being built up, for example size 0 and damage 8)
are switched too. Production cannot be switched off for the locked industry types, which do not occur
among aircraft factories.

Engines lists the Japanese engines (every engine fitted to a Japanese model or built by a Japanese engine
factory; Allied aircraft use the generic engine and do not need engines): Factories, Size (engines per
month of factories with production on), Damaged, Prod off, Pool (the Japanese pool, see the formula above),
Needed/month (for every Japanese aircraft factory with production on and an available model, size x
engines per aircraft), Net/month (size - needed), HI/day (size / 30 x 18) and Used by (model names,
the first four and a count of the rest). The code is in `witpae/airproduction.py`.

Minor places: besides bases (type 1) and towns (type 5), the game has named
locations of type 0 that hold factories and stocks (for example Kofu, Corunna
Downs, Sholapur). The industry reports include them with the kind "Minor", and
double-clicking one jumps to it in the Bases tab. The spoilage report covers only
bases and towns, because it is unknown whether minor places spoil.

Regions: `witpae/data/regions/Kull_Regions_v131a.txt` is the region file by Kull
(version 1.31a, from the `region-mappings` folder of WitPTracker AE Release 1.11),
bundled unchanged (see the README next to it). Each line is location id, name,
region id and region name, TAB-separated with CR line endings, and the location ids
match the save's location table. Locations missing from the file (for example
Truscott, #1601) are "Unassigned". Region names can repeat under two ids ("Line
Islands" is 20 and 36), so the filter lists those with their id. The code is in
`witpae/industry.py` (rules and sums) and `witpae/regions.py` (file reader).

### Losses

The "Losses" sub-tab is read-only. A small table on top gives, per side, the ships sunk and the aircraft
lost this turn and in total (air, ground, flak, operations). Below it: a Side filter (All, Allied, Japanese), a
Ships sunk / Aircraft view switch, a Search box (ship or class name, aircraft model) and a sortable table. Double-click
a sunk ship to open it in the Ships tab (its filters are cleared if they hide it); aircraft rows do nothing.

- Ships sunk: ship records (section 0x08) whose days to arrival (i32 at 36) is 19999. Columns are ID, Ship, Side,
  Nation, Type, Class, Date, Cause, Location and Scuttled. The date is the year (u8 at 358, two digits), month (u8
  at 359) and day (u8 at 360), sorted by YYMMDD. The cause is the u16 at 348: below 2000 it is a device id and shows
  the device name (for example "18in Type 91 Torpedo", "800 kg AP Bomb"); 2000 to 2012 are Destroyed while
  building, Cancelled, Written off, Internal explosion, Grounding, Foundered, Marine casualty, Abandoned, Accident,
  Operational casualty, Hit obstruction, Collision and Kamikaze; anything else shows "Unknown (#n)". The location
  is the hex (x u16 at 352, y u16 at 354) and the base (u16 at 356): when x and y are both 0 the ship sank at that
  base and only the base name is shown, otherwise "x,y near <base>". Scuttled is the u8 at 363 being 1. The u16
  at 350 is unknown and not shown. The date shows the full year ("7 Dec 1941").
- Aircraft: aircraft records (section 0x20) hold eight i32 from offset 196: this turn's losses to air combat,
  on the ground, to flak and in operations, then the same four totals from 212. Models with all eight at 0 are
  not listed. The side is the aircraft's side byte (u8 at 228).
- The sample save (the 10 Dec 41 test save) has 14 sunk ships (Tennessee and Prince of Wales on 7 Dec 41, the
  Indianapolis on 8 Dec 41, three Japanese midget submarines) and 41 aircraft models with losses.
- The offsets come from WiTPTracker's reader and match the game data in the sample saves, but they have not been
  compared with the game's own screens yet. The ship bytes at 337 and 396 hold the other side's sinking claims
  (fog of war); they are not shown. The code is in `witpae/losses.py`.

### Ship repair

The "Ship repair" sub-tab (last) is read-only. A small table on top gives, per side, the damaged ships, how many
are at sea and in port, how many are in Shipyard repair mode and their total tonnage. Below it: a Side filter (All,
Allied, Japanese), a Ships / Ports view switch, a Search box (ship, class or location; port name) and a sortable
table. Double-click a ship to open it in the Ships tab, a port to open it in the Bases tab (filters are cleared if
they hide it).

- Ships: arrived ships (days to arrival 0) with any of the six damage values (fires, system, flotation, major
  flotation, engine, major engine; u8 at 331 to 336) above 0, or damaged weapon mounts. The u8 at 270 + k is the
  number of damaged mounts in weapon slot k (device u16 at 70 + 2k); the text reads like "2x 25mm Type 96 AA Gun".
  Priority is the u8 at 338 (Low, Normal, High, Critical), mode the u8 at 339 (Readiness, Pierside, Repair ship,
  Shipyard) and delay (days) the u16 at 342; other codes show "Unknown (n)". Tons is the class displacement (u16 at
  28 of the ship class). Min port is the smallest port size whose largest ship docked reaches the tonnage ("-" over
  84,000 t) and Min yard the tonnage in thousands, rounded up.
- Location: the base name of a docked ship; "TF n at <base>" for a task force whose hex is the hex of a base of its
  own side (an enemy base does not count); otherwise
  "TF n at sea x,y". Ships in port are grouped by that base for the Ports view.
- Ports: one row for each port holding a damaged ship, with port size, max and damage, the largest ship and total
  tonnage a port of that size can dock (manual 14.2 table), the repair yard (the factory of type 524: size and
  damage), the repair points a day (yard size x 10, manual 14.2.3.1) and the yard capacity (yard size x 1,000 t), the
  damaged ships there, their tonnage, the tonnage in Shipyard mode, the largest damaged ship, and "Too big": the
  number of damaged ships larger than both the port's largest ship and the yard capacity.
- The sample save has 105 damaged ships (69 Allied, 36 Japanese; for example Ushio and Tatsuta in task forces at sea,
  Java in a TF at Soerabaja, Amagisan Maru at Kagoshima). The offsets come from WiTPTracker's reader and match the sample saves;
  they have not been compared with the game's own screens yet. The code is in `witpae/shiprepair.py`.

### Minefields

The "Minefields" sub-tab (after Ship repair) is read-only. A small table on top gives, per side, the minefield
records, the hexes they cover, the total mines and the mines by type. Below it: a Side filter (All, Allied,
Japanese), a By hex / Fields view switch, a Search box (place name, mine type) and a sortable table. Double-click a
row that has a base or town in its hex to open it in the Bases tab (filters are cleared if they hide it); rows in
open sea do nothing.

- Records: section 0x1E, 6000 records of 20 bytes. Per record: hex x u16 at 0, hex y u16 at 2, side u16 at 4 (0
  Japanese, 1 Allied), u16 at 6, the mine device id u16 at 8 (section 0x1F, device type 21 Mine: 1645 Mk 6 Mine, 1650
  Mk XVII Mine, 1651 VH Mk II Mine, 1710 Type 4 Mine, 1711 Type 88 Mine; an id outside the table shows as `#id`) and
  the number of mines u16 at 10. Bytes 12 to 19 were all zero. A record is used when the mine count is above 0; like
  WiTPTracker's reader, records with x or y of 0 or above 250, or a count of 32768 or more, are skipped (so are
  records whose side is neither 0 nor 1).
- The u16 at 6 is probably the minefield's detection level by the enemy (values 0, 2 and 9 seen). It is shown as
  "Detection (unverified)"; in By hex the highest value of the fields is shown.
- By hex: one row per (hex, side), since several fields can share a hex (manual 6.6.1; Bataan holds two Mk 6 fields
  of 495 and 500 mines). Columns: X, Y, Side, Place (the base or town in the hex, a base winning over a town; `-` for
  open sea; "Bataan (enemy base)" when the place belongs to the other side), Mines, Fields, Mine types (largest
  first, for example "Mk XVII Mine 300; Mk 6 Mine 145"), Detection, Decay, ACMs and Protected. Fields: one row per
  record with the record number, hex, side, place, mine type, mines and detection.
- Decay (manual 6.6.1.2.1) is 1% a day at a friendly base with port size 1 or more, 5% a day in shallow water and 33%
  a day in deep water. The save has no water depth, so a hex with a base or town of the minefield's own side with port
  size 1 or more shows "1%/day (friendly port)" and every other hex "5-33%/day".
- Minefield tenders (manual 6.6.1.2.2): each ACM ship (ship class type 74) that is docked at a base (ship base set, not
  in a task force) protects 150 mines there; ACMs in a task force do not count. ACMs is the number of arrived ACMs of
  the minefield's side docked at a base or town in the hex, and Protected the smaller of Mines and ACMs x 150.
- The sample save has 67 records (34 Allied, 33 Japanese) in 65 (hex, side) groups; the biggest is Bataan with 995
  Allied mines, then Osaka/Kyoto (496), Fukuoka (495) and Tokyo (490) for Japan. The layout comes from WiTPTracker's
  reader and matches the sample saves; it has not been compared with the game's own screens yet. The code is in
  `witpae/minefields.py`.

### Victory points

The "Victory points" sub-tab (after Minefields) is read-only except for the political points. A small table on top gives, per side, the score, the
bases and base points, the enemy aircraft destroyed and their points, the ground points, the enemy ships sunk, Other
and the political points. A line below it gives the victory level, the score ratio and the automatic victory rule
for the game year. Then a "Political points" row: an entry per side and "Set political points", which writes
both values (whole numbers 0 to 999999; nothing is written if either is invalid). Below that: a Side filter (All, Allied, Japanese), a Search box (base name, region) and a sortable
table of the bases and towns that are worth victory points. Double-click a row to open the base in the Bases tab
(filters are cleared if they hide it).

- Score: section 0x01, i32 at 116 (Japanese) and 120 (Allied), shown as stored. Political points: i32 at 65788
  (Japanese) and 65792 (Allied); in the user's campaign both rise by 50 a day, matching the u16 50 at 65796 and 65798
  (probably the daily gain, not editable). Edits not yet verified in game. Ground losses: i32 at 64876 (Japanese) and 64880 (Allied), in twelfths of a victory
  point (manual 17.0: Allied 1 VP per 3 items, Chinese and Philippine 1 per 12, Soviet 1 per 6, Japanese 1 per 6);
  the other side scores the stored value // 12. The sample save has 2165 Japanese and 11303 Allied points.
- Bases: a base or town is worth the owner's basic VP (location record, "value to Japan" i16 at 782 and "value to
  Allies" i16 at 784) x (port size + 2 x airfield size). It scores that in full only when fully supplied, otherwise
  25% plus 75% of the supplied share (supply / supply required, at most 1; no requirement counts as fully supplied),
  rounded; this matches the manual's Rabaul example (69 at 30% supply scores 33). Columns: Base, Owner, Region,
  Value J and A (the basic VP), Port, Airfield, Supply %, Full (to the owner), Scored (to the owner, supply
  adjusted), To Japan and To Allies (the full value if that side held it). Only places with a value are listed.
- Aircraft: each enemy aircraft destroyed scores 1 VP and each heavy bomber (4 or more engines, u8 at 100 of the
  aircraft record) 2; the report sums the other side's aircraft losses (the Losses report). Only the number of enemy
  ships sunk is shown, there is no ship formula.
- Other = Score less base, aircraft and ground points. It covers ships sunk, industry damage and rules not modelled
  and can be negative, so the breakdown is an estimate; the score itself is not.
- Victory level (manual 17.1): a score ratio of 1.75 or more is a decisive victory, 1.25 or more a marginal one,
  otherwise a draw. Automatic victory (17.2) needs a ratio of 4:1 in 1943, 3:1 in 1944 and 2:1 from 1945.
- The offsets come from WiTPTracker's reader and the manual; they have not been compared with the game's own Intel
  screen yet. The code is in `witpae/victory.py`.

## History

The History tab (after Reports) shows trends over the turns you have opened, like WiTPTracker. Nothing here writes
to a save.

- What is recorded: one snapshot per game date, both sides. Side metrics: supply, fuel, resources and oil stored
  (summed over the places of the Industry report, so the totals match WiTPTracker), the production pools (manpower,
  HI, naval, merchant, armament, vehicle), the daily supply, fuel and oil allotments, the aircraft pool, aircraft
  lost this turn and in total (air, ground, flak, operations), ships sunk, damaged ships, damaged tonnage and
  damaged ships in port, mines laid, victory points. Per base: side, supply, fuel, resources and oil (only bases with some stock). Per aircraft
  model: pool and total losses. The metric table is `SIDE_METRICS` in `witpae/history.py`.
- Where: `<save folder>\history\<campaign>\<YYYYMMDD>.json.gz`, one gzip-compressed JSON file per date, written
  atomically (temporary file, then rename). A save in a folder called `autosave` uses the parent folder, so
  `SAVE\autosave\...` and `SAVE\...` share one history. The campaign is the scenario name from the save
  ("grand campaign"), lowercased. Known limitation: two campaigns of the same scenario share a folder. The player's side is not
  reliably stored in a save, so both sides are recorded and the tab filters.
- Auto-record: every save you open is recorded after it loads. The snapshot is written when no file exists for that
  date, or when the existing one came from a file with the same name (a refresh). Otherwise the existing snapshot is
  kept, so an edited copy of a save cannot overwrite a real turn; the tab then says "<date> already recorded from
  <file>" and the Record this save button (enabled only then) replaces it with the save as it is on disk. PBEM saves
  are never recorded. A recording failure (permissions, disk full) shows on the tab's status line and does not stop
  the save from opening.
- Import saves...: pick several .pws files (the dialog starts in the current save folder); each replaces the
  snapshot of its date in its own campaign folder. PBEM and unreadable files are skipped and reported ("2 imported,
  1 skipped (...)").
- Delete turn: removes the selected turn's file after asking.
- Views: Sides (a metric from the list, both sides or one) or Base (a base from the recorded ones, with a filter
  box, and Supply, Fuel, Resources or Oil). The Bases tab's History button opens the Base view for the selected
  base. The chart draws one line per side (blue Allied, red Japanese; in the Base view the colour is the owner of
  that turn); a turn without a value leaves a gap. The table lists the turns newest first with the change from the
  previous recorded turn. Base names come from the open save ("#id" if unknown).
- Aircraft view: pick a model (a filter box and a list like "A6M2 Zero (Japanese)"; the Aircraft tab's History button
  opens it for the selected model) and Pool, Lost (total), Lost in air combat, Lost on the ground, Lost to flak or
  Operational losses (all totals, not per turn). One line in the colour of the model's side. Snapshots only store
  models with a pool or losses, so a turn without the model counts as 0 once the model has appeared in the history,
  and is a gap before its first appearance.
- Events view (ported from the Events tab of WitpStaff): what happened between turns, found by comparing each pair of
  consecutive snapshots: Base captured (a base, town or minor place changed side, "Allied -> Japanese"), Ship
  arrived, Ship sunk, Land unit arrived, Air group arrived and Leader skill changed (every changed rating, such as
  "Naval 54 -> 56, Aggression 60 -> 58"). The bar filters by Type, Side and Turns (Latest, Last 3, Last 7, All: the
  newest recorded turns) and shows a count; the table (Date, Type, Side, Subject, Detail; no chart) lists the newest
  turn first. Double-click opens the subject: a place in the Bases tab, a ship in the Ships tab, a land unit, air
  group or leader in its own tab. Names come from the open save ("ship 123" when it does not know the id); an id
  found in only one of two snapshots is ignored. The code is in `witpae/events.py`.
- Event data in a snapshot: optional keys, added later and absent in older snapshots (`"version"` stays 1, so older
  editors still read the files): `places` (location id -> side id), `ships` (ship id -> 0 arrived, 1 not yet arrived,
  2 sunk), `units` (ids of arrived land units, without the fragment records of a unit split over several ships) and
  `groups` (ids of arrived air groups). They add about 38 KB to a gzipped snapshot of a late game (about 7 KB before).
  A kind of event is skipped for a pair of turns when either snapshot lacks its key. The tab then says how many turns
  were recorded by an older editor: opening the same save again refreshes its turn, and Import saves... replaces the
  snapshot of each save's date (whatever file it came from), so import the old saves again to get their events.
- Ship positions in a snapshot: the optional key `ship_hexes` (ship id -> `[x, y]`, the task force's hex or else the
  port's, for every arrived ship that has one), used by the Map tab's Ship track overlay. It is not an event key, so
  snapshots without it are not reported as recorded by an older editor. It adds about 11 KB to a gzipped snapshot of a
  late game (about 3,000 ships; 45 KB before). Turns recorded earlier have no positions until the save is opened or
  imported again.
- Leader skill changes are not stored in every snapshot (all ratings would cost about 260 KB a turn). The campaign
  folder holds one change log, `leaders.json.gz`: the ratings (7 bytes as hex) of every named leader at the latest
  recorded turn and at the turn before, and a list of changes `[date, leader id, old hex, new hex]`. Recording or
  refreshing a turn updates it: the first turn starts the log; a later turn appends a change, dated that turn, for
  each leader whose ratings differ; a refresh of the latest turn recomputes that turn's changes; recording a turn
  older than the log's date adds no leader changes (so record or import turns in date order; Import saves... sorts
  by date itself). A snapshot that is kept (not written) leaves the log alone, and Delete turn does not remove the
  turn's changes from it. The log is about 0.5 MB and is rewritten on each recorded turn. Leader events come from the
  log, dated as recorded, and obey the Turns filter by date.
- Files that cannot be read (corrupt, or another schema version) are skipped and named on the status line. Auto-record
  replaces a corrupt file for its own date but keeps one of another schema version. The snapshot has `"version": 1`; a future change of layout will raise it, and older
  editors then skip those files. A metric added later (such as "Mines laid") does not raise the version: snapshots
  recorded before it lack the key and show a gap for it.

The code is in `witpae/history.py` (snapshots and files), `witpae/events.py` (events) and `witpae/chart.py` (the line
chart).

## Intel

The Intel tab (after History) shows the game's daily text reports, like WiTPTracker's Intel page. It is read-only:
the report files are never written, and their text is only ever shown.

- Where: the game writes `asigint_YYMMDD.txt` / `jsigint_YYMMDD.txt` (SIGINT for the Allied / Japanese player) and
  `aoperationsreport_YYMMDD.txt` / `joperationsreport_YYMMDD.txt` next to the saves, plus undated copies of the
  latest turn. A save inside a folder called `autosave` uses the parent folder, as the History tab does. The date
  comes from the first line ("SIG INT REPORT FOR Dec 10, 41"), with the date in the file name as a fallback; an
  undated file is read only when no dated file has the same header date. The files are loaded when a save opens and
  by the Reload button; a missing folder or no files gives an empty tab with a message.
- Top bar: Reports of (Allied or Japanese; the side that has files, Allied if both), Turns (Latest, Last 3, Last 7
  or All newest report dates) and a count of the lines shown.
- SigInt: a Type filter, a text search and a Lines / By place switch. Lines shows Date, Type, Place, Hex, Unit and
  Detail. The types are Radio, Heavy radio, Unit located, Loaded on ship (detail is the ship, place the
  destination), Moving, Planning attack (place is the target), Troop count (detail "1,517 men"), Aircraft count and
  Ship count (wording guessed from the troop line; no sample showed them) and Other. A line no rule recognises is
  kept as Other with its full text. By place gathers the lines per place (or bare hex): radio and heavy radio
  reports, unit sightings, the last turn seen, the number of reports and the units named, to spot buildups.
- Operations: a Category filter, a text search, and Date, Category, Place, Hex and Text. The categories are
  Sighting, Submarine, Pilot, Air, Arrival, Upgrade, Base, Capture, Ship, Task force and Other, chosen by keyword
  rules where the first match wins (the table `OPS_RULES` in `witpae/intel.py` lists them). The hex is the
  "x,y" or "(x,y)" in the line; the place is the name after "near", "at", "off" and similar words.
- Combat: the game's daily after-action reports, `combatreport_YYMMDD.txt` (one file per turn holding both sides,
  plus an undated `combatreport.txt` copy handled like the other undated files; the `Combat_Events_*.txt` engine
  logs are ignored). Each action (blocks separated by lines of dashes) is one row: Date, Kind, Phase, Place, Hex,
  aircraft taking part and aircraft lost per side (destroyed, on the ground and by flak; damaged is not counted),
  Ships hit and Ships sunk, and ground losses Allied/Japanese (squads, non-combat and engineer units, guns and
  vehicles destroyed). The kinds are Air attack, Amphibious assault, Ground combat, Invasion support,
  Pre-invasion, ASW, Submarine, Sub vs sub, Bombardment, Mine field, Surface combat and Other (a block no rule
  recognises is kept, never dropped), chosen from the first line of the block by the table `KIND_RULES` in
  `witpae/combat.py`. The place is the base named in the title, or the name after "near" for an attack on a task
  force, or the name in brackets for an attack on a land unit. Filters: Kind, Involving (All, With ships sunk, With
  aircraft lost), a text search and the shared Turns choice; Reports of does not apply. Selecting a row shows the
  action's full text in the pane below (drag the divider to resize it), and the line under the table totals the
  shown actions, aircraft lost and ships sunk per side. Double-clicking a row opens its place, as above.
- Places: a line with a hex is matched to the open save's base or town at that hex (a base wins over a town in the
  same hex); a line with only a name is matched by exact name, ignoring case. Double-clicking such a row opens the
  place in the Bases tab. Other rows (a land unit, a minor place, a hex at sea) have nothing to open.
- Every column heading sorts the table; clicking it again reverses the order.

The code is in `witpae/intel.py` and, for Combat, `witpae/combat.py`.

## Map

The Map tab (after Intel) draws the game's own map art with the open save's data on top, like WiTPTracker's map. It
is read-only: nothing is written to the save or to the art.

- Art: `WPEH00.bmp`..`WPEH41.bmp` (hex grid drawn) and `WPEN00`..`41` (no grid) from the game's ART folder, found
  the way the Aircraft tab finds its pictures (`..\ART` next to the save's folder, then next to the editor). The 42
  tiles make a 9703 x 7767 px map, drawn at 12 %, 25 % (the default), 50 % or 100 % by keeping every 8th, 4th, 2nd
  or every pixel; a picture takes under a second to build and is kept until the editor closes, except the 100 % one
  (about 300 MB), which is kept only while it is shown. It
  is built when the tab is first shown. If the art is not found or cannot be read, the tab says so and the overlays are
  drawn on a plain background of the same size.
- Top bar: Background (Hexes or No hexes), Scale, Overlay, Side (All, Allied or Japanese; it does not apply to
  Combat, which is not tied to a side) and Find, which centres the map on the base or town whose name matches (exact
  name first, then a name starting with the text, then one containing it). The second row holds the filters of the
  chosen overlay. Drag the map to pan it; the mouse wheel scrolls (Shift for sideways) and
  Ctrl+wheel steps the Scale in or out around the mouse pointer.
- Locations: bases, or bases and towns (towns are hollow), by Side and Region (the same regions as the reports);
  base names are written at 50 % only (the 100 % art shows its own names).
- Search arcs: the air groups with a search patrol (Naval) or ASW patrol above 0 %, as a circle or a wedge of the
  group's search radius (dashed for ASW). The radius is the group's maximum range setting, capped by the aircraft's
  normal radius; a setting of 0 uses the normal radius. A group aboard a ship is drawn at the ship's task force (or
  port). Arc: All, Defined (a wedge from the start to the end bearing, 0 = north, clockwise) or Random (a full
  circle). Not verified in the game: a start equal to the end is taken as "Random", only one arc is stored so it is
  used for both Naval and ASW, and the range cap may differ from the game's.
- Task forces: a square per task force, with a dashed arrow to its destination when it has one.
- Support: one bar per hex that holds land units, rising from the hex centre: green when the support squads there
  cover the squads that need support, red when they do not (Allied bars sit left of the centre, Japanese right). The
  length is quadratic in the difference, as in WitpStaff: 15 squads = 1/4 hex, 60 = 1/2, 230 = 1, 500 or more = 1.5.
  It is the editor's estimate from current equipment, as on the Land Units tab, so unsaved edits show, and not the
  game's stored value. Units that are not on the map (hex 0,0) or have not arrived are left out.
- Supply: one bar per hex with a base, town or land units, as in WitpStaff: green when the supply available covers
  the supply required, red when it does not. A base counts its stock against its requirement, which already includes
  the land units based there; units in the hex that are not based there add their own supplies and requirement. A
  hex with no base sums its units. A hex shows when something is required there, a unit is short of supplies or the
  base spoils supply. The length is quadratic and asymmetric: a surplus of 2500 is 1/4 hex, 11000 is 1/2, 45000 is 1
  and 100000 or more is 1.5; a lack is steeper, 10000 or more being 1.5. A dark red circle, larger with more of them,
  marks units short of supplies, and a pink triangle beside the bar a base that spoils supply. Clicking a hex that
  lacks supply or has units short also lists the nearest bases and towns of that side with more than 20000 spare,
  by straight-line distance in hexes (terrain, sea and the enemy are ignored). Supply carried on ships is not counted.
- Transport: ports WitpStaff's naval transport view, per port (a base or town with port size above 0) two bars side
  by side: green the shipping capacity in harbour, red what waits there to be shipped, on one scale so they compare
  directly; the Mode filter picks Troops or Bulk. Capacity is that of the ship class (troop, cargo and fuel/oil),
  for arrived ships of the port's side that are docked there or in a task force in the port's hex (a task force at
  sea in that hex counts as in harbour). Carriers (CVB, CV, CVL, CVE), SSX, AE, AKE, AO, AGC, LCI(G), LCI(M), LCI(R)
  and LSM(R) never use their troop or cargo space, so only their liquid capacity counts. Capacity already taken by
  loaded cargo is not known and is ignored. Troops: the need is that of the land units at the port that are not
  embarked or on the march and have a target other than the port, from their current equipment as the manual
  (6.3.2) loads it: squads (Squad and Engineer devices) take troop space of load x count, other equipment cargo
  space of load x count, doubled for medium (load 5 to 8) and tripled for heavy (9 and up); vehicles, AFVs and
  Motorized Support are always heavy. Such a unit may not really want ships (WitpStaff warns of the same), so the
  red bar is a heuristic. The green bar adds troop and cargo capacity. Bulk: the need is the port's resources, oil
  and fuel plus its supply surplus (supply over what is required, never below 0) against cargo plus fuel/oil
  capacity. The length is quadratic like the others: Troops 20000 is 1 hex and 45000 or more 1.5 (loads and
  capacities are in the same units, but a busy port holds far more space than its units need),
  Bulk 50000 is 1 hex and 112500 or more 1.5. Clicking a hex lists, for both modes, the ships and capacity, the
  units waiting with their troop and cargo load and target, and the bulk stocks.
- Ship track (ported from the Ship History tab of WitpStaff): where one ship has been over the recorded turns of the
  History tab. The Ship box and Find match the ship by name over the ships of the open save (exact name, then one
  starting with the text, then one containing it; ships that have a recorded track come first) and centre the map on
  its latest position; the Ships tab's Track on map button opens the overlay for the selected ship. Turns (Latest,
  Last 3, Last 7, All) keeps the newest recorded turns. The track is drawn in the ship's side colour: an arrow
  between two consecutive positions that differ, a small dot for each turn it stayed in the same hex (repeated dots
  spread around the hex, so a long stay shows as a cluster) and a larger hollow circle on the latest position. The
  summary reads "<name>: <n> turns recorded, <m> moves". Clicking a hex lists the dates the shown ship was in it.
  Positions exist only for turns recorded by this version of the editor; open or import saves to record them. A turn
  where the ship is missing (not yet arrived, or sunk) leaves a gap, and the arrow joins the positions on either side.
- Combat: a diamond per action of the combat reports that has a hex, filtered by Kind (Submarine and ASW are the
  tracker's enemy subs) and Turns (Latest, Last 3, Last 7 or All).
- Click a hex to ring it and list, below the map, the places, land units (with their support and need), support
  totals, supply, transport, task forces, air groups searching from it and combat actions in it, whatever overlay
  is shown.
- The hex of a pixel is `x * 42 - 6` (plus 21 on odd rows) by `y * 38 - 18` at full size; Pearl Harbor lands on Oahu.

The code is in `witpae/mapview.py` (art, hexes and the overlay data) and the Map section of `witpae_editor.py`.

## Backups

Always keep a copy of your saves before editing. Prefer saving to a new file
name rather than over the original, and test unverified fields on a copy.
