
from __future__ import annotations

import argparse
from datetime import datetime
from contextlib import closing
import gzip
import hashlib
import math
import os
from pathlib import Path
import re
import shutil
import sqlite3
import struct
import tempfile
from typing import Dict, Optional

KNOWN_HUMANS = {
    "Albus", "Irene", "Sion", "Heissing", "Anne", "Ray", "Giselle",
    "Kylie", "Leton", "Bianca", "Alisa",
}
DISPLAY_NAMES = {"Heissing": "Heixing"}
UI_ORDER = (
    "Albus", "Irene", "Sion", "Heissing", "Anne", "Ray", "Giselle",
    "Kylie", "Leton", "Bianca", "Alisa",
)


def read_varint(buf, start, end):
    number, shift, index = 0, 0, start
    while index < end and shift < 70:
        part = buf[index]
        index += 1
        number |= (part & 0x7f) << shift
        if part < 128:
            return number, index
        shift += 7
    raise ValueError("Corrupt protobuf varint")


def fields(buf, start, end):
    index = start
    while index < end:
        key, at = read_varint(buf, index, end)
        tag, wire = key >> 3, key & 7
        if not tag:
            raise ValueError("Unexpected zero protobuf tag")
        if wire == 0:
            value, after = read_varint(buf, at, end)
        elif wire == 1:
            after = at + 8
            if after > end:
                raise ValueError("Truncated 64-bit protobuf value")
            value = struct.unpack_from("<d", buf, at)[0]
        elif wire == 2:
            length, at = read_varint(buf, at, end)
            after = at + length
            value = (at, length)
        elif wire == 5:
            after = at + 4
            if after > end:
                raise ValueError("Truncated 32-bit protobuf value")
            value = struct.unpack_from("<f", buf, at)[0]
        else:
            raise ValueError(f"Unsupported protobuf wire type: {wire}")
        if after > end:
            raise ValueError("Protobuf field exceeds its enclosing message")
        yield index, tag, wire, value, after
        index = after


def _one_field(records, tag, wire, context):
    found = [f for f in records if f[1] == tag and f[2] == wire]
    if len(found) != 1:
        raise ValueError(f"Unexpected {context}: expected one field {tag}/{wire}, found {len(found)}")
    return found[0]


def find_actors(buf):
    """Find deployed human actors in the most recent mission snapshot.

    HP and Act: serialized double properties in actor field 4.
    Max HP: actor field 40 varint (confirmed against the supplied edited-HP
    reference; field 40 holds original max HP where 'HP' was manually 5000).
    Defeated: actor field 11 and container grouping 5 (up) / 6 (down).
    """
    top = list(fields(buf, 0, len(buf)))
    latest = _one_field(top, 29, 2, "current mission snapshot")
    start, length = latest[3]
    snapshot = list(fields(buf, start, start + length))
    object_data = _one_field(snapshot, 5, 2, "mission object container")
    start, length = object_data[3]
    found = {}
    for actor in fields(buf, start, start + length):
        if actor[1] not in (5, 6) or actor[2] != 2:
            continue
        actor_start, actor_len = actor[3]
        raw = buf[actor_start:actor_start + actor_len]
        matches = re.findall(rb"ObjectInfo/([A-Za-z]+)", raw)
        names = [n.decode("ascii") for n in matches if n.decode("ascii") in KNOWN_HUMANS]
        if len(names) != 1:
            continue
        name = names[0]
        if name in found:
            raise ValueError(f"Duplicate playable actor: {name}")
        child = list(fields(buf, actor_start, actor_start + actor_len))
        prop = _one_field(child, 4, 2, f"properties for {name}")
        flag = _one_field(child, 11, 0, f"KO flag for {name}")
        max_hp_field = _one_field(child, 40, 0, f"maximum HP for {name}")
        props_start, props_length = prop[3]
        property_values = {}
        for record in fields(buf, props_start, props_start + props_length):
            if record[1] != 5 or record[2] != 2:
                continue
            item_start, item_len = record[3]
            entries = list(fields(buf, item_start, item_start + item_len))
            key = _one_field(entries, 1, 2, f"property name for {name}")[3]
            key_start, key_len = key
            key_bytes = bytes(buf[key_start:key_start + key_len])
            if key_bytes not in (b"HP", b"Act"):
                continue
            number_field = _one_field(entries, 3, 1, f"{key_bytes!r} value for {name}")
            number_offset = number_field[0] + 1
            if buf[number_field[0]] != 0x19:
                raise ValueError(f"Unexpected number encoding for {name}/{key_bytes!r}")
            property_values[key_bytes.decode("ascii")] = (number_offset, number_field[3])
        if set(property_values) != {"HP", "Act"}:
            raise ValueError(f"Could not uniquely identify HP and Act for {name}")
        max_hp = max_hp_field[3]
        hp = property_values["HP"][1]
        action_time = property_values["Act"][1]
        if not (0 < max_hp <= 1000000) or not math.isfinite(hp) or not math.isfinite(action_time):
            raise ValueError(f"Invalid health/time values for {name}")
        flag_pos = flag[0] + 1
        if buf[flag[0]] != 0x58 or buf[flag_pos] not in (0, 1):
            raise ValueError(f"Unsupported knockout encoding for {name}")
        if flag[3] not in (0, 1) or buf[actor[0]] not in (0x2a, 0x32):
            raise ValueError(f"Unexpected active/KO state for {name}")
        if (actor[1] == 5) != (flag[3] == 0):
            raise ValueError(f"Inconsistent knockout state for {name}")
        found[name] = {
            "hp_pos": property_values["HP"][0],
            "old_hp": hp,
            "max_hp": max_hp,
            "at_pos": property_values["Act"][0],
            "old_at": action_time,
            "tag_pos": actor[0],
            "tag": actor[1],
            "flag_pos": flag_pos,
            "flag": flag[3],
        }
    if not found:
        raise ValueError("No supported human actors in the current mission")
    return found


