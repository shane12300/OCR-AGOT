"""Regenerate the OCR version of AGOT's dragon customizer.

Writes gui/event_window_widgets/agot_dragon_customizer.gui, with AGOT's file name and widget name so it
replaces AGOT's. AGOT's widget is a colour palette you click on plus about fifty mouse sliders. The OCR
version keeps the same tabs, colour channels, rows and scripted GUI calls as a list of text buttons:

  - every row is one line, "label, current value"; clicking it opens that row's controls underneath
  - controls: decrease, increase, reset (AGOT's own _minus, _plus and _reset calls) and "set to" buttons
    that use the same _set call AGOT's slider uses
  - hue rows offer colours by name and say the current colour's name; brightness rows do the same with
    shades. The names are worked out from AGOT's palette image, where hue runs left to right and
    brightness runs from white at the top to black at the bottom
  - list rows (horn shape, patterns, shading) get previous, next and reset

The script stops if AGOT's widget no longer has the shape it expects.

Run after every AGOT update:  python tools/gen_dragon_customizer.py
"""
import colorsys
import os
import re
import struct

from paths import AGOT, PATCH

REL = os.path.join("gui", "event_window_widgets", "agot_dragon_customizer.gui")
TYPES = os.path.join("gui", "custom_gui", "agot_dragon_customizer.gui")
PALETTE = os.path.join("gfx", "models", "portraits", "decals", "color_palettes", "dragon_skin_palette.dds")
CELLS = 40  # AGOT's palette grid: agot_dragon_set_color divides the clicked cell index by CELLS - 1

ROOT = "GuiScope.SetRoot( GetPlayer.MakeScope )"
OPEN = "agot_ocr_dc_row"  # variable holding the row whose controls are open

# colour name -> hue range in degrees, in the order they are offered
HUES = [("red", 345, 15), ("orange", 15, 45), ("yellow", 45, 70), ("yellow_green", 70, 100), ("green", 100, 150),
        ("blue_green", 150, 175), ("cyan", 175, 195), ("light_blue", 195, 225), ("blue", 225, 255),
        ("purple", 255, 285), ("magenta", 285, 320), ("pink", 320, 345)]
# shade name -> where it sits: 0 = white end, 1 = the pure colour, 2 = black end
SHADES = [("white", 0.0), ("very_pale", 0.3), ("light", 0.6), ("pure", 1.0), ("dark", 1.33), ("very_dark", 1.62),
          ("black", 2.0)]
PERCENTS = [0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100]


def fail(msg):
    raise SystemExit(f"AGOT's dragon customizer has changed shape ({msg}); update tools/gen_dragon_customizer.py")


def read(rel):
    with open(os.path.join(AGOT, rel), encoding="utf-8-sig") as f:
        return f.read().replace("\r\n", "\n").split("\n")


def code(line):
    return re.sub(r'"[^"\n]*"', '""', re.sub(r"#.*", "", line))


def block_end(lines, start):
    depth = 0
    for j in range(start, len(lines)):
        c = code(lines[j])
        depth += c.count("{") - c.count("}")
        if depth == 0:
            return j
    fail(f"unclosed block at line {start + 1}")


def children(lines, a, b):
    """(key, first, last) for every child block of the block spanning lines a..b."""
    i = a + 1
    while i < b:
        m = re.match(r'^\s*(blockoverride\s+"[^"]+"|[A-Za-z_0-9]+)\s*=?\s*\{', code_keep(lines[i]))
        if m:
            j = block_end(lines, i)
            yield m.group(1), i, j
            i = j + 1
        else:
            i += 1


def code_keep(line):
    """The line without its comment but with strings kept."""
    out, quoted = [], False
    for ch in line:
        if ch == '"':
            quoted = not quoted
        if ch == "#" and not quoted:
            break
        out.append(ch)
    return "".join(out)


