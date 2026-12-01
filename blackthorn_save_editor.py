"""Python save editor for a game called Blackthorn Arena, provided to demonstrate my ability to use and import external json files"""
from __future__ import annotations

from pathlib import Path
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

from save_core import (
    MASTERIES, SLOTS, RESERVE_SLOTS, SLOT_CATEGORIES,
    load_catalog, catalog_lookup, load_document, create_backup, write_document,
    list_npcs, get_path, set_path, repr_value, parse_value, equipment_id,
    set_equipment, set_mastery, add_trait, remove_trait, add_talent,
    edit_talent_level, remove_talent, add_buff, set_buff_duration, set_buff_level, remove_buff,
    inventory_items, insert_inventory_stack, set_inventory_stack_quantity, remove_inventory_stack,
    list_proportions, set_proportion, list_wardrobe, set_wardrobe_recipe,
)

PROGRESSION = ['level', 'currentExperience', 'potentialPoint', 'livingSkillPoint',
               'skillPoint', 'traitPoint', 'power']
VITALS = ['currenthp', 'currentsp', 'currentmp', 'currenthpPCT', 'currentspPCT',
          'currentmpPCT', 'vigor', 'satiety', 'Obedience']
OTHER_COMBAT = ['skillSet', 'weaponMastery', 'weaponMasteryEXP', 'traits', 'talents',
                'combatStyle', 'engageStyle', 'hitable']