def load_mission(path):
    """Read-only inspection: mission ID, uncompressed bytes, actor records."""
    path = Path(path).resolve()
    if not path.is_file():
        raise FileNotFoundError(path)
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        rows = db.execute(
            "SELECT missionSaveID, CAST(saveData AS BLOB) FROM missionSaveData"
        ).fetchall()
    if len(rows) != 1:
        raise ValueError(f"Expected one missionSaveData row, found {len(rows)}")
    mission_id, compressed = rows[0]
    if not compressed or not compressed.startswith(b"\x1f\x8b"):
        raise ValueError("Mission data is not the expected gzip format")
    data = bytearray(gzip.decompress(compressed))
    return mission_id, data, find_actors(data)


def _normalize_edits(hp_modifications, at_modifications, actors):
    def name_lookup(name):
        internal = "Heissing" if name == "Heixing" else name
        if internal not in actors:
            raise ValueError(f"Character is not deployed: {name}")
        return internal

    hp = {}
    for name, number in (hp_modifications or {}).items():
        internal = name_lookup(name)
        try:
            value = float(number)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Invalid HP for {name}: {number}") from exc
        if not math.isfinite(value) or not 1 <= value <= 100000:
            raise ValueError(f"{name}: HP must be between 1 and 100,000")
        hp[internal] = value
    at = {}
    for name, number in (at_modifications or {}).items():
        internal = name_lookup(name)
        try:
            value = float(number)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Invalid AT for {name}: {number}") from exc
        if value != 0.0:
            raise ValueError("This editor currently supports setting AT to 0 only")
        if actors[internal]["flag"] and internal not in hp:
            raise ValueError(f"{name} is down: restore HP first before setting AT to 0")
        at[internal] = 0.0
    if not hp and not at:
        raise ValueError("No changes were selected")
    return hp, at