def props(lines, a, b):
    """Direct 'key = value' lines of the block spanning a..b (not those of nested blocks)."""
    found, i = [], a + 1
    while i < b:
        text = code_keep(lines[i]).strip()
        if re.match(r'^(blockoverride\s+"[^"]+"|[A-Za-z_0-9]+)\s*=?\s*\{', text):
            i = block_end(lines, i) + 1
            continue
        m = re.match(r"^([A-Za-z_0-9]+)\s*=\s*(.+)$", text)
        if m:
            found.append((m.group(1), m.group(2).strip()))
        i += 1
    return found


def overrides(lines, a, b):
    return {k.split('"')[1]: (s, e) for k, s, e in children(lines, a, b) if k.startswith("blockoverride")}


# ---------------------------------------------------------------- palette image

def load_palette():
    with open(os.path.join(AGOT, PALETTE), "rb") as f:
        data = f.read()
    if data[:4] != b"DDS " or data[84:88] != b"DXT5":
        fail("the palette image is no longer a DXT5 DDS file")
    height, width = struct.unpack_from("<II", data, 12)
    return data, width, height


def pixel(img, x, y):
    data, width, _ = img
    c0, c1, idx = struct.unpack_from("<HHI", data, 128 + ((y // 4) * (width // 4) + x // 4) * 16 + 8)

    def rgb(c):
        return ((c >> 11) & 31) / 31, ((c >> 5) & 63) / 63, (c & 31) / 31

    p, q = rgb(c0), rgb(c1)
    table = [p, q, tuple((2 * p[i] + q[i]) / 3 for i in range(3)), tuple((p[i] + 2 * q[i]) / 3 for i in range(3))]
    return table[(idx >> (2 * ((y % 4) * 4 + x % 4))) & 3]


def cell(img, hue_idx, val_idx):
    _, width, height = img
    return pixel(img, int((hue_idx + 0.5) / CELLS * width), int((val_idx + 0.5) / CELLS * height))


def hue_name(deg):
    for name, lo, hi in HUES:
        if (lo <= deg < hi) if lo < hi else (deg >= lo or deg < hi):
            return name
    fail("hue table has a gap")


def palette_tables():
    """Named hues and shades as (name, preset value, lower bound, upper bound), values 0..1 as AGOT stores them."""
    img = load_palette()
    top, bottom = cell(img, 0, 0), cell(img, 0, CELLS - 1)
    if min(top) < 0.85 or max(bottom) > 0.15:
        fail("the palette no longer runs from white at the top to black at the bottom")
    # the row where colours are purest
    strength = [sum(colorsys.rgb_to_hsv(*cell(img, h, v))[1] * colorsys.rgb_to_hsv(*cell(img, h, v))[2]
                    for h in range(CELLS)) for v in range(CELLS)]
    pure = strength.index(max(strength))
    if not CELLS * 0.3 < pure < CELLS * 0.7:
        fail("the purest colours are no longer in the middle rows of the palette")

    degrees = [colorsys.rgb_to_hsv(*cell(img, h, pure))[0] * 360 for h in range(CELLS)]
    names = [hue_name(deg) for deg in degrees]
    runs, start = [], 0
    for h in range(1, CELLS + 1):
        if h == CELLS or names[h] != names[start]:
            runs.append((names[start], start, h - 1))
            start = h
    if len(runs) < 8:
        fail("the palette no longer holds a full range of hues")
    last = CELLS - 1
    # one button per colour name: the palette cell closest to the middle of that name's hue range
    best = {}
    for name, lo, hi in HUES:
        centre = ((lo + hi) / 2 if lo < hi else ((lo + hi + 360) / 2) % 360)
        own = [h for h in range(CELLS) if names[h] == name]
        if own:
            best[name] = min(own, key=lambda h: min(abs(degrees[h] - centre), 360 - abs(degrees[h] - centre)))
    hues = []
    for name, a, b in runs:
        preset = best[name] / last if a <= best[name] <= b else None  # a name can come round again at the other edge
        hues.append((name, preset, (a - 0.5) / last, (b + 0.5) / last))

    points = []
    for name, pos in SHADES:
        idx = pos * pure if pos <= 1 else pure + (pos - 1) * (last - pure)
        points.append((name, idx / last))
    shades = []
    for n, (name, value) in enumerate(points):
        lo = -1.0 if n == 0 else (points[n - 1][1] + value) / 2
        hi = 2.0 if n == len(points) - 1 else (value + points[n + 1][1]) / 2
        shades.append((name, value, lo, hi))
    return hues, shades


# ---------------------------------------------------------------- output helpers

class Out:
    def __init__(self):
        self.lines = []

    def add(self, depth, *texts):
        for t in texts:
            self.lines.append("\t" * depth + t if t else "")


def fixed(value):
    return "(CFixedPoint)%s" % (("%.4f" % value).rstrip("0").rstrip(".") or "0")


def set_call(sgui, value):
    return f"[GetScriptedGui('{sgui}').Execute( {ROOT}.AddScope('value', MakeScopeValue('{fixed(value)}')).End )]"


def between(expr, lo, hi):
    return f"[And(Not(LessThan_CFixedPoint({expr}, '{fixed(lo)}')), LessThan_CFixedPoint({expr}, '{fixed(hi)}'))]"


def small_button(out, d, text_line, lines, enabled=None, tooltip=None):
    out.add(d, "button_text = {")
    for l in lines:
        out.add(d + 1, l)
    if enabled:
        out.add(d + 1, f"enabled = {enabled}",
                'blockoverride "disabled" {', f'\tvisible = "[Not({enabled[2:-2]})]"', "}")
    if tooltip:
        out.add(d + 1, f"tooltip = {tooltip}")
    out.add(d + 1, 'blockoverride "text" {', "\t" + text_line, "}")
    out.add(d, "}")


def action_lines(lines, span):
    """onclick and enabled of one of AGOT's reset / minus / plus overrides."""
    got = dict(props(lines, *span))
    if "onclick" not in got:
        fail(f"a control near line {span[0] + 1} has no onclick")
    return [f"onclick = {got['onclick']}"], got.get("enabled")


# ---------------------------------------------------------------- rows

def convert_row(out, d, lines, key, a, b, number, hues, shades):
    ov = overrides(lines, a, b)
    direct = dict(props(lines, a, b))
    for need in ("label", "value", "reset", "minus", "plus"):
        if need not in ov:
            fail(f"the row at line {a + 1} has no \"{need}\" part")
    label = dict(props(lines, *ov["label"]))
    value_text = dict(props(lines, *ov["value"])).get("text")
    if "text" not in label or not value_text:
        fail(f"the row at line {a + 1} has no label or value text")
    row = f"r{number}"
    slider = key == "agot_dc_slider_row"
    kind = expr = sgui = None
    if slider:
        if "slider_datacontext" not in ov:
            fail(f"the slider at line {a + 1} has no scripted GUI to set its value")
        m = re.search(r"GetScriptedGui\('([a-z_0-9]+)'\)", dict(props(lines, *ov["slider_datacontext"])).get("datacontext", ""))
        e = re.match(r'^"\[(.+)\|0%\]"$', value_text)
        if not m or not e:
            fail(f"the slider at line {a + 1} is not a percentage with a set call")
        sgui, expr = m.group(1), e.group(1)
        channel_row = "agot_dc_channel" in direct.get("visible", "")
        if channel_row and re.search(r"_hue_svalue'\)$", expr):
            kind = "hue"
        elif channel_row and re.search(r"_value_svalue'\)$", expr):
            kind = "shade"
    lock = dict(props(lines, *ov["interaction_enabled"])).get("enabled") if "interaction_enabled" in ov else None

    # a mode switch in front of the slider (dragonfire rows)
    mode = None
    if "prefix_widget" in ov:
        text = "\n".join(lines[ov["prefix_widget"][0]:ov["prefix_widget"][1] + 1])
        t = re.search(r"GetScriptedGui\('([a-z_0-9]+_toggle)'\)", text)
        shown = re.search(r'text = ("\[Localize\(Concatenate\(.+\)\)\]")', text)
        tip = re.search(r"tooltip = ([a-z_0-9]+)", text)
        if not t or not shown:
            fail(f"the mode switch at line {ov['prefix_widget'][0] + 1} is not a toggle with a name")
        mode = (t.group(1), shown.group(1), tip.group(1) if tip else None)

    out.add(d, "vbox = {", "\tlayoutpolicy_horizontal = expanding")
    if "visible" in direct:
        out.add(d + 1, f"visible = {direct['visible']}")
    # the row itself
    out.add(d + 1, "button_text = {", "\tlayoutpolicy_horizontal = expanding",
            f"\tonclick = \"[GetVariableSystem.SetOrToggle('{OPEN}', '{row}')]\"")
    if "tooltip" in label:
        out.add(d + 2, f"tooltip = {label['tooltip']}")
    out.add(d + 2, 'blockoverride "text" {', f"\ttext = {label['text']}", "}")
    out.add(d + 2, 'blockoverride "extra" {', "\tspacing = 3")
    if kind:
        for name, _, lo, hi in (hues if kind == "hue" else shades):
            out.add(d + 3, "text_single = {", f'\tvisible = "{between(expr, lo, hi)}"',
                    f'\traw_text = "[Localize(\'agot_ocr_dc_{kind}_{name}\')],"', "}")
    out.add(d + 3, "text_single = {", f"\ttext = {value_text}", "}")
    if mode:
        out.add(d + 3, "text_single = {", f"\ttext = {mode[1]}", "}")
    out.add(d + 3, "text_single = {", f"\tvisible = \"[GetVariableSystem.HasValue('{OPEN}', '{row}')]\"",
            '\ttext = "agot_ocr_dc_open"', "}")
    out.add(d + 2, "}")
    out.add(d + 1, "}")
    # its controls
    out.add(d + 1, "vbox = {", "\tlayoutpolicy_horizontal = expanding", "\tmargin_left = 20",
            f"\tvisible = \"[GetVariableSystem.HasValue('{OPEN}', '{row}')]\"")
    out.add(d + 2, "hbox = {", "\tlayoutpolicy_horizontal = expanding", "\tspacing = 6")
    if mode:
        small_button(out, d + 3, 'text = "agot_ocr_dc_switch_mode"',
                     [f"onclick = \"[GetScriptedGui('{mode[0]}').Execute( {ROOT}.End)]\""],
                     f"\"[GetScriptedGui('{mode[0]}').IsValid( {ROOT}.End)]\"", mode[2])
    words = ("less", "more") if slider else ("previous", "next")
    for part, word in (("minus", words[0]), ("plus", words[1]), ("reset", "reset")):
        acts, enabled = action_lines(lines, ov[part])
        small_button(out, d + 3, f'text = "agot_ocr_dc_{word}"', acts, enabled)
    out.add(d + 3, "expand = {}")
    out.add(d + 2, "}")
    if slider:
        # "set to" buttons, a few per line so the line fits the event window
        if kind:
            presets = [(f'text = "agot_ocr_dc_{kind}_{name}"', value)
                       for name, value, _, _ in (hues if kind == "hue" else shades) if value is not None]
            if kind == "hue":
                order = [h[0] for h in HUES]
                presets.sort(key=lambda t: order.index(t[0].split("agot_ocr_dc_hue_")[1].rstrip('"')))
            per_line = 6
        else:
            presets = [(f'raw_text = "{p}%"', p / 100) for p in PERCENTS]
            per_line = len(presets)
        for n in range(0, len(presets), per_line):
            out.add(d + 2, "hbox = {", "\tlayoutpolicy_horizontal = expanding", "\tspacing = 6")
            if n == 0:
                out.add(d + 3, "text_single = {", '\ttext = "agot_ocr_dc_set_to"', "}")
            for text_line, value in presets[n:n + per_line]:
                small_button(out, d + 3, text_line, [f'onclick = "{set_call(sgui, value)}"'], lock)
            out.add(d + 3, "expand = {}")
            out.add(d + 2, "}")
    out.add(d + 1, "}")
    out.add(d, "}")
    return kind


def main():
    lines = read(REL)
    types = "\n".join(read(TYPES))
    hues, shades = palette_tables()

    root_a = next((i for i, l in enumerate(lines) if re.match(r"^widget\s*=\s*\{", l)), None)
    if root_a is None or 'name = "agot_dragon_customizer"' not in "\n".join(lines[:8]):
        fail("the widget is not named agot_dragon_customizer")
    oncreate = [f"oncreate = {v}" for k, v in props(lines, root_a, block_end(lines, root_a)) if k == "oncreate"]
    if len(oncreate) < 3:
        fail("the start-up calls are missing")

    # tabs
    tabs = re.findall(r"onclick = \"\[GetVariableSystem\.Set\('agot_dc_tab', '([a-z]+)'\)\]\"\s*\n\s*down = .+\n\s*text = ([a-z_]+)",
                      "\n".join(lines))
    if len(tabs) < 2:
        fail("the tab buttons are missing")
    # colour channels, defined in the palette type
    channels = re.findall(r"onclick = \"\[GetVariableSystem\.Set\('agot_dc_channel', '([a-z]+)'\)\]\"\s*\n\s*onclick = \"(\[GetScriptedGui\('agot_dc_select_channel'\)[^\"]+\])\"\s*\n\s*down = .+\n\s*text = ([a-z_]+)", types)
    if len(channels) < 2:
        fail("the colour channel buttons are missing")

    # whole-dragon buttons, copied call for call
    def top_button(name, need):
        i = next((i for i, l in enumerate(lines) if re.match(r"^\s*%s\s*=\s*\{" % name, l)), None)
        if i is None:
            fail(f"the {name} button is missing")
        got = props(lines, i, block_end(lines, i))
        if not any(need in v for k, v in got):
            fail(f"the {name} button no longer calls {need}")
        return ([f"onclick = {v}" for k, v in got if k == "onclick"], dict(got).get("enabled"), dict(got).get("tooltip"))

    tops = [("randomize", top_button("button_randomize", "agot_dragon_customizer_randomize")),
            ("reset_all", top_button("button_replace", "agot_dragon_customizer_reset_all")),
            ("store", top_button("button_store_values", "agot_store_dragon_dna")),
            ("apply", top_button("button_apply_values", "agot_apply_dragon_dna")),
            ("undo", top_button("button_restore_values", "agot_undo_applied_dragon_dna"))]

    out = Out()
    out.add(0, "# Generated by tools/gen_dragon_customizer.py from AGOT's widget of the same name. Do not edit by hand.",
            "vbox = {", "\tallow_outside = yes", '\tname = "agot_dragon_customizer"',
            "\tlayoutpolicy_horizontal = expanding", "\tusing = force_ocr",
            '\tdatacontext = "[GetPlayer.MakeScope]" # AGOT\'s value texts read the dragon being edited from the player',
            "")
    for l in oncreate:
        out.add(1, l)
    out.add(1, f"oncreate = \"[GetVariableSystem.Clear('{OPEN}')]\"", "")
    out.add(1, "text_multi_wide = {", '\ttext = "agot_ocr_dc_help"', "}", "")

    # tabs
    out.add(1, "hbox = {", "\tlayoutpolicy_horizontal = expanding", "\tspacing = 6")
    for tab, text in tabs:
        out.add(2, "button_text = {", f"\tonclick = \"[GetVariableSystem.Set('agot_dc_tab', '{tab}')]\"",
                f"\tonclick = \"[GetVariableSystem.Clear('{OPEN}')]\"",
                '\tblockoverride "selected" {', f"\t\tvisible = \"[GetVariableSystem.HasValue('agot_dc_tab', '{tab}')]\"", "\t}",
                '\tblockoverride "text" {', f"\t\ttext = {text}", "\t}", "}")
    out.add(2, "expand = {}")
    out.add(1, "}")
    # whole-dragon buttons
    out.add(1, "hbox = {", "\tlayoutpolicy_horizontal = expanding", "\tspacing = 6")
    for word, (acts, enabled, tooltip) in tops:
        small_button(out, 2, f'text = "agot_ocr_dc_{word}"', acts, enabled, tooltip)
    out.add(2, "expand = {}")
    out.add(1, "}", "")

    # tab contents
    number = counts_slider = counts_list = named = 0
    for tab, _ in tabs:
        marker = f"visible = \"[GetVariableSystem.HasValue('agot_dc_tab', '{tab}')]\""
        v = next((i for i, l in enumerate(lines) if l.strip() == marker), None)
        if v is None:
            fail(f"the {tab} tab has no content")
        a = max(i for i in range(v) if re.match(r"^\s*vbox\s*=\s*\{", lines[i]))
        b = block_end(lines, a)
        if not a < v < b:
            fail(f"the {tab} tab is not a single list")
        out.add(1, "vbox = {", "\tlayoutpolicy_horizontal = expanding", "\t" + marker)
        for key, s, e in children(lines, a, b):
            if key == "agot_dragon_customizer_color_picker":
                out.add(2, "hbox = {", "\tlayoutpolicy_horizontal = expanding", "\tspacing = 6",
                        "\ttext_single = {", '\t\ttext = "agot_ocr_dc_channel"', "\t}")
                for channel, select, text in channels:
                    out.add(3, "button_text = {", f"\tonclick = \"[GetVariableSystem.Set('agot_dc_channel', '{channel}')]\"",
                            f'\tonclick = "{select}"', f"\tonclick = \"[GetVariableSystem.Clear('{OPEN}')]\"",
                            '\tblockoverride "selected" {',
                            f"\t\tvisible = \"[GetVariableSystem.HasValue('agot_dc_channel', '{channel}')]\"", "\t}",
                            '\tblockoverride "text" {', f"\t\ttext = {text}", "\t}", "}")
                out.add(3, "expand = {}")
                out.add(2, "}")
            elif key in ("agot_dc_slider_row", "agot_dc_template_row"):
                number += 1
                kind = convert_row(out, 2, lines, key, s, e, number, hues, shades)
                named += 1 if kind else 0
                if key == "agot_dc_slider_row":
                    counts_slider += 1
                else:
                    counts_list += 1
            elif key == "text_single":
                text = dict(props(lines, s, e)).get("text")
                if text:
                    out.add(2, "text_single = {", "\tlayoutpolicy_horizontal = expanding", "\tmargin_top = 6",
                            f"\ttext = {text}", "}")
            elif key in ("divider_light", "spacer", "expand"):
                continue
            else:
                fail(f"unknown part \"{key}\" at line {s + 1}")
        out.add(2, "expand = {}")
        out.add(1, "}", "")
    out.add(1, "expand = {}")
    out.add(0, "}", "")

    src_rows = sum(1 for l in lines if re.match(r"^\s*agot_dc_(slider|template)_row\s*=\s*\{", l))
    if number != src_rows:
        fail(f"{src_rows} rows in AGOT's file but only {number} were inside a tab")
    with open(os.path.join(PATCH, REL), "w", encoding="utf-8-sig", newline="\n") as f:
        f.write("\n".join(out.lines))
    print(f"wrote {REL}: {len(tabs)} tabs, {len(channels)} colour channels, {counts_slider} sliders "
          f"({named} with colour or shade names), {counts_list} lists")
    print("colour names used: " + ", ".join(f"{n} {v:.3f}" for n, v, _, _ in sorted((h for h in hues if h[1] is not None), key=lambda h: [x[0] for x in HUES].index(h[0]))))
    print("shade names used: " + ", ".join(f"{n} {v:.3f}" for n, v, _, _ in shades))


if __name__ == "__main__":
    main()