class Editor(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('Blackthorn Arena: Reforged — Save Editor v0.8')
        self.geometry('1230x790')
        self.minsize(940, 580)
        self.items = catalog_lookup(load_catalog('items.json'))
        self.trait_names = catalog_lookup(load_catalog('traits.json'))
        self.talent_names = catalog_lookup(load_catalog('talents.json'))
        self.buff_names = {entry['id']: entry for entry in load_catalog('buffs.json')}
        self.path = None
        self.data = None
        self.source_bytes = b''
        self.encoding = 'utf-8'
        self.backup_done = False
        self.dirty = False
        self.all_npcs = []
        self.filtered_npcs = []
        self.selected_npc_index = None
        self.character_paths = {}
        self.raw_paths = {}
        self.edit_buttons = []
        self.inventory_buttons = []
        self.inventory_slot_sort_desc = None
        self._build()
        self._edit_state()
        self.protocol('WM_DELETE_WINDOW', self._close)
        if len(sys.argv) > 1:
            self.after(60, lambda: self.open_file(Path(sys.argv[1])))

    def edit_button(self, parent, label, command, **kwargs):
        b = ttk.Button(parent, text=label, command=command, **kwargs)
        self.edit_buttons.append(b)
        return b

    def _build(self):
        shell = ttk.Frame(self, padding=10)
        shell.pack(fill='both', expand=True)
        header = ttk.Frame(shell)
        header.pack(fill='x', pady=(0, 8))
        ttk.Button(header, text='Open save / RoleLib…', command=self.choose_file).pack(side='left')
        self.backup_btn = ttk.Button(header, text='1. Make Backup', command=self.make_backup)
        self.backup_btn.pack(side='left', padx=5)
        self.save_btn = ttk.Button(header, text='2. Save Changes', command=self.save)
        self.save_btn.pack(side='left', padx=5)
        ttk.Button(header, text='Reload', command=self.reload).pack(side='left', padx=5)
        self.path_text = ttk.Label(header, text='No save loaded', anchor='w')
        self.path_text.pack(side='left', padx=10, fill='x', expand=True)

        body = ttk.Frame(shell)
        body.pack(fill='both', expand=True)
        sidebar = ttk.Frame(body, width=235)
        sidebar.pack(side='left', fill='y', padx=(0, 8))
        ttk.Label(sidebar, text='Gladiator', font=('Segoe UI', 11, 'bold')).pack(anchor='w')
        self.search = tk.StringVar()
        self.search.trace_add('write', lambda *_: self.filter_npcs())
        ttk.Entry(sidebar, textvariable=self.search, width=27).pack(fill='x', pady=5)
        self.team_only = tk.BooleanVar(value=True)
        self.team_filter = ttk.Checkbutton(sidebar, text='Player team only (arena saves)', variable=self.team_only,
                                           command=self.filter_npcs)
        self.team_filter.pack(anchor='w', pady=(0, 8))
        lf = ttk.Frame(sidebar)
        lf.pack(fill='both', expand=True)
        self.npc_list = tk.Listbox(lf, width=31, exportselection=False)
        self.npc_list.pack(side='left', fill='both', expand=True)
        sb = ttk.Scrollbar(lf, orient='vertical', command=self.npc_list.yview)
        sb.pack(side='right', fill='y')
        self.npc_list.configure(yscrollcommand=sb.set)
        self.npc_list.bind('<<ListboxSelect>>', self.select_npc)
        ttk.Label(sidebar, text='Same-name NPCs are distinguished by\narray index and internal ID.',
                  foreground='#666666').pack(anchor='w', pady=(8, 0))

        content = ttk.Frame(body)
        content.pack(side='left', fill='both', expand=True)
        self.npc_title = ttk.Label(content, text='Open a save and select a gladiator',
                                   font=('Segoe UI', 11, 'bold'))
        self.npc_title.pack(anchor='w', pady=(0, 6))
        self.tabs = ttk.Notebook(content)
        self.tabs.pack(fill='both', expand=True)
        self.character_tab = ttk.Frame(self.tabs, padding=6)
        self.combat_tab = ttk.Frame(self.tabs, padding=6)
        self.equipment_tab = ttk.Frame(self.tabs, padding=6)
        self.trait_tab = ttk.Frame(self.tabs, padding=6)
        self.talent_tab = ttk.Frame(self.tabs, padding=6)
        self.buff_tab = ttk.Frame(self.tabs, padding=6)
        self.inventory_tab = ttk.Frame(self.tabs, padding=6)
        self.proportions_tab = ttk.Frame(self.tabs, padding=6)
        self.appearance_tab = ttk.Frame(self.tabs, padding=6)
        self.raw_tab = ttk.Frame(self.tabs, padding=6)
        for tab, name in [
            (self.character_tab, 'Character & stats'),
            (self.combat_tab, 'Combat'),
            (self.equipment_tab, 'Equipment'),
            (self.trait_tab, 'Traits'),
            (self.talent_tab, 'Combat talents'),
            (self.buff_tab, 'Buffs'),
            (self.inventory_tab, 'Inventory'),
            (self.proportions_tab, 'Body proportions'),
            (self.appearance_tab, 'Appearance'),
            (self.raw_tab, 'Advanced JSON'),
        ]:
            self.tabs.add(tab, text=name)
        self._build_character()
        self._build_combat()
        self._build_equipment()
        self._build_traits()
        self._build_talents()
        self._build_buffs()
        self._build_inventory()
        self._build_proportions()
        self._build_appearance()
        self._build_raw()
        self.status = tk.StringVar(value='Close the game; make a backup to unlock editing.')
        ttk.Label(shell, textvariable=self.status, anchor='w').pack(fill='x', pady=(8, 0))

    def _tree(self, parent, columns, heads, widths, tree=True):
        frame = ttk.Frame(parent)
        frame.pack(fill='both', expand=True)
        tv = ttk.Treeview(frame, columns=columns, show='tree headings' if tree else 'headings')
        if tree:
            tv.heading('#0', text='Field')
            tv.column('#0', width=230, stretch=True)
        for col, title, width in zip(columns, heads, widths):
            tv.heading(col, text=title)
            tv.column(col, width=width, stretch=True)
        tv.pack(side='left', fill='both', expand=True)
        scr = ttk.Scrollbar(frame, orient='vertical', command=tv.yview)
        scr.pack(side='right', fill='y')
        tv.configure(yscrollcommand=scr.set)
        return tv

    def _build_character(self):
        ttk.Label(self.character_tab, text='Character progression and condition. Base stats are now under Combat.',
                  foreground='#666666').pack(anchor='w', pady=(0, 6))
        self.char_tree = self._tree(self.character_tab, ('value', 'type'),
                                   ('Value', 'Type'), (260, 100))
        self.char_tree.bind('<Double-1>', lambda event: self.edit_field(event, self.char_tree, self.character_paths))
        self.char_tree.bind('<<TreeviewOpen>>', lambda _: self.expand(self.char_tree, self.character_paths))

    def _build_combat(self):
        """One Combat tab for base attributes, weapon mastery, and learned class skills."""
        self.combat_pages = ttk.Notebook(self.combat_tab)
        self.combat_pages.pack(fill='both', expand=True)
        self.attributes_page = ttk.Frame(self.combat_pages, padding=8)
        self.mastery_tab = ttk.Frame(self.combat_pages, padding=8)
        self.skills_page = ttk.Frame(self.combat_pages, padding=8)
        self.combat_pages.add(self.attributes_page, text='Base Stats (BS)')
        self.combat_pages.add(self.mastery_tab, text='Weapon Mastery')
        self.combat_pages.add(self.skills_page, text='Class Skills')

        ttk.Label(self.attributes_page,
                  text='Six base stats and their attribute XP. Double-click a value to edit.',
                  foreground='#666666').pack(anchor='w', pady=(0, 6))
        self.attribute_tree = self._tree(self.attributes_page, ('value', 'type'),
                                         ('Value', 'Type'), (240, 100))
        self.attribute_paths = {}
        self.attribute_tree.bind('<Double-1>', lambda event: self.edit_field(event, self.attribute_tree, self.attribute_paths))
        self.attribute_tree.bind('<<TreeviewOpen>>', lambda _: self.expand(self.attribute_tree, self.attribute_paths))

        ttk.Label(self.mastery_tab,
                  text='Seven weapon mastery categories; levels and accumulated XP are separate save fields.',
                  foreground='#666666').pack(anchor='w', pady=(0, 6))
        self.mastery_tree = self._tree(self.mastery_tab, ('skill', 'level', 'xp'),
                                      ('Weapon skill', 'Level', 'Mastery XP'),
                                      (310, 160, 180), tree=False)
        self.mastery_tree.bind('<Double-1>', lambda _: self.edit_mastery())
        bar = ttk.Frame(self.mastery_tab)
        bar.pack(fill='x', pady=7)
        self.edit_button(bar, 'Edit selected mastery…', self.edit_mastery).pack(side='left')

        ttk.Label(self.skills_page,
                  text='Saved active abilities (spells) and passive skills (talents). Class levels are not yet mapped.',
                  foreground='#666666').pack(anchor='w', pady=(0, 6))
        self.class_summary = ttk.Label(self.skills_page, text='Select a gladiator.', foreground='#555555')
        self.class_summary.pack(anchor='w', pady=(0, 7))
        self.class_skills_tree = self._tree(self.skills_page, ('kind', 'skill_id', 'name', 'level'),
                                ('Type', 'Skill ID', 'Known name', 'Saved level'),
                                (110, 85, 300, 120), tree=False)

    def refresh_attributes(self):
        tree = self.attribute_tree
        tree.delete(*tree.get_children())
        self.attribute_paths = {}
        if self.selected_npc_index is None:
            return
        npc = self.npc()
        data = npc.get('humanAttribute')
        if not isinstance(data, dict):
            return
        index = self.selected_npc_index
        for name in ('BSstrength', 'BSendurance', 'BSagility', 'BSprecision',
                     'BSintelligence', 'BSwillpower', 'attributeEXP'):
            if name in data:
                self._node(tree, self.attribute_paths, '', name,
                           ('npcs', index, 'humanAttribute', name), data[name])
        for name, value in data.items():
            if name not in ('BSstrength', 'BSendurance', 'BSagility', 'BSprecision',
                            'BSintelligence', 'BSwillpower', 'attributeEXP'):
                self._node(tree, self.attribute_paths, '', name,
                           ('npcs', index, 'humanAttribute', name), value)

    def refresh_class_skills(self):
        tree = self.class_skills_tree
        tree.delete(*tree.get_children())
        self.class_summary.configure(text='Select a gladiator.')
        if self.selected_npc_index is None:
            return
        npc = self.npc()
        # Active spell names require an authoritative spell-ID catalog.
        known_actives = {}
        active = npc.get('spells', [])
        passive = npc.get('talents', [])
        if not isinstance(active, list): active = []
        if not isinstance(passive, list): passive = []
        skillsets = npc.get('skillSet', [])
        self.class_summary.configure(text=f"Skill points: {npc.get('skillPoint', '?')}    "
                          f"Class/skill-set IDs: {skillsets}    "
                          f"Active skills: {len(active)}    Passive skills: {len(passive)}")
        for label, rows, names in [('Active', active, known_actives),
                                   ('Passive', passive, self.talent_names)]:
            for entry in rows:
                if not isinstance(entry, dict):
                    continue
                ident = entry.get('id', '?')
                known = names.get(ident)
                name = known.get('name', f'ID {ident}') if isinstance(known, dict) else (known or f'ID {ident}')
                tree.insert('', 'end', values=(label, ident, name, entry.get('lv', '?')))

    def _build_equipment(self):
        ttk.Label(self.equipment_tab, text='Main and reserve sets are stored separately. Known item IDs come from your test saves.',
                  foreground='#666666').pack(anchor='w', pady=(0, 6))
        self.equipment_tree = self._tree(self.equipment_tab,
            ('place','slot','item','name','quality'),
            ('Set', 'Equipment slot', 'ID', 'Known item', 'Quality'),
            (115,235,90,235,100), tree=False)
        self.equipment_tree.bind('<Double-1>', lambda _: self.pick_known_item())
        controls = ttk.Frame(self.equipment_tab)
        controls.pack(fill='x', pady=7)
        self.edit_button(controls, 'Choose known item…', self.pick_known_item).pack(side='left', padx=(0,5))
        self.edit_button(controls, 'Enter item ID…', self.enter_item_id).pack(side='left', padx=(0,5))
        self.edit_button(controls, 'Clear slot', self.clear_slot).pack(side='left')
        ttk.Label(self.equipment_tab, text='These are catalog IDs, NOT editable damage/armor values. Clearing a slot does not add the item to inventory.',
                  foreground='#8a6226', wraplength=850).pack(anchor='w')

    def _build_traits(self):
        ttk.Label(self.trait_tab, text='Browse traits by ID, name, and effect.',
                  foreground='#666666', wraplength=850).pack(anchor='w', pady=(0, 6))
        self.trait_tree = self._tree(self.trait_tab, ('id','name','category','note'),
                                     ('ID', 'Trait', 'Category', 'Effect / description'), (65,190,145,420), tree=False)
        self.trait_tree.bind('<<TreeviewSelect>>', lambda _: self.update_trait_details())
        controls = ttk.Frame(self.trait_tab)
        controls.pack(fill='x', pady=7)
        self.edit_button(controls, 'Browse / add trait…', self.choose_trait).pack(side='left', padx=(0,5))
        self.edit_button(controls, 'Add trait ID…', self.enter_trait).pack(side='left', padx=(0,5))
        self.edit_button(controls, 'Remove selected trait', self.delete_trait).pack(side='left')
        self.trait_details = tk.StringVar(value='Select a trait to see its effect.')
        ttk.Label(self.trait_tab, textvariable=self.trait_details, wraplength=875,
                  justify='left', foreground='#484848').pack(fill='x', anchor='w', pady=(4,0))

    def _build_talents(self):
        ttk.Label(self.talent_tab, text='Combat talents are stored as {id, lv, cd}. Adding an unknown talent may not unlock its prerequisites.',
                  foreground='#8a6226').pack(anchor='w', pady=(0, 6))
        self.talent_tree = self._tree(self.talent_tab, ('id','name','level','cooldown'),
                                      ('ID','Known talent','Level','Cooldown'),(70,320,110,130), tree=False)
        self.talent_tree.bind('<Double-1>', lambda _: self.edit_talent())
        controls = ttk.Frame(self.talent_tab)
        controls.pack(fill='x', pady=7)
        self.edit_button(controls, 'Edit talent level…', self.edit_talent).pack(side='left', padx=(0,5))
        self.edit_button(controls, 'Add known talent…', self.choose_talent).pack(side='left', padx=(0,5))
        self.edit_button(controls, 'Add talent ID…', self.enter_talent).pack(side='left', padx=(0,5))
        self.edit_button(controls, 'Remove selected talent', self.delete_talent).pack(side='left')

    def _build_buffs(self):
        ttk.Label(self.buff_tab,
                  text='Apply buffs directly to a gladiator. Duration -1 = permanent.',
                  foreground='#666666', wraplength=870).pack(anchor='w', pady=(0, 6))
        self.buff_tree = self._tree(self.buff_tab,
            ('id','name','duration','stack','level','effect'),
            ('Internal buff ID','Known buff','Duration','Stacks','Level','Effect'),
            (175,140,90,70,65,320), tree=False)
        self.buff_tree.bind('<<TreeviewSelect>>', lambda _: self.update_buff_details())
        self.buff_tree.bind('<Double-1>', lambda _: self.edit_buff_duration())
        controls = ttk.Frame(self.buff_tab)
        controls.pack(fill='x', pady=7)
        self.edit_button(controls, 'Add known buff…', self.choose_buff).pack(side='left', padx=(0,5))
        self.edit_button(controls, 'Add custom buff ID…', self.enter_buff).pack(side='left', padx=(0,5))
        self.edit_button(controls, 'Make permanent', self.permanent_buff).pack(side='left', padx=(0,5))
        self.edit_button(controls, 'Edit duration…', self.edit_buff_duration).pack(side='left', padx=(0,5))
        self.edit_button(controls, 'Edit level…', self.edit_buff_level).pack(side='left', padx=(0,5))
        self.edit_button(controls, 'Remove selected', self.delete_buff).pack(side='left')
        self.buff_details = tk.StringVar(value='Select a buff to view its effect.')
        ttk.Label(self.buff_tab, textvariable=self.buff_details, wraplength=870,
                  justify='left', foreground='#484848').pack(fill='x', anchor='w', pady=(4,0))
        ttk.Label(self.buff_tab,
                  text='Custom buff IDs must match the spelling used by the game.',
                  foreground='#8a6226', wraplength=870, justify='left').pack(fill='x', pady=(4,0))

    def _check_inventory_edit(self):
        if not self.path or self.data is None or not self.backup_done:
            messagebox.showinfo('Backup required', 'Open an arena save and create a backup before editing.')
            return False
        if inventory_items(self.data) is None:
            messagebox.showinfo('No inventory', 'This document has no shared arena inventory.')
            return False
        return True

    def _build_inventory(self):
        ttk.Label(self.inventory_tab,
                  text='Shared arena inventory. Add an item by ID or choose one from the catalog; each new stack uses a free slot.',
                  foreground='#666666', wraplength=870).pack(anchor='w', pady=(0, 6))
        searchbar = ttk.Frame(self.inventory_tab)
        searchbar.pack(fill='x', pady=(0, 5))
        ttk.Label(searchbar, text='Filter:').pack(side='left', padx=(0, 5))
        self.inventory_query = tk.StringVar()
        self.inventory_query.trace_add('write', lambda *_: self.refresh_inventory())
        ttk.Entry(searchbar, textvariable=self.inventory_query).pack(side='left', fill='x', expand=True)
        self.inventory_tree = self._tree(self.inventory_tab,
            ('id','name','quantity','slot','new'),
            ('Item ID','Name','Stack quantity','Slot','New'),
            (95,340,125,95,70), tree=False)
        self.inventory_tree.bind('<Double-1>', lambda _: self.edit_inventory_quantity())
        self.inventory_tree.heading('slot', text='Slot', command=self.toggle_inventory_slot_sort)
        controls = ttk.Frame(self.inventory_tab)
        controls.pack(fill='x', pady=7)
        for label, callback in [
            ('Add item…', self.add_inventory_item),
            ('Choose catalog item…', self.choose_inventory_item),
            ('Edit quantity…', self.edit_inventory_quantity),
            ('Remove stack', self.delete_inventory_item),
        ]:
            btn = self.edit_button(controls, label, callback)
            self.inventory_buttons.append(btn)
            btn.pack(side='left', padx=(0, 5))
        self.inventory_summary = tk.StringVar(value='Open an arena save to view its inventory.')
        ttk.Label(self.inventory_tab, textvariable=self.inventory_summary,
                  foreground='#666666').pack(anchor='w')

    def toggle_inventory_slot_sort(self):
        """Toggle numeric slot sorting; inventory data stays unchanged."""
        self.inventory_slot_sort_desc = (not self.inventory_slot_sort_desc) if self.inventory_slot_sort_desc is not None else False
        self.inventory_tree.heading('slot', text='Slot ▼' if self.inventory_slot_sort_desc else 'Slot ▲')
        self.refresh_inventory()

    def refresh_inventory(self):
        if not hasattr(self, 'inventory_tree'):
            return
        previous = self.inventory_tree.selection()
        self.inventory_tree.delete(*self.inventory_tree.get_children())
        items = inventory_items(self.data) if self.data else None
        if items is None:
            self.inventory_summary.set('No shared inventory in this document (RoleLib is not supported).')
            return
        query = self.inventory_query.get().strip().casefold()
        entries = [(index, row) for index, row in enumerate(items) if isinstance(row, dict)]
        if self.inventory_slot_sort_desc is not None:
            def slot_number(entry):
                try:
                    return int(entry[1].get('slotIndex', -1))
                except (ValueError, TypeError):
                    return -1
            entries.sort(key=slot_number, reverse=self.inventory_slot_sort_desc)
        for index, row in entries:
            item_id = row.get('id')
            name = self.items.get(item_id, {}).get('name', '(unknown item)')
            if query and query not in f'{item_id} {name} {row.get("slotIndex", "")}'.casefold():
                continue
            self.inventory_tree.insert('', 'end', iid=f'inv_{index}',
                values=(item_id, name, row.get('stackNum',''),
                        row.get('slotIndex',''), 'Yes' if row.get('isNew') else ''))
        if previous and self.inventory_tree.exists(previous[0]):
            self.inventory_tree.selection_set(previous[0])
        self.inventory_summary.set(f'{len(items)} inventory stacks • {sum(int(r.get("stackNum", 0)) for r in items if isinstance(r, dict))} total items')

    def _inventory_index(self):
        sel = self.inventory_tree.selection()
        if not sel:
            messagebox.showinfo('Select item', 'Select an inventory stack first.')
            return None
        return int(sel[0].split('_')[-1])

    def _add_inventory_id(self, item_id):
        if not self._check_inventory_edit() or inventory_items(self.data) is None:
            return
        name = self.items.get(item_id, {}).get('name', '(unknown item)')
        qty = simpledialog.askinteger('Add inventory item',
            f'ID {item_id} — {name}\n\nQuantity for the new stack:',
            minvalue=1, maxvalue=999999, parent=self)
        if qty is None:
            return
        try:
            new = insert_inventory_stack(self.data, item_id, qty)
        except (ValueError, IndexError) as exc:
            messagebox.showerror('Cannot add item', str(exc))
            return
        self.mark_dirty()
        self.refresh_inventory()
        self.reset_raw()
        messagebox.showinfo('Stack added',
            f'Added {qty} × {name} (ID {item_id}) to slot {new["slotIndex"]}.')

    def add_inventory_item(self):
        if not self._check_inventory_edit():
            return
        item_id = simpledialog.askinteger('Add item by ID',
            'Enter the item ID (numeric):', minvalue=0, parent=self)
        if item_id is not None:
            self._add_inventory_id(item_id)

    def choose_inventory_item(self):
        if not self._check_inventory_edit():
            return
        item = self.choose_from_catalog('Add inventory item', list(self.items.values()), kind='item')
        if item is not None:
            self._add_inventory_id(int(item['id']))

    def edit_inventory_quantity(self):
        if not self._check_inventory_edit():
            return
        index = self._inventory_index()
        if index is None:
            return
        row = inventory_items(self.data)[index]
        item_id = row.get('id')
        name = self.items.get(item_id, {}).get('name','(unknown item)')
        qty = simpledialog.askinteger('Change stack quantity',
            f'{name} (ID {item_id})\nSlot {row.get("slotIndex")}\n\nNew stack quantity:',
            initialvalue=row.get('stackNum', 1), minvalue=1, maxvalue=999999, parent=self)
        if qty is None:
            return
        set_inventory_stack_quantity(self.data, index, qty)
        self.mark_dirty()
        self.refresh_inventory()
        self.reset_raw()

    def delete_inventory_item(self):
        if not self._check_inventory_edit():
            return
        index = self._inventory_index()
        if index is None:
            return
        row = inventory_items(self.data)[index]
        name = self.items.get(row.get('id'), {}).get('name','(unknown item)')
        if not messagebox.askyesno('Remove inventory stack?',
            f'Remove stack of {row.get("stackNum")} × {name} (ID {row.get("id")})?'):
            return
        remove_inventory_stack(self.data, index)
        self.mark_dirty()
        self.refresh_inventory()
        self.reset_raw()

    def _build_proportions(self):
        ttk.Label(self.proportions_tab,
                  text='UMA body sliders (0–255). Select a setting and double-click, or use Edit value.',
                  foreground='#666666').pack(anchor='w', pady=(0, 8))
        frame = ttk.Frame(self.proportions_tab)
        frame.pack(fill='both', expand=True)
        self.proportion_tree = ttk.Treeview(frame, columns=('value',), show='headings', selectmode='browse')
        self.proportion_tree.heading('value', text='Value')
        self.proportion_tree['columns'] = ('name', 'value')
        self.proportion_tree.heading('name', text='Proportion')
        self.proportion_tree.column('name', width=340, stretch=True)
        self.proportion_tree.column('value', width=110, stretch=False, anchor='center')
        self.proportion_tree.pack(side='left', fill='both', expand=True)
        bar = ttk.Scrollbar(frame, orient='vertical', command=self.proportion_tree.yview)
        bar.pack(side='right', fill='y')
        self.proportion_tree.configure(yscrollcommand=bar.set)
        self.proportion_tree.bind('<Double-1>', lambda _: self.edit_proportion())
        self.edit_button(self.proportions_tab, 'Edit selected proportion…', self.edit_proportion).pack(anchor='w', pady=(8, 0))

    def refresh_proportions(self):
        if not hasattr(self, 'proportion_tree'):
            return
        self.proportion_tree.delete(*self.proportion_tree.get_children())
        if self.data is None or self.selected_npc_index is None:
            return
        for name, value in list_proportions(self.npc()):
            self.proportion_tree.insert('', 'end', iid=name, values=(name, value))

    def edit_proportion(self):
        if not self._check_edit():
            return
        selected = self.proportion_tree.selection()
        if not selected:
            return
        name = selected[0]
        current = dict(list_proportions(self.npc())).get(name)
        if current is None:
            return
        value = simpledialog.askinteger('Edit body proportion', f'{name} (0–255):',
                                        parent=self, initialvalue=int(current), minvalue=0, maxvalue=255)
        if value is None:
            return
        try:
            changed = set_proportion(self.npc(), name, value)
        except ValueError as exc:
            messagebox.showerror('Invalid proportion', str(exc))
            return
        if changed:
            self.mark_dirty()
            self.refresh_proportions()
            self.proportion_tree.selection_set(name)
            self.reset_raw()

    def _build_appearance(self):
        ttk.Label(self.appearance_tab,
                  text='UMA wardrobe recipes for the selected gladiator. Double-click a slot to edit its recipe.',
                  foreground='#666666').pack(anchor='w', pady=(0, 8))
        frame = ttk.Frame(self.appearance_tab)
        frame.pack(fill='both', expand=True)
        self.appearance_tree = ttk.Treeview(frame, columns=('slot', 'recipe'), show='headings', selectmode='browse')
        self.appearance_tree.heading('slot', text='Appearance slot')
        self.appearance_tree.heading('recipe', text='Recipe')
        self.appearance_tree.column('slot', width=170, stretch=False)
        self.appearance_tree.column('recipe', width=440, stretch=True)
        self.appearance_tree.pack(side='left', fill='both', expand=True)
        bar = ttk.Scrollbar(frame, orient='vertical', command=self.appearance_tree.yview)
        bar.pack(side='right', fill='y')
        self.appearance_tree.configure(yscrollcommand=bar.set)
        self.appearance_tree.bind('<Double-1>', lambda _: self.edit_appearance_recipe())
        self.edit_button(self.appearance_tab, 'Edit selected recipe…', self.edit_appearance_recipe).pack(anchor='w', pady=(8, 0))
        ttk.Label(self.appearance_tab,
                  text='UnderCloth examples: FemaleUnderwear, FemaleUnderwear2, MaleUnderwear. '
                       'An empty recipe removes the saved reference; the game may restore defaults.',
                  foreground='#666666', wraplength=780).pack(anchor='w', pady=(8, 0))

    def refresh_appearance(self):
        if not hasattr(self, 'appearance_tree'):
            return
        self.appearance_tree.delete(*self.appearance_tree.get_children())
        if self.data is None or self.selected_npc_index is None:
            return
        for index, (slot, recipe) in enumerate(list_wardrobe(self.npc())):
            self.appearance_tree.insert('', 'end', iid=str(index), values=(slot, recipe))

    def edit_appearance_recipe(self):
        if not self._check_edit():
            return
        selected = self.appearance_tree.selection()
        if not selected:
            return
        row = self.appearance_tree.item(selected[0], 'values')
        if len(row) != 2:
            return
        slot, current = row
        value = simpledialog.askstring('Edit appearance recipe', f'{slot} recipe (blank to clear):',
                                       initialvalue=current, parent=self)
        if value is None:
            return
        try:
            changed = set_wardrobe_recipe(self.npc(), slot, value.strip())
        except ValueError as exc:
            messagebox.showerror('Invalid appearance recipe', str(exc))
            return
        if changed:
            self.mark_dirty()
            self.refresh_appearance()
            self.appearance_tree.selection_set(selected[0])
            self.reset_raw()

    def _build_raw(self):
        ttk.Label(self.raw_tab, text='Expert mode: all save fields. Double-click scalar values; be cautious with IDs and relationships.',
                  foreground='#8a6226').pack(anchor='w', pady=(0, 6))
        self.raw_tree = self._tree(self.raw_tab, ('value','type'), ('Value','Type'), (420,90))
        self.raw_tree.bind('<Double-1>', lambda event: self.edit_field(event, self.raw_tree, self.raw_paths))
        self.raw_tree.bind('<<TreeviewOpen>>', lambda _: self.expand(self.raw_tree, self.raw_paths))

    def _edit_state(self):
        editable = bool(self.path and self.backup_done and self.data is not None)
        self.backup_btn.configure(state='normal' if self.path and not self.backup_done else 'disabled')
        self.save_btn.configure(state='normal' if editable and self.dirty else 'disabled')
        can_edit_npc = editable and self.selected_npc_index is not None
        for button in self.edit_buttons:
            available = (editable and inventory_items(self.data) is not None) if button in self.inventory_buttons else can_edit_npc
            button.configure(state='normal' if available else 'disabled')

    def _check_edit(self):
        if not self.backup_done or not self.path:
            messagebox.showinfo('Backup required', 'Click "1. Make Backup" to enable edits.')
            return False
        if self.selected_npc_index is None:
            messagebox.showinfo('Choose gladiator', 'Select a gladiator first.')
            return False
        return True

    def choose_file(self):
        home = Path.home() / 'AppData' / 'LocalLow' / 'PersonaeGames' / 'BlackthornArena Reforged' / 'Save' / 'ArenaMode'
        name = filedialog.askopenfilename(title='Open Blackthorn arena save or RoleLib.dat',
            initialdir=str(home if home.exists() else Path.home()),
            filetypes=[('Blackthorn game data', '*.dat'), ('All files', '*.*')])
        if name:
            self.open_file(Path(name))

    def _ask_discard(self):
        return not self.dirty or messagebox.askyesno('Discard unsaved edits?', 'Discard all unsaved changes?')

    def open_file(self, path):
        if not self._ask_discard():
            return
        try:
            data, raw, encoding = load_document(Path(path))
        except Exception as exc:
            messagebox.showerror('Unable to load save', str(exc))
            return
        self.path = Path(path).resolve()
        self.data, self.source_bytes, self.encoding = data, raw, encoding
        self.backup_done = self.dirty = False
        self.selected_npc_index = None
        self.all_npcs = list_npcs(data)
        is_library = encoding.startswith('rolelib:')
        self.team_only.set(not is_library)
        self.team_filter.configure(state='disabled' if is_library else 'normal')
        self.path_text.configure(text=str(self.path))
        self.search.set('')
        self.filter_npcs()
        self.reset_raw()
        self.refresh_inventory()
        self.status.set((f'Role Library: {len(self.all_npcs)} custom gladiators. Edits apply to future imports, not existing campaigns.'
                         if is_library else f'Arena save: {len(self.all_npcs)} named NPCs. Create a backup before editing.'))
        self._edit_state()

    def reload(self):
        if self.path:
            self.open_file(self.path)

    def make_backup(self):
        if not self.path or self.backup_done:
            return
        try:
            name = create_backup(self.path, self.source_bytes)
        except Exception as exc:
            messagebox.showerror('Backup failed', str(exc))
            return
        self.backup_done = True
        self._edit_state()
        self.status.set(f'Backup created: {name.name}. Editing unlocked.')
        messagebox.showinfo('Backup created', f'Original backup:\n{name}\n\nEditing is unlocked.')

    def filter_npcs(self):
        if not hasattr(self, 'npc_list'):
            return
        previous = self.selected_npc_index
        query = self.search.get().strip().casefold()
        self.filtered_npcs = sorted([
            (i, n) for i, n in self.all_npcs
            if (not self.team_only.get() or n.get('team') in (0, '0'))
            and (query in n['unitname'].casefold() or query == str(n.get('id', '')))
        ], key=lambda pair: (pair[1]['unitname'].casefold(), pair[0]))
        self.npc_list.delete(0, 'end')
        selected_row = None
        for row, (idx, npc) in enumerate(self.filtered_npcs):
            self.npc_list.insert('end', f"{npc['unitname']}  [#{idx}; ID {npc.get('id', '?')}]")
            if idx == previous:
                selected_row = row
        if selected_row is None and self.filtered_npcs:
            selected_row = 0
        if selected_row is not None:
            self.npc_list.selection_set(selected_row)
            self.npc_list.see(selected_row)
            self.select_npc()
        else:
            self.selected_npc_index = None
            self.npc_title.configure(text='Select a gladiator')
            self.refresh_all()
        self._edit_state()

    def select_npc(self, _=None):
        rows = self.npc_list.curselection()
        if not rows or rows[0] >= len(self.filtered_npcs):
            return
        self.selected_npc_index = self.filtered_npcs[rows[0]][0]
        npc = self.npc()
        self.npc_title.configure(text=f"{npc.get('unitname', '?')}  — {'Role' if self.encoding.startswith('rolelib:') else 'NPC'} #{self.selected_npc_index}"
                                      f"  |  ID {npc.get('id','?')}  |  Team {npc.get('team','?')}  |  Level {npc.get('level','?')}")
        self.refresh_all()
        self._edit_state()

    def npc(self):
        return self.data['npcs'][self.selected_npc_index]

    def refresh_all(self):
        self.refresh_character()
        self.refresh_attributes()
        self.refresh_mastery()
        self.refresh_class_skills()
        self.refresh_equipment()
        self.refresh_traits()
        self.refresh_talents()
        self.refresh_buffs()
        self.refresh_inventory()
        self.refresh_proportions()
        self.refresh_appearance()

    def _node(self, tree, mapping, parent, title, path, value, expanded=False):
        iid = tree.insert(parent, 'end', text=str(title), values=(repr_value(value), type(value).__name__),
                          open=expanded)
        mapping[iid] = path
        if isinstance(value, (dict, list)) and value:
            tree.insert(iid, 'end', text='(expand)', tags=('placeholder',))
            if expanded:
                self.expand(tree, mapping, iid)
        return iid

    def expand(self, tree, mapping, iid=None):
        iid = iid or tree.focus()
        if iid not in mapping:
            return
        children = tree.get_children(iid)
        if not children or tree.item(children[0], 'tags') != ('placeholder',):
            return
        tree.delete(children[0])
        path = mapping[iid]
        value = get_path(self.data, path)
        if isinstance(value, dict):
            parts = value.items()
        elif isinstance(value, list):
            parts = enumerate(value)
        else:
            parts = []
        for name, child in parts:
            label = f'[{name}]' if isinstance(name, int) else name
            self._node(tree, mapping, iid, label, path + (name,), child)

    def refresh_character(self):
        t = self.char_tree
        t.delete(*t.get_children())
        self.character_paths = {}
        if self.selected_npc_index is None:
            return
        npc = self.npc()
        i = self.selected_npc_index
        used = set()
        for title, names in [('Progression', PROGRESSION),
                             ('Vitals / condition', VITALS)]:
            included = [key for key in names if key in npc]
            if not included:
                continue
            group = t.insert('', 'end', text=title, open=True)
            for k in included:
                self._node(t, self.character_paths, group, k, ('npcs', i, k), npc[k])
                used.add(k)
        used.update(('humanAttribute', 'skillSet', 'weaponMastery', 'weaponMasteryEXP', 'spells', 'talents'))
        for key, title in [('humanTalent','Professions and living skills')]:
            if key in npc:
                group = t.insert('', 'end', text=title, open=True)
                self._node(t, self.character_paths, group, key, ('npcs', i, key), npc[key], expanded=True)
                used.add(key)
        misc = t.insert('', 'end', text='Other NPC fields (advanced)', open=False)
        for key, value in npc.items():
            if key not in used and key not in ('equips', 'standByWeapons'):
                self._node(t, self.character_paths, misc, key, ('npcs', i, key), value)

    def refresh_mastery(self):
        self.mastery_tree.delete(*self.mastery_tree.get_children())
        if self.selected_npc_index is None:
            return
        npc = self.npc()
        levels, xp = npc.get('weaponMastery', []), npc.get('weaponMasteryEXP', [])
        for i, name in enumerate(MASTERIES):
            self.mastery_tree.insert('', 'end', iid=f'm{i}',
                values=(name, levels[i] if i < len(levels) else '?', xp[i] if i < len(xp) else '?'))

    def _equipped_records(self):
        if self.selected_npc_index is None:
            return []
        npc = self.npc()
        result = []
        for collection, prefix, names in [('equips', 'Main', SLOTS), ('standByWeapons', 'Reserve', RESERVE_SLOTS)]:
            vals = npc.get(collection, [])
            if not isinstance(vals, list):
                continue
            for slot, record in enumerate(vals):
                name = names[slot] if slot < len(names) else f'Slot {slot}'
                item_id = record.get('id') if isinstance(record, dict) else None
                item = self.items.get(item_id, {})
                result.append((collection, slot, prefix, name, item_id, item))
        return result

    def refresh_equipment(self):
        previous = self.equipment_tree.selection()
        self.equipment_tree.delete(*self.equipment_tree.get_children())
        for collection, slot, prefix, name, item_id, item in self._equipped_records():
            key = f'{collection}_{slot}'
            self.equipment_tree.insert('', 'end', iid=key,
                values=(prefix, name, item_id if item_id is not None else '(empty)',
                        item.get('name', '(unidentified)' if item_id is not None else ''),
                        item.get('quality', '')))
        for key in previous:
            if self.equipment_tree.exists(key):
                self.equipment_tree.selection_set(key)

    def refresh_traits(self):
        previous = self.trait_tree.selection()
        self.trait_tree.delete(*self.trait_tree.get_children())
        if self.selected_npc_index is None:
            self.trait_details.set('Select a gladiator to view their traits.')
            return
        for index, trait_id in enumerate(self.npc().get('traits', [])):
            item = self.trait_names.get(trait_id, {})
            tag_text = ', '.join(item.get('tags', []))
            self.trait_tree.insert('', 'end', iid=f'trait_{index}',
                values=(trait_id, item.get('name', '(unidentified)'), tag_text, item.get('notes','')))
        for key in previous:
            if self.trait_tree.exists(key):
                self.trait_tree.selection_set(key)
                break
        self.update_trait_details()

    def update_trait_details(self):
        selected = self.trait_tree.selection()
        if not selected or self.selected_npc_index is None:
            self.trait_details.set('Select a trait above to view its complete effect.')
            return
        index = int(selected[0].split('_')[-1])
        traits = self.npc().get('traits', [])
        if index >= len(traits):
            self.trait_details.set('No trait selected.')
            return
        tid = traits[index]
        item = self.trait_names.get(tid)
        if item:
            self.trait_details.set(f"ID {tid} — {item['name']}\n"
                                   f"{item.get('notes', 'Effect not yet identified.')}")
        else:
            self.trait_details.set(f'ID {tid} — unidentified. No description is available; the saved numeric ID is preserved.')

    def refresh_talents(self):
        self.talent_tree.delete(*self.talent_tree.get_children())
        if self.selected_npc_index is None:
            return
        for index, talent in enumerate(self.npc().get('talents', [])):
            if not isinstance(talent, dict):
                continue
            item = self.talent_names.get(talent.get('id'), {})
            self.talent_tree.insert('', 'end', iid=f'talent_{index}',
                values=(talent.get('id'), item.get('name','(unidentified)'),
                        talent.get('lv'), talent.get('cd')))

    def refresh_buffs(self):
        previous = self.buff_tree.selection()
        self.buff_tree.delete(*self.buff_tree.get_children())
        if self.selected_npc_index is not None:
            for index, buff in enumerate(self.npc().get('buffs', [])):
                if not isinstance(buff, dict):
                    continue
                buff_id = buff.get('id', '')
                entry = self.buff_names.get(buff_id, {})
                duration = buff.get('duration', '')
                display_duration = 'PERMANENT (-1)' if duration == -1 else duration
                self.buff_tree.insert('', 'end', iid=f'buff_{index}',
                    values=(buff_id, entry.get('name','(unidentified)'), display_duration,
                            buff.get('stack',''), buff.get('level',''), entry.get('notes','')))
            for key in previous:
                if self.buff_tree.exists(key):
                    self.buff_tree.selection_set(key)
                    break
        self.update_buff_details()

    def update_buff_details(self):
        selected = self.buff_tree.selection()
        if not selected or self.selected_npc_index is None:
            self.buff_details.set('Select a buff above to view its full details.')
            return
        index = int(selected[0].split('_')[-1])
        buffs = self.npc().get('buffs', [])
        if not 0 <= index < len(buffs):
            self.buff_details.set('No buff selected.')
            return
        buff = buffs[index]
        entry = self.buff_names.get(buff.get('id'), {})
        self.buff_details.set(f"{buff.get('id','?')} — {entry.get('name','Unknown buff')}\n"
             f"{entry.get('notes','Effect has not been cataloged.')}\n"
             f"Duration: {buff.get('duration','?')} | Level: {buff.get('level','?')}")

    def reset_raw(self):
        t = self.raw_tree
        t.delete(*t.get_children())
        self.raw_paths = {}
        if self.data is None:
            return
        for key, value in self.data.items():
            self._node(t, self.raw_paths, '', key, (key,), value)

    def edit_field(self, event, tree, mapping):
        row = tree.identify_row(event.y)
        if not row or row not in mapping:
            return
        tree.focus(row)
        path = mapping[row]
        old = get_path(self.data, path)
        if isinstance(old, (list, dict)):
            tree.item(row, open=True)
            self.expand(tree, mapping, row)
            return
        if not self._check_edit():
            return
        last = str(path[-1])
        if last == 'id' or last in ('unitId','slotIndex','inventoryId','instanceId'):
            if not messagebox.askyesno('ID/reference warning', 'Editing identifiers can break references in your save. Continue?'):
                return
        if 'humanAttribute' in path:
            if not messagebox.askyesno('Attribute warning', 'The game may store derived character statistics separately. Changing a base attribute might not instantly recalculate all displayed values. Edit anyway?'):
                return
        text = simpledialog.askstring('Edit save field',
                    f"{'.'.join(map(str,path))}\nCurrent value ({type(old).__name__}):",
                    initialvalue=repr_value(old), parent=self)
        if text is None:
            return
        try:
            new = parse_value(old, text)
        except (ValueError, TypeError, OverflowError) as exc:
            messagebox.showerror('Invalid value', str(exc))
            return
        if new == old:
            return
        set_path(self.data, path, new)
        tree.item(row, values=(repr_value(new), type(new).__name__))
        if self.selected_npc_index is not None and path[:2] == ('npcs', self.selected_npc_index):
            self.refresh_all()
            if last in ('unitname','team'):
                self.filter_npcs()
        self.reset_raw() if tree is not self.raw_tree else None
        self.mark_dirty()

    def edit_mastery(self):
        if not self._check_edit():
            return
        selected = self.mastery_tree.selection()
        if not selected:
            messagebox.showinfo('Select mastery', 'Select a weapon mastery row first.')
            return
        index = int(selected[0][1:])
        npc = self.npc()
        current = npc['weaponMastery'][index]
        xp = npc['weaponMasteryEXP'][index]
        new_level = simpledialog.askinteger('Weapon mastery level', f'{MASTERIES[index]}: level',
                                             initialvalue=current, minvalue=0, parent=self)
        if new_level is None:
            return
        new_xp = simpledialog.askinteger('Weapon mastery XP', f'{MASTERIES[index]}: XP',
                                          initialvalue=xp, minvalue=0, parent=self)
        if new_xp is None or (new_level == current and new_xp == xp):
            return
        try:
            set_mastery(npc, index, new_level, new_xp)
        except (IndexError, TypeError, ValueError) as exc:
            messagebox.showerror('Mastery edit failed', str(exc))
            return
        self.mark_dirty()
        self.refresh_mastery()
        self.mastery_tree.selection_set(f'm{index}')
        self.refresh_character()
        self.reset_raw()

    def _equipment_selection(self):
        selected = self.equipment_tree.selection()
        if not selected:
            messagebox.showinfo('Select equipment', 'Select an equipment row first.')
            return None
        part, number = selected[0].rsplit('_', 1)
        return part, int(number)

    def enter_item_id(self):
        if not self._check_edit():
            return
        selected = self._equipment_selection()
        if not selected:
            return
        collection, slot = selected
        npc = self.npc()
        old_id = equipment_id(npc, collection, slot)
        new = simpledialog.askinteger('Item catalog ID',
                 'Enter a game item ID. Unknown IDs may break equipment loading.',
                 initialvalue=old_id, minvalue=1, parent=self)
        if new is not None:
            self._set_equipment(collection, slot, new)

    def clear_slot(self):
        if not self._check_edit():
            return
        selected = self._equipment_selection()
        if selected and messagebox.askyesno('Remove equipped item?',
                      'Clear this equipment slot? The removed item is NOT automatically sent to inventory.'):
            self._set_equipment(selected[0], selected[1], None)

    def _set_equipment(self, collection, slot, item_id):
        try:
            if equipment_id(self.npc(), collection, slot) == item_id:
                return
            set_equipment(self.npc(), collection, slot, item_id)
        except Exception as exc:
            messagebox.showerror('Equipment update failed', str(exc))
            return
        self.mark_dirty()
        self.refresh_equipment()
        key = f'{collection}_{slot}'
        if self.equipment_tree.exists(key):
            self.equipment_tree.selection_set(key)
        self.reset_raw()

    def choose_from_catalog(self, title, rows, category=None, kind=None):
        """Returns selected catalog entry or None. Restricts item catalog by slot."""
        window = tk.Toplevel(self)
        window.title(title)
        window.geometry('970x580' if kind in ('trait','buff') else '790x510')
        window.transient(self)
        result = {'entry': None}
        top = ttk.Frame(window, padding=10)
        top.pack(fill='both', expand=True)
        search = tk.StringVar()
        ttk.Label(top, text='Search ID, name, category, or full effect:' if kind in ('trait','buff')
                  else 'Search name, ID, or quality:').pack(anchor='w')
        search_box = ttk.Entry(top, textvariable=search)
        search_box.pack(fill='x', pady=5)
        trait_filter = tk.StringVar(value='All')
        if kind == 'trait':
            filter_bar = ttk.Frame(top)
            filter_bar.pack(fill='x', pady=(0,5))
            ttk.Label(filter_bar, text='Filter:').pack(side='left', padx=(0,6))
            ttk.Combobox(filter_bar, textvariable=trait_filter, state='readonly', width=16,
                         values=['All','Combat','Training','Profession','Drawback','Morale','Magic','Utility']).pack(side='left')
        if category is not None:
            ttk.Label(top, text=f'Showing known items compatible with {category} slots (by category only).',
                      foreground='#666666').pack(anchor='w', pady=(0,5))
        holder = ttk.Frame(top)
        holder.pack(fill='both', expand=True)
        tree = ttk.Treeview(holder, columns=('id','name','detail'), show='headings', selectmode='browse')
        for key, label, width in [('id','ID',90),('name','Name',240),('detail','Effect / quality',490)]:
            tree.heading(key, text=label)
            tree.column(key, width=width)
        tree.pack(side='left', fill='both', expand=True)
        scroll = ttk.Scrollbar(holder, orient='vertical', command=tree.yview)
        scroll.pack(side='right', fill='y')
        tree.configure(yscrollcommand=scroll.set)
        ordered = sorted(rows, key=lambda x: (str(x.get('name','')).casefold(), x.get('quality',''), x['id']))
        selected_rows = {}
        preview = tk.StringVar(value='Select an entry to read its full effect.' if kind in ('trait','buff') else '')

        def refresh(*_):
            tree.delete(*tree.get_children())
            selected_rows.clear()
            q = search.get().casefold().strip()
            for item in ordered:
                if category is not None and item.get('slot') != category:
                    continue
                text = f"{item['id']} {item.get('name','')} {item.get('quality','')} {item.get('notes','')} {' '.join(item.get('tags',[]))}".casefold()
                if q and q not in text:
                    continue
                if kind == 'trait' and trait_filter.get() != 'All':
                    wanted = trait_filter.get()
                    if wanted not in item.get('tags', []):
                        continue
                iid = str(item['id'])
                detail = (', '.join(item.get('tags', [])) if kind == 'trait' else
                          item.get('notes','') if kind == 'buff' else
                          item.get('quality') or item.get('group') or item.get('notes', ''))
                tree.insert('', 'end', iid=iid, values=(item['id'], item.get('name',''), detail))
                selected_rows[iid] = item
        def accept(_=None):
            sel = tree.selection()
            if sel and sel[0] in selected_rows:
                result['entry'] = selected_rows[sel[0]]
                window.destroy()
        def show_preview(_=None):
            if kind not in ('trait', 'buff'):
                return
            selected = tree.selection()
            item = selected_rows.get(selected[0]) if selected else None
            if item:
                preview.set(f"{item['id']} — {item.get('name','')}\n"
                            f"{item.get('notes','Effect not identified.')}")
            else:
                preview.set('Select an entry to read its complete effect.')
        search.trace_add('write', refresh)
        trait_filter.trace_add('write', refresh)
        tree.bind('<<TreeviewSelect>>', show_preview)
        tree.bind('<Double-1>', accept)
        tree.bind('<Return>', accept)
        if kind in ('trait','buff'):
            ttk.Label(top, textvariable=preview, wraplength=790, justify='left',
                      foreground='#484848').pack(fill='x', pady=(8,0))
        buttons = ttk.Frame(top)
        buttons.pack(fill='x', pady=(8,0))
        ttk.Button(buttons, text='Choose selected', command=accept).pack(side='left')
        ttk.Button(buttons, text='Cancel', command=window.destroy).pack(side='left', padx=8)
        refresh()
        search_box.focus_set()
        window.grab_set()
        window.wait_window()
        return result['entry']

    def pick_known_item(self):
        if not self._check_edit():
            return
        selected = self._equipment_selection()
        if not selected:
            return
        collection, slot = selected
        category = SLOT_CATEGORIES.get(slot)
        compatible = [v for v in self.items.values() if v.get('slot') == category]
        if not compatible:
            messagebox.showinfo('No known IDs', 'No cataloged items for this slot are cataloged yet. Use Enter item ID instead.')
            return
        item = self.choose_from_catalog('Select known game item', list(self.items.values()), category)
        if item:
            self._set_equipment(collection, slot, item['id'])

    def _trait_selection(self):
        sel = self.trait_tree.selection()
        if not sel:
            messagebox.showinfo('Select trait', 'Select a trait row first.')
            return None
        return int(sel[0].split('_')[-1])

    def choose_trait(self):
        if not self._check_edit():
            return
        trait = self.choose_from_catalog('Select known trait', list(self.trait_names.values()), kind='trait')
        if trait:
            self._apply_trait(trait['id'])

    def enter_trait(self):
        if not self._check_edit():
            return
        val = simpledialog.askinteger('Add trait ID', 'Enter existing game trait ID:', minvalue=0, parent=self)
        if val is not None:
            self._apply_trait(val)

    def _apply_trait(self, trait_id):
        try:
            add_trait(self.npc(), trait_id)
        except Exception as exc:
            messagebox.showerror('Cannot add trait', str(exc))
            return
        self.mark_dirty()
        self.refresh_traits()
        self.refresh_character()
        self.reset_raw()

    def delete_trait(self):
        if not self._check_edit():
            return
        idx = self._trait_selection()
        if idx is None:
            return
        if not messagebox.askyesno('Remove trait?', 'Remove this trait from the gladiator?'):
            return
        remove_trait(self.npc(), idx)
        self.mark_dirty()
        self.refresh_traits()
        self.refresh_character()
        self.reset_raw()

    def _buff_selection(self):
        sel = self.buff_tree.selection()
        if not sel:
            messagebox.showinfo('Select buff', 'Select a gladiator buff first.')
            return None
        return int(sel[0].split('_')[-1])

    def _apply_buff(self, buff_id):
        try:
            add_buff(self.npc(), buff_id, -1.0)
        except (ValueError, TypeError, KeyError) as exc:
            messagebox.showerror('Cannot add buff', str(exc))
            return
        self.mark_dirty()
        self.refresh_buffs()
        new_row = f"buff_{len(self.npc()['buffs']) - 1}"
        if self.buff_tree.exists(new_row):
            self.buff_tree.selection_set(new_row)
            self.buff_tree.see(new_row)
            self.update_buff_details()
        self.refresh_character()
        self.reset_raw()

    def choose_buff(self):
        if not self._check_edit():
            return
        item = self.choose_from_catalog('Add permanent gladiator buff',
                                        list(self.buff_names.values()), kind='buff')
        if item is None:
            return
        buff_id = item['id']
        self._apply_buff(buff_id)

    def enter_buff(self):
        if not self._check_edit():
            return
        buff_id = simpledialog.askstring('Add custom permanent buff',
            'Enter the exact internal string ID of an existing game buff\n'
            '(case-sensitive; duration will be -1):', parent=self)
        if buff_id is not None:
            self._apply_buff(buff_id.strip())

    def permanent_buff(self):
        if not self._check_edit():
            return
        idx = self._buff_selection()
        if idx is None:
            return
        self._change_buff_duration(idx, -1.0)

    def edit_buff_duration(self):
        if not self._check_edit():
            return
        idx = self._buff_selection()
        if idx is None:
            return
        old = self.npc()['buffs'][idx].get('duration', -1.0)
        value = simpledialog.askfloat('Buff duration',
            'Set duration to -1 for permanent, or another nonnegative number for a timed buff:',
            initialvalue=old, parent=self)
        if value is not None:
            self._change_buff_duration(idx, value)

    def edit_buff_level(self):
        if not self._check_edit():
            return
        idx = self._buff_selection()
        if idx is None:
            return
        record = self.npc()['buffs'][idx]
        current = record.get('level', 1)
        if type(current) is not int or current < 1:
            current = 1
        value = simpledialog.askinteger('Buff level',
            f"Level for {record.get('id', 'selected buff')}:",
            initialvalue=current, minvalue=1, parent=self)
        if value is None or value == record.get('level'):
            return
        try:
            set_buff_level(self.npc(), idx, value)
        except (ValueError, TypeError, KeyError, IndexError) as exc:
            messagebox.showerror('Cannot edit buff level', str(exc))
            return
        self.mark_dirty()
        self.refresh_buffs()
        self.refresh_character()
        self.reset_raw()

    def _change_buff_duration(self, idx, value):
        try:
            record = self.npc()['buffs'][idx]
            if record.get('duration') == value:
                return
            set_buff_duration(self.npc(), idx, value)
        except (ValueError, TypeError, KeyError, IndexError) as exc:
            messagebox.showerror('Cannot edit buff', str(exc))
            return
        self.mark_dirty()
        self.refresh_buffs()
        self.refresh_character()
        self.reset_raw()

    def delete_buff(self):
        if not self._check_edit():
            return
        idx = self._buff_selection()
        if idx is None or not messagebox.askyesno('Remove buff?',
                'Remove the selected buff from this gladiator?'):
            return
        try:
            remove_buff(self.npc(), idx)
        except (ValueError, IndexError) as exc:
            messagebox.showerror('Cannot remove buff', str(exc))
            return
        self.mark_dirty()
        self.refresh_buffs()
        self.refresh_character()
        self.reset_raw()

    def _talent_selection(self):
        sel = self.talent_tree.selection()
        if not sel:
            messagebox.showinfo('Select talent', 'Select a combat talent first.')
            return None
        return int(sel[0].split('_')[-1])

    def edit_talent(self):
        if not self._check_edit():
            return
        idx = self._talent_selection()
        if idx is None:
            return
        old = self.npc()['talents'][idx].get('lv', 1)
        new = simpledialog.askinteger('Talent level', 'New talent level:', initialvalue=old, minvalue=1, parent=self)
        if new is None or new == old:
            return
        try:
            edit_talent_level(self.npc(), idx, new)
        except Exception as exc:
            messagebox.showerror('Talent edit failed', str(exc))
            return
        self.mark_dirty()
        self.refresh_talents()
        self.refresh_character()
        self.reset_raw()

    def choose_talent(self):
        if not self._check_edit():
            return
        item = self.choose_from_catalog('Select known talent', list(self.talent_names.values()))
        if item:
            self._prompt_add_talent(item['id'])

    def enter_talent(self):
        if not self._check_edit():
            return
        talent_id = simpledialog.askinteger('New talent ID', 'Enter an existing game talent ID:', minvalue=0, parent=self)
        if talent_id is not None:
            self._prompt_add_talent(talent_id)

    def _prompt_add_talent(self, talent_id):
        level = simpledialog.askinteger('New talent level', f'Level for talent ID {talent_id}:',
                                        initialvalue=1, minvalue=1, parent=self)
        if level is None:
            return
        try:
            add_talent(self.npc(), talent_id, level)
        except Exception as exc:
            messagebox.showerror('Cannot add talent', str(exc))
            return
        self.mark_dirty()
        self.refresh_talents()
        self.refresh_character()
        self.reset_raw()

    def delete_talent(self):
        if not self._check_edit():
            return
        idx = self._talent_selection()
        if idx is None or not messagebox.askyesno('Remove talent?', 'Remove this combat talent?'):
            return
        remove_talent(self.npc(), idx)
        self.mark_dirty()
        self.refresh_talents()
        self.refresh_character()
        self.reset_raw()

    def mark_dirty(self):
        self.dirty = True
        self._edit_state()
        self.status.set('Unsaved changes. Close the game before saving. An additional pre-save backup will be made.')

    def save(self):
        if not self.path or not self.backup_done or not self.dirty:
            return
        if not messagebox.askyesno('Write save?', 'Is Blackthorn Arena: Reforged completely closed?\n\n'
                 'A new pre-save backup will be created, then the original save overwritten atomically.'):
            return
        try:
            new_raw = write_document(self.path, self.data, self.encoding, self.source_bytes)
        except Exception as exc:
            messagebox.showerror('Save failed — changes not written', str(exc))
            return
        self.source_bytes = new_raw
        self.dirty = False
        self._edit_state()
        self.status.set('Saved with backup. For RoleLib, test by importing into a NEW game.' if self.encoding.startswith('rolelib:') else
                        'Save written and backup retained. Reopen the game to check changes.')
        messagebox.showinfo('Save complete', 'Role Library saved. Test the custom gladiators in a NEW campaign before deleting backups.' if self.encoding.startswith('rolelib:') else
                            'File saved. Check the changes in-game before deleting any backup.')

    def _close(self):
        if self._ask_discard():
            self.destroy()


if __name__ == '__main__':
    Editor().mainloop()
