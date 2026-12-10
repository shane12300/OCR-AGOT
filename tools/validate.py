"""Static checks for the OCR-AGOT patch. Run from anywhere:  python tools/validate.py

Reports
  1. files with unbalanced braces
  2. templates, widget types and scripted GUIs the patch uses that nothing defines
  3. AGOT hooks the OCR mod offers that the patch does not fill (information only)
  4. hooks the patch defines that the OCR mod never uses (dead code)
  5. data functions in patch GUI files that are known neither to AGOT's GUI nor to the last
     pre-1.18 OCR Support release, which usually means they need a newer game than AGOT supports
  6. event widgets, scripted effects and events the patch references that do not exist
Exit code 1 if 1, 2, 5 or 6 find anything.
"""
import io
import os
import re
import subprocess
import sys
import tarfile

from paths import AGOT, FORK, FORK_REPO, PATCH, VANILLA

OLD_OCR_TAG = "v4.2"  # last OCR Support release made before CK3 1.18


def strip(text):
    return re.sub(r"#.*", "", text)


def read(path):
    with open(path, encoding="utf-8-sig", errors="replace") as f:
        return f.read()


def walk(root, sub, exts):
    for d, _, fs in os.walk(os.path.join(root, sub)):
        for f in fs:
            if f.endswith(exts):
                yield os.path.join(d, f)


def old_ocr_gui():
    """GUI and data_binding text of the old OCR release, straight from the fork's git history."""
    try:
        raw = subprocess.run(["git", "-C", FORK_REPO, "archive", OLD_OCR_TAG, "OCR-Support/gui",
                              "OCR-Support/data_binding"], capture_output=True, check=True).stdout
    except Exception as e:  # noqa: BLE001
        print(f"note: could not read {OLD_OCR_TAG} from the fork repo ({e}); check 5 will be stricter")
        return ""
    out = []
    with tarfile.open(fileobj=io.BytesIO(raw)) as tar:
        for m in tar.getmembers():
            if m.isfile() and m.name.endswith((".gui", ".txt")):
                out.append(tar.extractfile(m).read().decode("utf-8-sig", errors="replace"))
    return "\n".join(out)


def functions(text):
    found = set()
    for string in re.findall(r'"([^"\n]*)"', text):
        for expr in re.findall(r"\[([^\[\]]*)\]", string):  # every [ ... ] in the string, not only whole-string ones
            found |= set(re.findall(r"\b([A-Z][A-Za-z0-9_]{2,})\b", re.sub(r"'[^']*'", "", expr)))
    return found


class Mod:
    def __init__(self, root):
        self.root = root
        self.defs, self.uses, self.sgui_calls, self.widget_calls = {}, {}, {}, {}
        self.funcs, self.macros, self.sguis, self.names = set(), set(), set(), set()
        self.gui_text, self.added_uses = {}, {}
        for f in walk(root, "gui", ".gui"):
            rel = os.path.relpath(f, root).replace("\\", "/")
            raw = read(f)
            if raw.lstrip("\ufeff").startswith("# OCR AGOT shortcut copy"):
                # OCR Support's own file with 1.19 shortcut names (gen_shortcut_windows.py); checked as fork code,
                # apart from the lines that script adds for AGOT
                for m in re.finditer(r"(?m)^\s*([A-Za-z_][A-Za-z_0-9]*)\s*=\s*\{[^\n]*# OCR AGOT", raw):
                    self.added_uses.setdefault(m.group(1), rel)
                continue
            t = strip(raw)
            self.gui_text[rel] = t
            for m in re.finditer(r"\btemplate\s+([A-Za-z_0-9]+)", t):
                self.defs.setdefault(m.group(1), rel)
            for m in re.finditer(r"\btype\s+([A-Za-z_0-9]+)\s*=", t):
                self.defs.setdefault(m.group(1), rel)
            for m in re.finditer(r"\busing\s*=\s*([A-Za-z_0-9]+)", t):
                self.uses.setdefault(m.group(1), rel)
            for m in re.finditer(r"(?m)^\s*([A-Za-z_][A-Za-z_0-9]*)\s*=\s*\{", t):
                self.uses.setdefault(m.group(1), rel)
            for m in re.finditer(r"GetScriptedGui\(\s*'([^']+)'", t):
                self.sgui_calls.setdefault(m.group(1), rel)
            for m in re.finditer(r'(?m)^\s*name\s*=\s*"([^"]+)"', t):
                self.names.add(m.group(1))
            self.funcs |= functions(t)
        for f in walk(root, "data_binding", ".txt"):
            self.macros |= set(re.findall(r'definition\s*=\s*"([A-Za-z0-9_]+)', read(f)))
        for f in walk(root, "common/scripted_guis", ".txt"):
            self.sguis |= set(re.findall(r"(?m)^([A-Za-z_0-9]+)\s*=\s*\{", strip(read(f))))

    def script_keys(self, sub):
        keys = set()
        for f in walk(self.root, sub, ".txt"):
            keys |= set(re.findall(r"(?m)^([A-Za-z_0-9.]+)\s*=\s*\{", strip(read(f))))
        return keys