def edit_save(source, output, hp_modifications=None, at_modifications=None):
    """Write validated changes to a NEW file, without touching source."""
    source, output = Path(source).resolve(), Path(output).resolve()
    if source == output:
        raise ValueError("Output must differ from original")
    if output.exists():
        raise FileExistsError(f"Output already exists: {output}")

    mission_id, data, original = load_mission(source)
    hp_edits, at_edits = _normalize_edits(hp_modifications, at_modifications, original)
    for name, new_hp in hp_edits.items():
        actor = original[name]
        struct.pack_into("<d", data, actor["hp_pos"], new_hp)
        data[actor["flag_pos"]] = 0
        data[actor["tag_pos"]] = 0x2a
    for name, new_at in at_edits.items():
        struct.pack_into("<d", data, original[name]["at_pos"], new_at)

    changed = find_actors(data)
    if set(changed) != set(original):
        raise AssertionError("Deployed character set changed unexpectedly")
    for name, actor in original.items():
        expected_hp = hp_edits.get(name, actor["old_hp"])
        expected_at = at_edits.get(name, actor["old_at"])
        expected_flag = 0 if name in hp_edits else actor["flag"]
        expected_tag = 5 if name in hp_edits else actor["tag"]
        newer = changed[name]
        if (newer["old_hp"] != expected_hp or newer["old_at"] != expected_at
                or newer["flag"] != expected_flag or newer["tag"] != expected_tag
                or newer["max_hp"] != actor["max_hp"]):
            raise AssertionError(f"Post-edit data mismatch for {name}")

    try:
        shutil.copy2(source, output)
        with closing(sqlite3.connect(output)) as db:
            db.execute(
                "UPDATE missionSaveData SET saveData=? WHERE missionSaveID=?",
                (sqlite3.Binary(gzip.compress(data, compresslevel=6, mtime=0)), mission_id),
            )
            db.commit()
            if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise AssertionError("SQLite integrity_check failed")
            saved = db.execute(
                "SELECT CAST(saveData AS BLOB) FROM missionSaveData WHERE missionSaveID=?",
                (mission_id,),
            ).fetchone()[0]
            if gzip.decompress(saved) != data:
                raise AssertionError("Saved mission bytes differ from validated edits")
        _, _, saved_actors = load_mission(output)
        if any(saved_actors[n]["old_hp"] != a["old_hp"] or
               saved_actors[n]["old_at"] != a["old_at"] or
               saved_actors[n]["flag"] != a["flag"]
               for n, a in changed.items()):
            raise AssertionError("Saved character values do not match")
    except Exception:
        output.unlink(missing_ok=True)
        raise
    return {
        "hp": {name: (original[name]["old_hp"], value) for name, value in hp_edits.items()},
        "at": {name: (original[name]["old_at"], value) for name, value in at_edits.items()},
    }


def _archive_name(path):
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    for suffix in range(100):
        tail = f"_{stamp}" if suffix == 0 else f"_{stamp}_{suffix}"
        candidate = path.with_name("gamePreEdit" + tail + ".sav")
        if not candidate.exists():
            return candidate
    raise FileExistsError("Too many backup files with the same timestamp")


def _file_digest(path):
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _mission_row(db):
    rows = db.execute("SELECT missionSaveID, CAST(saveData AS BLOB) FROM missionSaveData").fetchall()
    if len(rows) != 1:
        raise ValueError(f"Expected one current mission, found {len(rows)}")
    return rows[0]


def make_pre_edit_backup(source):
    """Create gamePreEdit.sav without renaming/removing game.sav.

    Uses SQLite's consistent online backup API instead of raw byte copying,
    which is safer if the game has a read handle open. Source changing during
    backup is rejected and won't unlock editing.
    Returns (backup_path, archive_path_or_None, source_sha256).
    """
    source = Path(source).resolve()
    if source.name.lower() != "game.sav" or not source.is_file():
        raise ValueError("Select an existing file named game.sav")
    backup = source.with_name("gamePreEdit.sav")
    archive = None
    fd, temp_name = tempfile.mkstemp(prefix=".troubleshooter_backup_", suffix=".sav", dir=source.parent)
    os.close(fd)
    temp = Path(temp_name)
    temp.unlink()
    initial_hash = _file_digest(source)
    try:
        read_db = sqlite3.connect(source.as_uri() + "?mode=ro", uri=True, timeout=3)
        try:
            write_db = sqlite3.connect(temp, timeout=3)
            try:
                read_db.backup(write_db)
            finally:
                write_db.close()
        finally:
            read_db.close()
        # sqlite3.Connection.__exit__ does NOT close the connection on Windows.
        # Close before os.replace(temp, backup), or WinError 32 may occur.
        with closing(sqlite3.connect(temp)) as check:
            if check.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("The newly created backup failed its SQLite integrity check")
        # Detect intervening mission autosave, or any other update to game.sav.
        if _file_digest(source) != initial_hash:
            raise RuntimeError("game.sav changed during backup. Stop gameplay and try again.")
        original_id, original_data, _ = load_mission(source)
        backed_id, backed_data, _ = load_mission(temp)
        if original_id != backed_id or original_data != backed_data:
            raise RuntimeError("Backup battle state does not match game.sav; try again after closing the game")
        if backup.exists():
            archive = _archive_name(backup)
            backup.rename(archive)
        try:
            os.replace(temp, backup)
        except Exception:
            if archive and archive.exists() and not backup.exists():
                archive.rename(backup)
            raise
        return backup, archive, initial_hash
    finally:
        temp.unlink(missing_ok=True)


