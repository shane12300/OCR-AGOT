# OCR AGOT
A compatibility patch for OCR Support and A Game of Thrones mods for Crusader Kings 3.

This is a continuation of [Agamidae's original patch](https://github.com/Agamidae/OCR-AGOT), which stopped at AGOT 0.2.4.1 in April 2024. All credit for the original patch and for OCR Support belongs to Agamidae.

# What you need

- Crusader Kings 3 **version 1.19**. AGOT 0.5.2.1 does not run on newer versions. In Steam, right-click the game, choose Properties, then Betas, and pick the 1.19 branch.
- [A Game of Thrones 0.5.2.1](https://steamcommunity.com/sharedfiles/filedetails/?id=2962333032)
- [OCR Support 4.6, the maintained fork by Lauju](https://steamcommunity.com/sharedfiles/filedetails/?id=3849216115) ([GitHub](https://github.com/Lauju1909/CK3-OCR-upstream-fork))
- This patch, version 2.0.0

The launcher will warn that OCR Support is made for 1.21. That is expected; this patch supplies what OCR Support needs to work on 1.19.

[Visit the OCR Support guide if you haven't used it before.](https://lauju1909.github.io/CK3-OCR-upstream-fork/)

# Load order

The mods in your playset must be in this order:

1. A Game of Thrones
1. OCR Support
1. OCR AGOT

Do not enable the old Steam Workshop version of OCR AGOT or the original OCR Support at the same time.

Consider making a new playset so you can switch to the normal version of the game without disabling mods.

# Installation

Place the OCR-AGOT folder and OCR-AGOT.mod in Documents\Paradox Interactive\Crusader Kings III\mod

Create the mod folder if it doesn't exist.

When updating, you only need to replace the OCR-AGOT folder.

## Git

Clone the repo to Documents\Paradox Interactive\Crusader Kings III\mod and use the default OCR-AGOT name for the new folder.

Then copy OCR-AGOT Git version.mod to the \mod folder. It links to OCR-AGOT/OCR-AGOT, so if you rename the folder, change the path in this file too. You only need to copy it once.

# What works in 2.0.0

- Map coordinates, map modes and special building names, rebuilt for AGOT's current map
- OCR hotkeys on 1.19
- County view, faith window, ruler designer and fullscreen events, in versions that work on 1.19
- Ruins, including reconstruction
- Council: Kingsguard tab, castellan, admiral, Night's Watch positions
- Patron gods
- Mega war punishments, shown as a normal event instead of a court event
- Event choices: artifact, character, strong seed and Valyrian steel selection, artifact naming
- AGOT's own event windows (dragon events, feasts, duels, White Book, customizer), shown in the standard OCR event layout
- Squires, knights and paramours in the character window, bastard cadet houses, revenge and rescue wars, spies

# Not adapted yet

- Dragons: character view, dragonpit, sieges, war window, interactions
- Bodyguards
- Knight tree, ledger, spy network window, banking, house feuds, dragon customizer, dragon egg selection
- The "vanilla view" toggle shows nothing for the character, council, county, culture, house, faith, intrigue, realm, declare war and modify vassal windows
- A few lines in OCR Support's HUD, decisions and government windows use 1.21 features and will be blank on 1.19

Please report problems with your error.log from Documents\Paradox Interactive\Crusader Kings III\logs.

# For maintainers

The tools folder is not part of the mod. Each script reads AGOT from your Steam Workshop folder; set the environment variables named in tools/paths.py if your folders differ.

After an AGOT update, run:

```
python tools/gen_map_coordinates.py
python tools/gen_map_modes.py
python tools/gen_special_buildings.py
python tools/gen_mega_wars.py
python tools/gen_event_widgets.py
python tools/gen_event_windows.py
python tools/gen_shortcut_windows.py
python tools/validate.py
```

- validate.py checks brace balance, that every template, widget type, scripted GUI and event the patch uses exists, and that no patch file calls a game function newer than AGOT's game version.
- gen_shortcut_windows.py copies every OCR Support interface file that uses a 1.21 map mode shortcut name into the patch with the 1.19 name, because a mod cannot change the game's shortcut list. Rerun it after every OCR Support update.
- sync-test-copy.ps1 copies the mod into your CK3 mod folder as "OCR AGOT LOCAL TEST".

When AGOT moves to CK3 1.21, run `python tools/gen_shortcut_windows.py --remove` and delete these from the patch so OCR Support's own files are used again: gui/window_county_view.gui, gui/window_faith.gui, gui/window_ruler_designer.gui, gui/event_windows/fullscreen_event.gui. Then change supported_version in the three .mod files.