def main():
    patch, fork, agot, van = Mod(PATCH), Mod(FORK), Mod(AGOT), Mod(VANILLA)
    others = (fork, agot, van)
    bad = 0

    print("1. Brace balance")
    n = 0
    for f in list(walk(PATCH, "", (".gui", ".txt"))):
        raw = read(f)
        if raw.lstrip("\ufeff").startswith("# OCR AGOT shortcut copy"):
            continue
        t = strip(raw)
        t = re.sub(r'"[^"\n]*"', '""', t)
        if t.count("{") != t.count("}"):
            n += 1
            print(f"   UNBALANCED {os.path.relpath(f, PATCH)}: {t.count('{')} open, {t.count('}')} close")
    print(f"   {n} problem(s)")
    bad += n

    print("2. Unresolved references in the patch")
    n = 0
    builtin = set(van.uses) | set(agot.uses) | set(fork.uses)  # engine widgets and properties appear here
    for name, where in sorted(patch.uses.items()):
        if name in patch.defs or any(name in m.defs for m in others) or name in builtin:
            continue
        n += 1
        print(f"   template/type '{name}' used in {where} is not defined anywhere")
    for name, where in sorted(patch.sgui_calls.items()):
        if name in patch.sguis or any(name in m.sguis for m in others):
            continue
        n += 1
        print(f"   scripted GUI '{name}' called in {where} does not exist")
    for name, where in sorted(patch.added_uses.items()):  # lines gen_shortcut_windows.py adds to OCR Support's files
        if name not in patch.defs:
            n += 1
            print(f"   '{name}', added to the copy of {where}, is not defined in the patch")
    print(f"   {n} problem(s)")
    bad += n

    hooks = sorted(h for h in fork.uses if "agot" in h.lower())
    unfilled = [h for h in hooks if h not in patch.defs]
    print(f"3. OCR mod offers {len(hooks)} AGOT hooks; the patch fills {len(hooks) - len(unfilled)}. Not filled:")
    for h in unfilled:
        print(f"   {h}" + ("  (AGOT itself defines this)" if h in agot.defs else ""))

    print("4. Patch definitions nothing uses")
    for name, where in sorted(patch.defs.items()):
        if name not in fork.uses and name not in patch.uses and name not in agot.uses and name not in patch.added_uses:
            print(f"   {name}  ({where})")

    print("5. Data functions that may need a newer game than AGOT supports")
    known = agot.funcs | agot.macros | fork.macros | patch.macros | van.macros | functions(strip(old_ocr_gui()))
    for f in walk(AGOT, os.path.join("localization", "english"), ".yml"):
        known |= functions(read(f))
    n = 0
    for rel, t in sorted(patch.gui_text.items()):
        unknown = sorted(functions(t) - known)
        if unknown:
            n += len(unknown)
            print(f"   {rel}: {', '.join(unknown)}")
    print(f"   {n} problem(s)")
    bad += n

    print("6. Script references")
    n = 0
    events = set()
    for m in (patch, agot, van):
        events |= m.script_keys("events")
    effects = set()
    for m in (patch, fork, agot, van):
        effects |= m.script_keys("common/scripted_effects")
    for f in walk(PATCH, "events", ".txt"):
        t = strip(read(f))
        rel = os.path.relpath(f, PATCH)
        for ev in sorted(set(re.findall(r"trigger_event = (?:\{ id = )?([a-z_0-9]+\.[0-9]+)", t))):
            if ev not in events:
                n += 1
                print(f"   {rel}: event {ev} does not exist")
        for eff in sorted(set(re.findall(r"(?m)^\s*(agot_[a-z_0-9]+) = (?:yes|\{)", t))):
            if eff not in effects:
                n += 1
                print(f"   {rel}: scripted effect {eff} does not exist")
        for gui in sorted(set(re.findall(r'gui = "([^"]+)"', t))):
            if gui not in patch.names and gui not in agot.names and gui not in van.names and gui not in fork.names:
                n += 1
                print(f"   {rel}: event widget {gui} does not exist")
    print(f"   {n} problem(s)")
    bad += n

    print("\nRESULT:", "clean" if not bad else f"{bad} problem(s) to fix")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
