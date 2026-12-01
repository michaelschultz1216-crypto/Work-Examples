BLACKTHORN ARENA: REFORGED — SAVE EDITOR v0.8 (COMBAT + APPEARANCE)
==================================================================

* Combat tab replaces Weapon mastery and has three sections:
  Base Stats (BS), Weapon Mastery, and Class Skills.
* Base Stats moves six BS attributes and attribute XP out of Character & stats.
  Double-click the field to edit as before, after creating a backup.
* Weapon Mastery keeps editing levels and mastery XP as before.
* Class Skills lists saved active (spells) and passive (talents) IDs and levels;
  skill-set IDs and unspent skill-point balance are shown. This section is
  read-only pending identification of class progression data. Skill reset is
  already provided in-game by item ID 766 (Amnesia Potion).
* Appearance editing and Body Proportions are both retained in v0.8.
* Item catalog updated with 13 equipment IDs plus Amnesia Potion (766).
* Total catalog: 147 distinct item IDs.
* Unknown equipment quality was left unspecified; do not assume rarity.
* Previous save backups, atomic file writes, and RoleLib support remain intact.

RETAINED FROM PREVIOUS v0.8 BUILD — BODY PROPORTIONS
============================================================

NEW: Body proportions tab. Select a gladiator to view all existing UMA DNA sliders
(height, eyeSpacing, breastSize, gluteusSize, breastCleavage, and others).
Double-click a row or press Edit selected proportion to set an integer 0–255.
The editor preserves all other UMA data and continues to require making a backup
before editing. Not every NPC has a UMA recipe; those characters show no sliders.

The current package includes 147 cataloged item IDs.

BLACKTHORN ARENA: REFORGED — SAVE EDITOR v0.7 (ABILITY UPDATE)
============================================

ABILITY UPDATE (v0.7)
---------------------
* New buff IDs: HealingLight and EnvenomedWeapon.
* HealingLight: level 1/2/3 grants +4/+6/+8 HP restoration and
  +2/+3/+4 SP restoration.
* EnvenomedWeapon: level 1/2/3 deals 3/4/5 poison damage each second
  for 5 seconds.
* Buffs tab: select an existing buff and click Edit level... to change
  its saved level, preserving its duration and other properties.
* Both abilities can be added through Add known buff... with permanent
  duration (-1) and initial level 1, then adjusted with Edit level....
* These effects are documented for levels 1-3; the editor permits
  higher positive levels but their effects are unknown.

Experimental Windows GUI editor for BOTH arena sav.dat and custom-gladiator
RoleLib.dat. Requires Python 3.9+ with Tkinter (usually included in Python
for Windows). No third-party packages required.

NEW IN v0.7 — EXPANDED CONFIRMED BUFF CATALOG
------------------------------------------------
* The searchable Add Known Buff catalog now includes 14 IDs.
* All six original buffs are confirmed; the incorrect oil-ID warning from v0.5
  has been removed. The six new entries are:
  - DeathImmunePotion: Ignore death once.
  - NorthumbriaAleBuff: -1 Perception, +4 Strength, +9 Accuracy.
  - DeliciousSoup: +6 Accuracy, +4% critical-hit rate.
  - VisceralSoup: +0.3 SP restoration, +3% sharp resistance.
  - Lizard oil: +10% damage against lizards.
  - Insect oil: +10% damage against insects.
* Original six retained: SnakeDishes, Animal oil, Human oil, Elf oil,
  Orc oil, Mythological oil (all user-confirmed).
* Add known buff inserts the documented buff record with duration=-1.0.
* Buffs tab still supports viewing, editing duration, making permanent,
  removing, and adding custom internal IDs.
* NOTE: "Ignore death once" describes a limited-use effect. Setting duration
  to -1 may prevent time expiry but does not guarantee unlimited death saves.
* Character stats, traits, talents, equipment, arena saves, RoleLib, mandatory
  backups, and overwrite checks all remain unchanged.

BUFF EDITING QUICK START
------------------------
1. Close the game. Open sav.dat or RoleLib.dat and click Make Backup.
2. Select a gladiator, switch to Buffs, click Add known buff.
3. Select the desired ID and click Choose selected.
4. Save Changes and inspect the result in-game.
5. For an existing temporary effect, use Make permanent to set duration=-1.

NEW IN v0.4 — TRAIT DATABASE AND SEARCH
-----------------------------------------
* 83 trait catalog entries (including disputed/older unverified references).
* 40 user-identified ID mappings with detailed descriptions, incorporating the
  most recent corrections and identification of Kana's Shortsighted (ID 73).
* Existing character trait list displays names, categories and effect summaries.
  Select a trait to see the complete effect below the list.
* "Browse / add trait..." opens a searchable selector. Search by numeric ID,
  name, category, or effect (e.g. "poison", "accuracy", or "100%").
* Filter the selector to Combat, Training, Profession, Drawback, Morale, Magic,
  Utility, or Disputed. Filters can be combined with a text search.
* Numeric IDs 82 Lazy, 83 Loyal, 100 Bellicose, 101 Craven, 102 Light Foot,
  250 Overcareful, 305 Blunt Strike Mastery, 306 Inborn Drillmaster, and
  307 Inborn Warden are corrected to your latest identifications.
* Earlier conflicting mappings 98, 99, 148, 88, and 94 remain in the catalog
  but are explicitly labeled disputed and prompt for confirmation when added.
* All identified Inborn traits describe +100% proficiency growth. Earlier
  reports for '+' variants are retained as distinct IDs.