def overwrite_after_backup(source, backup, expected_hash, hp_modifications=None, at_modifications=None):
    """Atomically UPDATE the existing game.sav SQLite record, without rename.

    Refuses to edit if game.sav has changed since Make backup. A failed
    transaction leaves the original and saved backup unmodified.
    """
    source = Path(source).resolve()
    backup = Path(backup).resolve()
    if source.name.lower() != "game.sav" or backup != source.with_name("gamePreEdit.sav"):
        raise ValueError("A matching gamePreEdit.sav backup is required")
    if not backup.is_file() or not source.is_file():
        raise FileNotFoundError("Missing game.sav or gamePreEdit.sav. Make a fresh backup")
    if _file_digest(source) != expected_hash:
        raise RuntimeError("game.sav changed since the backup was made. Reload it and make a NEW backup before editing")
    fd, temp_name = tempfile.mkstemp(prefix=".troubleshooter_validated_", suffix=".sav", dir=source.parent)
    os.close(fd)
    temp = Path(temp_name)
    temp.unlink()
    try:
        summary = edit_save(backup, temp, hp_modifications, at_modifications)
        with closing(sqlite3.connect(backup)) as db:
            mission_id, original_blob = _mission_row(db)
        with closing(sqlite3.connect(temp)) as db:
            edit_id, edited_blob = _mission_row(db)
        if edit_id != mission_id:
            raise AssertionError("Mission ID changed during staging")
        db = sqlite3.connect(source, timeout=3)
        try:
            db.execute("BEGIN IMMEDIATE")
            # Check after securing the writer lock: an autosave can occur
            # between initial fingerprinting and BEGIN IMMEDIATE.
            if _file_digest(source) != expected_hash:
                raise RuntimeError("game.sav was modified after backup; no changes applied")
            current_id, current_blob = _mission_row(db)
            if current_id != mission_id or current_blob != original_blob:
                raise RuntimeError("Current mission changed after backup; no changes applied")
            db.execute("UPDATE missionSaveData SET saveData=? WHERE missionSaveID=?",
                       (sqlite3.Binary(edited_blob), mission_id))
            if db.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                raise AssertionError("Integrity check failed; edit will be rolled back")
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()
        _, _, saved_actors = load_mission(source)
        _, _, staged_actors = load_mission(temp)
        for name, actor in staged_actors.items():
            saved = saved_actors[name]
            if any(saved[k] != actor[k] for k in ("old_hp", "old_at", "flag", "tag", "max_hp")):
                raise AssertionError(f"Failed to verify saved values for {name}")
        return summary
    finally:
        temp.unlink(missing_ok=True)


