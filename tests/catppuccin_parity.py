"""Check that OmaOBS gives every OBS role the palette slot Catppuccin's own
OBS port gives it, using stock Omarchy Catppuccin as input.

Omarchy's Catppuccin palette is not byte-identical to Catppuccin Mocha
(its orange is not peach, for example), so this compares *slots*: where
Catppuccin uses surface0, OmaOBS must use Omarchy's lighter_background, and
so on. Roles whose Catppuccin color has no Omarchy counterpart are skipped.
Run: python3 tests/catppuccin_parity.py  (exit 1 on any mismatch)
"""
import re
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent / "lib"))
import omaobs  # noqa: E402

SLOT = {
    "base": "background", "mantle": "dark_background", "crust": "darker_background",
    "surface0": "lighter_background", "surface1": "selection", "surface2": "muted",
    "overlay0": "dark_foreground", "text": "foreground", "subtext1": "light_foreground",
    "blue": "accent", "green": "green", "peach": "orange", "red": "red",
    "yellow": "yellow", "teal": "cyan", "pink": "magenta",
}
# Roles where OmaOBS deliberately differs, with the reason.
ALLOWED = {
    "--palette_link": "Catppuccin uses rosewater, which Omarchy has no slot for",
}


def theme_vars(text):
    return dict(re.findall(r"(--[a-z_0-9]+):\s*([^;]+);", text))


def rules(text):
    """selector -> {property: value}, one entry per comma-separated selector."""
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    out = {}
    for selectors, body in re.findall(r"([^{}@]+)\{([^{}]*)\}", text):
        props = dict((k.strip(), v.strip()) for k, v in re.findall(r"([a-zA-Z-]+)\s*:\s*([^;]+);", body))
        if "background-color" in props and "background" not in props:
            props["background"] = props["background-color"]
        for sel in selectors.split(","):
            sel = " ".join(sel.split())
            if sel:
                out.setdefault(sel, {}).update(props)
    return out


def resolve(value, table, depth=0):
    value = value.strip()
    m = re.fullmatch(r"var\((--[a-z_0-9]+)\)", value)
    if m and depth < 10:
        return resolve(table.get(m.group(1), "?"), table, depth + 1)
    m = re.fullmatch(r"rgb\((\d+),\s*(\d+),\s*(\d+)\)", value)
    if m:
        return "#%02x%02x%02x" % tuple(map(int, m.groups()))
    return value.lower()


def main():
    palette = omaobs.palette_from_theme("catppuccin")
    ours = theme_vars(omaobs.render_ovt(palette))
    reference = theme_vars((here / "catppuccin-reference.obt").read_text(encoding="utf-8"))
    bad = 0
    checked = 0
    for role, value in reference.items():
        m = re.fullmatch(r"var\(--ctp_([a-z0-9]+)\)", value.strip())
        if not m or m.group(1) not in SLOT or role in ALLOWED:
            continue
        checked += 1
        want = palette[SLOT[m.group(1)]].lower()
        got = resolve(ours.get(role, "(missing)"), ours)
        if got != want:
            bad += 1
            print(f"FAIL {role}: Catppuccin uses {m.group(1)} ({SLOT[m.group(1)]} {want}), OmaOBS has {got}")
    # Style rules: meters, mixer badges, sliders. Same slot rule per property.
    ref_rules = rules((here / "catppuccin-reference.obt").read_text(encoding="utf-8"))
    our_rules = rules(omaobs.render_ovt(palette))
    for sel, props in ref_rules.items():
        if not any(k in sel for k in ("VolumeMeter", "mixer-category", "QSlider", "slider-tbar")):
            continue
        for prop, value in props.items():
            if prop.startswith("qproperty-foreground") and not prop.endswith("Disabled"):
                continue  # per-flavor tuned peaks, checked below
            m = re.fullmatch(r"var\(--ctp_([a-z0-9]+)\)", value)
            if not m or m.group(1) not in SLOT:
                continue
            checked += 1
            want = palette[SLOT[m.group(1)]].lower()
            got = resolve(our_rules.get(sel, {}).get(prop, "(missing)"), ours)
            if got != want:
                bad += 1
                print(f"FAIL {sel} {prop}: Catppuccin uses {m.group(1)} ({want}), OmaOBS has {got}")
    # Peak colors: Catppuccin tunes them per flavor (Mocha.ovt); OmaOBS derives
    # them by shifting lightness. Nominal and error must land within 3 per
    # channel of Mocha's. Warning is skipped: Omarchy's orange is not peach.
    meter = our_rules.get("VolumeMeter", {})
    for prop, mocha in (("qproperty-foregroundNominalColor", "#6fd266"),
                        ("qproperty-foregroundErrorColor", "#ec4675")):
        checked += 1
        got = resolve(meter.get(prop, "(missing)"), ours)
        close = got.startswith("#") and all(
            abs(int(got[i:i + 2], 16) - int(mocha[i:i + 2], 16)) <= 3 for i in (1, 3, 5))
        if not close:
            bad += 1
            print(f"FAIL VolumeMeter {prop}: Mocha tunes it to {mocha}, OmaOBS has {got}")
    # Exact colors, Mocha and Latte: wherever Omarchy's Catppuccin carries the
    # very color the port's flavor file gives a role, OmaOBS must use it.
    # Omarchy picks its own mantle and crust shades for Latte, and has no
    # lavender, sapphire, peach, overlay1, subtext0 or rosewater: those
    # roles follow Omarchy (the slot check above covers them).
    for flavor, slug in (("mocha", "catppuccin"), ("latte", "catppuccin-latte")):
        ctp = {k[6:]: resolve(v, {}) for k, v in theme_vars(
            (here / f"catppuccin-{flavor}.ovt").read_text(encoding="utf-8")).items() if k.startswith("--ctp_")}
        pal = omaobs.palette_from_theme(slug)
        mine = theme_vars(omaobs.render_ovt(pal))
        carried = {v.lower() for v in omaobs.read_colors_toml(omaobs.theme_dir(slug) / "colors.toml").values()
                   if isinstance(v, str) and v.startswith("#")}
        # surface1 is halfway between surface0 and surface2 in every flavor.
        carried.add(ctp.get("surface1", "").lower())
        for role, value in reference.items():
            m = re.fullmatch(r"var\(--ctp_([a-z0-9]+)\)", value.strip())
            if not m or role in ALLOWED or m.group(1) in ("mantle", "crust"):
                continue
            want = ctp.get(m.group(1), "").lower()
            if want not in carried:
                continue
            checked += 1
            got = resolve(mine.get(role, "(missing)"), mine)
            if got != want:
                bad += 1
                print(f"FAIL {flavor} {role}: the port's {m.group(1)} is {want}, OmaOBS has {got}")
    # Icons: light themes carry every Light-set rule of the port's Latte file,
    # dark themes none (they keep Yami's dark-theme icons, like the port).
    want_rules = set(re.findall(r"url\(theme:Light/[^)]+\)", (here / "catppuccin-latte.ovt").read_text(encoding="utf-8")))
    for slug, light in (("catppuccin-latte", True), ("catppuccin", False)):
        got_rules = set(re.findall(r"url\(theme:Light/[^)]+\)", omaobs.render_ovt(omaobs.palette_from_theme(slug))))
        checked += 1
        if (got_rules != want_rules) if light else bool(got_rules):
            bad += 1
            print(f"FAIL {slug}: Light icon rules {len(got_rules)}, the port's Latte has {len(want_rules)}")
    print(f"catppuccin parity: {checked - bad}/{checked} roles match")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