* ID 77 (Impulsive) has unknown exact penalty percentages. We do not guess.

Trait descriptions are based on user-identified examples and community-reported
mappings; not independently extracted from the game's item/trait definitions.
The editor preserves unknown numeric traits intact. Adding a trait the game
rejects could destabilize the save, so always keep the backups.

ROLE LIBRARY SUPPORT (RETAINED FROM v0.3)
-------------------------
RoleLib.dat is NOT a regular arena save: it has a leading ASCII '0' followed by
an array of custom character records. This editor now reads that format and
writes the leading '0' back exactly. The two records in the supplied library
are Firax and Kana, both level 1. It automatically disables the team 0 filter
when RoleLib.dat is loaded (both library roles have team 4).

The library stores STARTING TEMPLATES. Edits may affect characters selected for
future campaigns, but will not retroactively modify characters already copied
into your running campaign. Confirm importing in a NEW campaign works before
relying on heavily modified library records. Some stats may be recalculated.

QUICK START
-----------
1. CLOSE the game completely.
2. Extract the ZIP. Double-click Run_Blackthorn_Editor.bat.
3. Click 'Open save / RoleLib...' and select either:
   - sav.dat for an ongoing arena campaign, or
   - RoleLib.dat for custom gladiators available at new-game setup.
4. Click '1. Make Backup'. All editing controls are disabled before this.
5. Select Firax or Kana (RoleLib), then open 'Character & stats'. Expand
   'humanAttribute' to edit Strength/Endurance/Agility/Precision/Intelligence/
   Willpower individually by double-clicking the attribute's value.
6. Use Buffs > Add known buff... to insert a permanent SnakeDishes buff.
   Use Edit duration or Make permanent for existing buffs.
7. Use Traits > Browse / add trait... to search known trait IDs by name,
   description, or category. For instance, search "magic" for trait 318.
8. You can also edit level, currentExperience, potentialPoint, skillPoint,
   traitPoint; weapon mastery and XP; equipment IDs; and talents.
9. Click '2. Save Changes'. Launch the game and TEST THE IMPORT into a NEW game.

FEATURES
--------
* Supports arena sav.dat JSON and 0-prefixed RoleLib.dat JSON arrays.
* Character stats, experience, level, skill points, and profession skills.
* Seven named weapon masteries, plus separate mastery XP values.
* Equipped armor / weapons and reserve weapons with 32 known equipment IDs.
* Add, remove and view traits with names, full effects, searchable categories,
  and disputed-ID warnings.
* Add, remove and edit talent levels (not all effects are verified).
* Add known/custom permanent buffs, edit existing durations, or remove buffs.
* Raw/advanced scalar editing for other record fields.
* Backups before any edit and before EVERY save, with hash checks and atomic
  replacement to avoid partial writes. File modifications by other programs
  trigger an error rather than silently overwriting newer data.

IMPORTANT LIMITATIONS
---------------------
* Equipment IDs are template identifiers, not per-item editable stats.
* Changing base attributes does not automatically recompute derived fields
  (HP, Power, stamina, etc.). The game may recalculate or reject unusual values.
* Unknown traits remain numeric. Some old trait IDs have conflicting reports.
  ID 77 effect magnitudes remain unknown.
* We do NOT know whether the game validates/clamps custom character stats
  when importing library roles; test with a small modification first.
* Avoid modifying unitId, id, team, instanceId, or other reference keys.
* Editing RoleLib does NOT modify characters in already-started games.
* Backups should be retained until the edited files work in-game.

BACKUPS
-------
For a filename exactly 'sav.dat', the first backup is 'savPreEdit.dat'.
For 'RoleLib.dat', the first backup is 'RoleLib.dat.preedit.bak'.
If either exists, the editor makes a uniquely named backup instead; it NEVER
silently overwrites an existing backup. Additional backups named *.presave.bak
(or timestamped suffixes) are created before each save.

CATALOGS
--------
JSON catalogs/items.json, catalogs/traits.json, catalogs/talents.json, and
catalogs/buffs.json can be extended with new entries. Buffs use STRING
IDs rather than numeric IDs. If you verify an oil ID, update the catalog ID
exactly as it appears in the saved buffs array and set key_verified=true.

This ZIP does not contain the user's save or library file. The program only
reads and edits a file selected explicitly by the user.


V0.7 — INVENTORY / ITEM CATALOG
--------------------------------
Open an arena save and create a backup. Use the Inventory tab to browse all
shared troop inventory stacks, filter by item name or ID, click the Slot heading
to toggle numeric slot sorting (ascending/descending), add an item by numeric
ID, select a catalog item, edit a stack quantity, or remove a stack. Add Item
creates a new stack at the lowest free nonnegative slot with isNew=true.
Other stacks and their slot indices are left unchanged. In-game stacking and
inventory capacity constraints are not yet known: test edited saves in-game.
The 24 discovered crafting materials, gems and foods have been added to the
existing 32 equipment catalog entries. Uncataloged IDs are still editable.
RoleLib files have no troop inventory; these controls are disabled for RoleLib.
Buff and trait selection show names and effects, without verification tags.


VERSION 0.9 — APPEARANCE TAB
- Select a gladiator, then open Appearance. Double-click any wardrobe slot to edit its UMA recipe string.
- Bra and UnderCloth are included when present; e.g. F_Bra01_Recipe and FemaleUnderwear2.
- Empty text clears the reference in the saved wardrobe. The game may regenerate it; invalid recipe names may cause missing visuals.
- Continue to make a backup before editing. This does not repair modified game resource files.