def run_gui():
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    class SaveEditor(tk.Tk):
        def __init__(self):
            super().__init__()
            self.title("Troubleshooter — Mission Editor")
            self.geometry("1020x645")
            self.minsize(865, 490)
            self.path: Optional[Path] = None
            self.actors = {}
            self.pending_hp = {}
            self.pending_at = {}
            self.rows = {}
            self.row_buttons = {}
            self.backup_ready = False
            self.backup_path: Optional[Path] = None
            self.backup_hash: Optional[str] = None
            style = ttk.Style(self)
            if "vista" in style.theme_names():
                style.theme_use("vista")
            self.columnconfigure(0, weight=1)
            self.rowconfigure(2, weight=1)

            head = ttk.Frame(self, padding=(20, 17, 20, 12))
            head.grid(row=0, column=0, sticky="ew")
            head.columnconfigure(0, weight=1)
            ttk.Label(head, text="Mission save editor", font=("Segoe UI", 18, "bold")).grid(
                row=0, column=0, sticky="w")
            ttk.Label(head, text="Restore to actual Max HP  ·  Set Action Time to 0  ·  Offline company only").grid(
                row=1, column=0, sticky="w", pady=(4, 0))

            source = ttk.Frame(self, padding=(20, 0, 20, 12))
            source.grid(row=1, column=0, sticky="ew")
            source.columnconfigure(0, weight=1)
            self.file_text = tk.StringVar(value="Open the game's offline game.sav to begin")
            ttk.Label(source, textvariable=self.file_text, wraplength=735).grid(
                row=0, column=0, sticky="ew", padx=(0, 10))
            ttk.Button(source, text="Open game.sav…", command=self.open_file).grid(
                row=0, column=1, sticky="e")

            panel = ttk.LabelFrame(self, text="Deployed squad · latest mission snapshot", padding=12)
            panel.grid(row=2, column=0, sticky="nsew", padx=20)
            panel.rowconfigure(0, weight=1)
            panel.columnconfigure(0, weight=1)
            self.canvas = tk.Canvas(panel, highlightthickness=0, borderwidth=0)
            self.canvas.grid(row=0, column=0, sticky="nsew")
            scroll = ttk.Scrollbar(panel, orient="vertical", command=self.canvas.yview)
            scroll.grid(row=0, column=1, sticky="ns")
            self.canvas.configure(yscrollcommand=scroll.set)
            self.list_container = ttk.Frame(self.canvas, padding=(5, 5, 5, 2))
            window = self.canvas.create_window((0, 0), window=self.list_container, anchor="nw")
            self.list_container.bind("<Configure>",
                                     lambda _e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
            self.canvas.bind("<Configure>",
                             lambda e: self.canvas.itemconfigure(window, width=e.width))
            ttk.Label(self.list_container, text="No save loaded. Open game.sav to see your squad.").grid(
                row=0, column=0, pady=55)

            lower = ttk.Frame(self, padding=(20, 12, 20, 17))
            lower.grid(row=3, column=0, sticky="ew")
            lower.columnconfigure(0, weight=1)
            ttk.Label(lower, text="Step 1: Make backup (unlocks all controls). Step 2: Stage HP / AT changes."
                      " Step 3: Save to game.sav. Close the game before saving; game locks may prevent writes.",
                      wraplength=940).grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 11))
            bulk = ttk.Frame(lower)
            bulk.grid(row=1, column=0, columnspan=4, sticky="ew")
            bulk.columnconfigure(4, weight=1)
            self.make_backup_btn = ttk.Button(bulk, text="1. Make backup", command=self.make_backup,
                                              state="disabled")
            self.make_backup_btn.grid(row=0, column=0, padx=(0, 15))
            self.all_hp = ttk.Button(bulk, text="Restore all HP", command=self.restore_all,
                                     state="disabled")
            self.all_hp.grid(row=0, column=1, padx=(0, 8))
            self.all_at = ttk.Button(bulk, text="Set all AT to 0", command=self.ready_all,
                                     state="disabled")
            self.all_at.grid(row=0, column=2, padx=(0, 8))
            self.undo = ttk.Button(bulk, text="Clear staged changes", command=self.reset,
                                   state="disabled")
            self.undo.grid(row=0, column=3, padx=(0, 10))
            self.apply = ttk.Button(bulk, text="2. Save changes to game.sav",
                                    command=self.apply_changes, state="disabled")
            self.apply.grid(row=0, column=5, sticky="e")
            self.status = tk.StringVar(value="Open a save, then press Make backup to unlock HP / AT editing.")
            ttk.Label(lower, textvariable=self.status, wraplength=920).grid(
                row=2, column=0, columnspan=4, sticky="w", pady=(12, 0))

        def open_file(self):
            path = filedialog.askopenfilename(
                parent=self, title="Select OFFLINE game.sav",
                filetypes=[("Troubleshooter saves", "*.sav"), ("All files", "*.*")],
            )
            if path:
                self._load(Path(path))

        def _load(self, path):
            try:
                if path.name.lower() != "game.sav":
                    raise ValueError("Select the original game.sav (not a renamed backup or sample)")
                _, _, actors = load_mission(path)
            except Exception as exc:
                messagebox.showerror("Cannot open mission save", str(exc), parent=self)
                return
            self.path = path
            self.actors = actors
            self.backup_ready = False
            self.backup_path = None
            self.backup_hash = None
            self.pending_hp.clear()
            self.pending_at.clear()
            self.file_text.set(str(path))
            self.render_actors()
            self._refresh()

        def make_backup(self):
            if not self.path:
                return
            try:
                backup, archive, fingerprint = make_pre_edit_backup(self.path)
                _, _, actors = load_mission(backup)
            except Exception as exc:
                messagebox.showerror("Backup failed", str(exc), parent=self)
                return
            self.actors = actors
            self.backup_path = backup
            self.backup_hash = fingerprint
            self.backup_ready = True
            self.pending_hp.clear()
            self.pending_at.clear()
            self.render_actors()
            self._refresh()
            note = f"Backup created: {backup.name}. HP / AT editing is now enabled."
            if archive:
                note += f" Previous backup archived as {archive.name}."
            self.status.set(note)

        def render_actors(self):
            for child in self.list_container.winfo_children():
                child.destroy()
            self.rows = {}
            self.row_buttons = {}
            cols = (("CHARACTER", 0), ("HP / MAX HP", 1), ("ACTION TIME", 2),
                    ("STATUS", 3), ("HP CONTROL", 4), ("AT CONTROL", 5))
            for title, col in cols:
                ttk.Label(self.list_container, text=title,
                          font=("Segoe UI", 9, "bold")).grid(
                    row=0, column=col, sticky="w", padx=(4, 14), pady=(0, 12))
            self.list_container.columnconfigure(0, weight=1)
            names = sorted(self.actors,
                           key=lambda n: UI_ORDER.index(n) if n in UI_ORDER else 99)
            for index, name in enumerate(names, 1):
                actor = self.actors[name]
                display = DISPLAY_NAMES.get(name, name)
                hp_text = tk.StringVar()
                at_text = tk.StringVar()
                state_text = tk.StringVar()
                ttk.Label(self.list_container, text=display,
                          font=("Segoe UI", 10, "bold")).grid(
                    row=index, column=0, sticky="w", padx=(4, 14), pady=7)
                ttk.Label(self.list_container, textvariable=hp_text).grid(
                    row=index, column=1, sticky="w", padx=(4, 14), pady=7)
                ttk.Label(self.list_container, textvariable=at_text).grid(
                    row=index, column=2, sticky="w", padx=(4, 14), pady=7)
                ttk.Label(self.list_container, textvariable=state_text).grid(
                    row=index, column=3, sticky="w", padx=(4, 14), pady=7)
                hp_button = ttk.Button(self.list_container, text="Restore HP",
                                       command=lambda n=name: self.restore(n), state="disabled")
                hp_button.grid(row=index, column=4, sticky="w", padx=(4, 10), pady=4)
                at_button = ttk.Button(self.list_container, text="Set AT → 0",
                                       command=lambda n=name: self.ready(n), state="disabled")
                at_button.grid(row=index, column=5, sticky="w", padx=(4, 10), pady=4)
                self.row_buttons[name] = (hp_button, at_button)
                self.rows[name] = (hp_text, at_text, state_text)

        def restore(self, name):
            if not self.backup_ready:
                return
            self.pending_hp[name] = float(self.actors[name]["max_hp"])
            self._refresh()

        def ready(self, name):
            if not self.backup_ready:
                return
            if self.actors[name]["flag"] and name not in self.pending_hp:
                messagebox.showinfo("Character is down",
                                    "Restore this character's HP before setting AT to 0.",
                                    parent=self)
                return
            self.pending_at[name] = 0.0
            self._refresh()

        def restore_all(self):
            if not self.backup_ready:
                return
            for name, actor in self.actors.items():
                self.pending_hp[name] = float(actor["max_hp"])
            self._refresh()

        def ready_all(self):
            if not self.backup_ready:
                return
            for name, actor in self.actors.items():
                if actor["flag"] == 0 or name in self.pending_hp:
                    self.pending_at[name] = 0.0
            self._refresh()

        def reset(self):
            if not self.backup_ready:
                return
            self.pending_hp.clear()
            self.pending_at.clear()
            self._refresh()

        def _refresh(self):
            self.make_backup_btn.config(state="normal" if self.path else "disabled")
            unlocked = "normal" if self.backup_ready else "disabled"
            for hp_button, at_button in self.row_buttons.values():
                hp_button.config(state=unlocked)
                at_button.config(state=unlocked)
            self.all_hp.config(state=unlocked)
            self.all_at.config(state=unlocked)
            for name, (hp_text, at_text, state_text) in self.rows.items():
                actor = self.actors[name]
                new_hp = self.pending_hp.get(name, actor["old_hp"])
                new_at = self.pending_at.get(name, actor["old_at"])
                max_hp = actor["max_hp"]
                hp_text.set(f"{new_hp:g} / {max_hp:,}" +
                            ("  *" if name in self.pending_hp else ""))
                at_text.set(f"{new_at:g}" + ("  *" if name in self.pending_at else ""))
                if name in self.pending_hp and actor["flag"]:
                    state_text.set("Will revive")
                else:
                    state_text.set("Down" if actor["flag"] else "Active")
            pending = len(set(self.pending_hp) | set(self.pending_at))
            self.undo.config(state="normal" if self.backup_ready and pending else "disabled")
            self.apply.config(state="normal" if self.backup_ready and pending else "disabled")
            if self.path:
                if self.backup_ready:
                    self.status.set(f"Backup ready. {pending} character(s) staged. "
                                    "* indicates pending change. Save updates game.sav directly.")
                else:
                    self.status.set("Editing locked. Click Make backup to create gamePreEdit.sav first.")

        def apply_changes(self):
            if not self.path or not self.backup_ready or not (self.pending_hp or self.pending_at):
                return
            if not messagebox.askyesno(
                "Save edits to game.sav?",
                "Make sure Troubleshooter is fully CLOSED before saving.\n\n"
                "Your backup gamePreEdit.sav has already been created. "
                "The editor will UPDATE game.sav in place; it will NOT rename it.\n\n"
                "If the game is holding a database lock, the save operation will fail safely.\n\nProceed?",
                parent=self,
            ):
                return
            try:
                summary = overwrite_after_backup(
                    self.path, self.backup_path, self.backup_hash,
                    self.pending_hp, self.pending_at)
            except Exception as exc:
                messagebox.showerror(
                    "Could not save edits",
                    str(exc) + "\n\nThe existing game.sav and your gamePreEdit.sav backup "
                               "should remain intact if a database lock prevented writing. "
                               "Close the game and retry.",
                    parent=self)
                return
            hp_count, at_count = len(summary["hp"]), len(summary["at"])
            # A new backup is required for each subsequent edit.
            self._load(self.path)
            self.status.set(f"Updated game.sav: {hp_count} HP restoration(s), "
                            f"{at_count} AT change(s). Backup: gamePreEdit.sav. "
                            "Make a new backup to unlock additional edits.")
            messagebox.showinfo(
                "Mission save updated",
                f"HP restorations: {hp_count}\n"
                f"AT adjustments: {at_count}\n\n"
                "Edited game.sav directly; gamePreEdit.sav is the pre-edit backup.\n"
                "All edit controls are locked until the next backup.\n\n"
                "Achievement eligibility has not been verified.",
                parent=self,
            )

    SaveEditor().mainloop()


def run_cli():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--hp", nargs="+", default=[], metavar="CHARACTER=HP")
    parser.add_argument("--at", nargs="+", default=[], metavar="CHARACTER=0")
    args = parser.parse_args()

    def parse_pairs(items):
        out = {}
        for item in items:
            if "=" not in item:
                parser.error(f"Expected CHARACTER=VALUE: {item}")
            name, number = item.split("=", 1)
            out[name] = number
        return out

    changes = edit_save(args.source, args.output,
                        parse_pairs(args.hp), parse_pairs(args.at))
    for name, (old, new) in changes["hp"].items():
        print(f"{DISPLAY_NAMES.get(name, name)}: HP {old:g} -> {new:g}")
    for name, (old, new) in changes["at"].items():
        print(f"{DISPLAY_NAMES.get(name, name)}: AT {old:g} -> {new:g}")
    print("Edited copy:", args.output)


if __name__ == "__main__":
    import sys
    if len(sys.argv) == 1 or sys.argv[1] == "--gui":
        run_gui()
    else:
        run_cli()
