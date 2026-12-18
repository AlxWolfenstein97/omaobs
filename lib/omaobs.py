#!/usr/bin/env python3
"""OmaOBS — Omarchy palettes → OBS Yami variants + Appearance-carousel mockups.

Discovers every theme with a colors.toml (no extra theme assets). Mockups are
illustrative OBS chrome matched to the Appearance tile aspect — not live captures.
"""

from __future__ import annotations

import argparse
import colorsys
import configparser
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from functools import lru_cache
from pathlib import Path
from typing import Any

import omakit
from omakit import (
    active_border_colors,
    paint_wallpaper,
    window_border,
    atomic_write,
    darken,
    ensure_extender_parent,
    hex_to_rgb,
    input_token as _input_token,
    lighten,
    mix,
    normalize_style_extender_menu_order,
    omarchy_path,
    parse_hex,
    pretty_name,
    preview_fresh as _preview_fresh,
    preview_meta_path as _preview_meta_path,
    preview_pool as _preview_pool,
    prewarm_picker_cache as _prewarm_picker_cache,
    read_colors_toml,
    remove_marked,
    rgb_to_hex,
    slugify,
    write_preview_meta as _write_preview_meta,
)


class _PilProxy:
    """Lazy PIL module stand-in — bare Image.foo works; clear needs no pillow."""

    __slots__ = ("_name", "_mod")

    def __init__(self, name: str):
        object.__setattr__(self, "_name", name)
        object.__setattr__(self, "_mod", None)

    def _load(self):
        mod = object.__getattribute__(self, "_mod")
        if mod is not None:
            return mod
        from PIL import Image as _Image, ImageDraw as _ImageDraw, ImageFont as _ImageFont

        mapping = {"Image": _Image, "ImageDraw": _ImageDraw, "ImageFont": _ImageFont}
        for key, value in mapping.items():
            object.__setattr__(globals()[key], "_mod", value)
        return object.__getattribute__(self, "_mod")

    def __getattr__(self, item: str):
        return getattr(self._load(), item)

    def __repr__(self) -> str:
        return f"<lazy PIL.{object.__getattribute__(self, '_name')}>"


Image = _PilProxy("Image")
ImageDraw = _PilProxy("ImageDraw")
ImageFont = _PilProxy("ImageFont")

PLUGIN_ID = "io.github.alxwolfenstein97.omaobs"
THEME_ID = "io.github.alxwolfenstein97.omaobs"
THEME_FILE = "Omarchy.ovt"
THEME_DISPLAY_NAME = "Omarchy"


def home() -> Path:
    return Path(os.environ.get("OMAOBS_HOME", Path.home())).expanduser()


def plugin_dir() -> Path:
    override = os.environ.get("OMAOBS_PLUGIN_DIR")
    if override:
        return Path(override).expanduser()
    return Path(__file__).resolve().parent.parent


def paths() -> dict[str, Path]:
    h = home()
    return {
        "user_themes": h / ".config/omarchy/themes",
        "stock_themes": omarchy_path() / "themes",
        "obs_themes": Path(
            os.environ.get("OMAOBS_OBS_THEMES", h / ".config/obs-studio/themes")
        ),
        "user_ini": Path(
            os.environ.get("OMAOBS_USER_INI", h / ".config/obs-studio/user.ini")
        ),
        "state": Path(os.environ.get("OMAOBS_STATE_DIR", h / ".local/state/omarchy/omaobs")),
        "cache": Path(os.environ.get("OMAOBS_CACHE_DIR", h / ".cache/omarchy/omaobs")),
        "menu": h / ".config/omarchy/extensions/omarchy-menu.jsonc",
        "hooks": h / ".config/omarchy/hooks/theme-set.d",
        "current_theme_name": h / ".local/state/omarchy/current/theme.name",
    }


def note(msg: str) -> None:
    print(f"omaobs: {msg}", file=sys.stderr)


def shift_lightness(color: str, amount: float) -> str:
    """Move HSL lightness by ``amount`` (0–1) without changing hue/saturation.

    Catppuccin's OBS theme tunes its volume-meter peaks the same way: dark
    flavors subtract 15% lightness and Latte adds 15%, so the meter keeps the
    palette hue but does not blow out against the track behind it.
    """
    r, g, b = (c / 255.0 for c in hex_to_rgb(color))
    hue, lightness, saturation = colorsys.rgb_to_hls(r, g, b)
    lightness = max(0.0, min(1.0, lightness + amount))
    r, g, b = colorsys.hls_to_rgb(hue, lightness, saturation)
    return rgb_to_hex((round(r * 255), round(g * 255), round(b * 255)))


def relative_luminance(color: str) -> float:
    r, g, b = [c / 255.0 for c in hex_to_rgb(color)]

    def channel(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)


def luma(color: str) -> float:
    """Chroma-compatible perceived brightness (0–255)."""
    r, g, b = hex_to_rgb(color)
    return 0.299 * r + 0.587 * g + 0.114 * b


def on_color(base: str, candidates: list[str]) -> str:
    """Pick the candidate with the largest luma gap from base (Chroma/GTK style)."""
    base_l = luma(base)
    return max(candidates, key=lambda c: abs(luma(c) - base_l))


def theme_dir(slug: str) -> Path | None:
    return omakit.theme_dir(slug, paths()["user_themes"], paths()["stock_themes"])


def list_theme_slugs() -> list[str]:
    return omakit.list_theme_slugs(paths()["user_themes"], paths()["stock_themes"])


def current_omarchy_slug() -> str | None:
    return omakit.current_omarchy_slug(paths()["current_theme_name"])


def current_omaobs_slug() -> str | None:
    current = paths()["state"] / "current"
    if current.is_file():
        return slugify(current.read_text(encoding="utf-8").strip())
    return None


def palette_from_theme(slug: str) -> dict[str, Any]:
    directory = theme_dir(slug)
    if directory is None:
        raise FileNotFoundError(f"theme not found or missing colors.toml: {slug}")

    raw = read_colors_toml(directory / "colors.toml")
    mode = (raw.get("mode") or "dark").strip().lower()
    dark = mode != "light"

    background = parse_hex(raw.get("background", ""), "#1e1e2e")
    dark_background = parse_hex(raw.get("dark_background", ""), darken(background, 0.15))
    darker_background = parse_hex(raw.get("darker_background", ""), darken(background, 0.35))
    lighter_background = parse_hex(raw.get("lighter_background", ""), lighten(background, 0.12))
    foreground = parse_hex(raw.get("foreground", ""), "#cdd6f4")
    dark_foreground = parse_hex(raw.get("dark_foreground", ""), "#6c7086")
    light_foreground = parse_hex(raw.get("light_foreground", ""), foreground)
    muted = parse_hex(raw.get("muted", ""), dark_foreground)
    selection = parse_hex(raw.get("selection", ""), lighter_background)
    accent = parse_hex(raw.get("accent", raw.get("blue", "")), "#89b4fa")
    red = parse_hex(raw.get("red", ""), "#f38ba8")
    green = parse_hex(raw.get("green", ""), "#a6e3a1")
    yellow = parse_hex(raw.get("yellow", ""), "#f9e2af")
    orange = parse_hex(raw.get("orange", ""), "#f6b6ab")
    blue = parse_hex(raw.get("blue", ""), accent)
    cyan = parse_hex(raw.get("cyan", ""), "#94e2d5")
    magenta = parse_hex(raw.get("magenta", ""), "#f5c2e7")

    if dark:
        # Yami expects grey7 (bg_window / menubar) darker than grey6 (bg_base /
        # docks). Omarchy's dark_background is the deeper surface — put it on
        # the chrome so the top bar doesn't float as a lighter stripe.
        grays = {
            "grey1": lighten(muted, 0.15),
            "grey2": muted,
            "grey3": selection,
            "grey4": mix(lighter_background, selection, 0.35),
            "grey5": lighter_background,
            "grey6": background,
            "grey7": dark_background,
            "gray8": darker_background,
        }
        text = foreground
        text_muted = dark_foreground
    else:
        # Catppuccin's port uses one surface ladder in every flavor: surface0
        # for buttons, inputs and borders, surface1 for hovers, surface2
        # beyond. In a light theme those step darker, toward the text.
        # Omarchy's light roles for them: selection is surface0, muted is
        # surface2, and surface1 sits halfway (exact for Catppuccin Latte).
        surface0 = parse_hex(raw.get("selection", ""), mix(background, foreground, 0.15))
        surface1 = mix(surface0, muted, 0.5)
        grays = {
            "grey1": muted,
            "grey2": muted,
            "grey3": surface1,
            "grey4": mix(surface0, surface1, 0.35),
            "grey5": surface0,
            "grey6": background,
            "grey7": dark_background,
            "gray8": darker_background,
        }
        text = foreground
        text_muted = dark_foreground

    # Keep focus/border primary close to the real accent; selection fills are
    # pulled slightly toward the surface so neon themes stop blowing out.
    primary = accent
    primary_light = lighten(accent, 0.12)
    primary_lighter = lighten(accent, 0.24)
    # Catppuccin's OBS port keeps primary_dark on the accent itself.
    primary_dark = accent
    primary_darker = darken(accent, 0.32)

    selected_bg = mix(accent, background, 0.22)
    hover_bg = mix(accent, background, 0.40)
    # Same rule as Chroma GTK/Qt: text on accent picks background or foreground
    # by contrast — dark themes usually get dark text on loud accents (qBittorrent).
    # Keep that ink even when the selected fill is softened toward the surface,
    # otherwise mid-luma accents flip back to light-on-neon and wash out.
    on_accent = on_color(accent, [background, foreground])
    on_selected = on_accent
    on_hover = on_accent
    on_red = on_color(
        darken(red, 0.35) if dark else mix(red, background, 0.55),
        [background, foreground],
    )

    # VolumeMeter parity with Catppuccin's OBS theme: the track uses the raw
    # palette tone, the peak shifts 15% away from it (down on dark flavors, up
    # on light ones), and disabled states fall back to Omarchy's neutral roles.
    meter_shift = -0.15 if dark else 0.15
    meter = {
        "nominal": green,
        "warning": orange,
        "error": red,
        "peak_nominal": shift_lightness(green, meter_shift),
        "peak_warning": shift_lightness(orange, meter_shift),
        "peak_error": shift_lightness(red, meter_shift),
        "nominal_off": lighter_background,
        "warning_off": dark_foreground,
        "error_off": light_foreground,
        "peak_nominal_off": selection,
        "peak_warning_off": muted,
        "peak_error_off": dark_foreground,
        "magnitude": lighter_background,
        "major_tick": foreground,
        "minor_tick": dark_foreground,
    }

    return {
        "slug": slugify(slug),
        "name": pretty_name(slug),
        "dark": dark,
        "background": background,
        "dark_background": dark_background,
        "darker_background": darker_background,
        "lighter_background": lighter_background,
        "foreground": foreground,
        "dark_foreground": dark_foreground,
        "light_foreground": light_foreground,
        "muted": muted,
        "selection": selection,
        "accent": accent,
        "red": red,
        "green": green,
        "yellow": yellow,
        "orange": orange,
        "blue": blue,
        "cyan": cyan,
        "magenta": magenta,
        "text": text,
        "text_light": light_foreground,
        "text_muted": text_muted,
        "text_disabled": text_muted,
        "text_inactive": light_foreground,
        "on_accent": on_accent,
        "on_selected": on_selected,
        "on_hover": on_hover,
        "on_red": on_red,
        "selected_bg": selected_bg,
        "hover_bg": hover_bg,
        "primary": primary,
        "primary_light": primary_light,
        "primary_lighter": primary_lighter,
        "primary_dark": primary_dark,
        "primary_darker": primary_darker,
        **grays,
        "meter": meter,
        "button_bg_red": darken(red, 0.35) if dark else mix(red, background, 0.55),
        "button_bg_red_hover": darken(red, 0.2) if dark else mix(red, background, 0.4),
        "button_bg_red_down": darken(red, 0.5) if dark else mix(red, background, 0.65),
    }


def css_rgb(color: str) -> str:
    r, g, b = hex_to_rgb(color)
    return f"rgb({r},{g},{b})"


def render_ovt(palette: dict[str, Any]) -> str:
    dark = "true" if palette["dark"] else "false"
    # Keep a stable OBS id so AutoReload can hot-swap the palette in place.
    display = f"Omarchy · {palette['name']}"
    ovt = f"""@OBSThemeMeta {{
    name: '{display}';
    id: '{THEME_ID}';
    extends: 'com.obsproject.Yami';
    author: 'OmaOBS';
    dark: '{dark}';
}}

@OBSThemeVars {{
    --grey1: {css_rgb(palette['grey1'])};
    --grey2: {css_rgb(palette['grey2'])};
    --grey3: {css_rgb(palette['grey3'])};
    --grey4: {css_rgb(palette['grey4'])};
    --grey5: {css_rgb(palette['grey5'])};
    --grey6: {css_rgb(palette['grey6'])};
    --grey7: {css_rgb(palette['grey7'])};
    --gray8: {css_rgb(palette['gray8'])};

    --primary: {css_rgb(palette['primary'])};
    --primary_light: {css_rgb(palette['primary_light'])};
    --primary_lighter: {css_rgb(palette['primary_lighter'])};
    --primary_dark: {css_rgb(palette['primary_dark'])};
    --primary_darker: {css_rgb(palette['primary_darker'])};

    --warning: {css_rgb(palette['orange'])};
    --danger: {css_rgb(palette['red'])};

    --bg_window: var(--grey7);
    --bg_base: var(--grey6);
    --bg_preview: var(--gray8);

    --text: {css_rgb(palette['text'])};
    --text_light: {css_rgb(palette['text_light'])};
    --text_muted: {css_rgb(palette['text_muted'])};
    --text_disabled: {css_rgb(palette['text_disabled'])};
    --text_inactive: {css_rgb(palette['text_inactive'])};
    --text_on_accent: {css_rgb(palette['on_accent'])};
    --text_on_selected: {css_rgb(palette['on_selected'])};
    --text_on_hover: var(--text);
    --text_on_red: {css_rgb(palette['on_red'])};

    --border_color: var(--grey5);

    --input_bg: var(--grey5);
    --input_bg_hover: var(--grey6);
    --input_bg_focus: var(--grey6);

    /* Softened vs raw accent — same idea as Chroma: keep accent readable */
    --list_item_bg_selected: {css_rgb(palette['selected_bg'])};
    --list_item_bg_hover: var(--grey5);

    --input_border: var(--grey5);
    --input_border_hover: var(--grey2);
    --input_border_focus: var(--primary);

    --button_bg: var(--grey5);
    --button_bg_hover: var(--grey3);
    --button_bg_down: var(--gray8);
    --button_bg_disabled: var(--grey6);

    --button_bg_red: {css_rgb(palette['button_bg_red'])};
    --button_bg_red_hover: {css_rgb(palette['button_bg_red_hover'])};
    --button_bg_red_down: {css_rgb(palette['button_bg_red_down'])};

    --button_border: var(--grey5);
    --button_border_hover: var(--grey3);
    --button_border_focus: var(--grey3);

    --tab_bg: var(--bg_window);
    --tab_bg_hover: var(--grey3);
    --tab_bg_down: var(--grey5);
    --tab_bg_disabled: var(--bg_window);
    --tab_border: var(--text_muted);
    --tab_border_hover: var(--text_muted);
    --tab_border_focus: var(--primary_light);
    --tab_border_selected: var(--primary);

    --separator_hover: var(--text_light);

    --scrollbar_bg: var(--gray8);
    --scrollbar_handle: var(--grey5);
    --scrollbar_hover: var(--grey3);
    --scrollbar_down: var(--grey2);
    --scrollbar_border: var(--grey3);

    --toolbutton_bg: var(--grey5);
    --toolbutton_bg_hover: var(--grey3);
    --toolbutton_bg_down: var(--gray8);

    --palette_window: var(--bg_window);
    --palette_windowText: var(--text);
    --palette_base: var(--bg_window);
    --palette_alternateBase: var(--gray8);
    --palette_brightText: var(--text_inactive);
    --palette_light: var(--grey5);
    --palette_mid: var(--bg_base);
    --palette_dark: var(--bg_window);
    --palette_shadow: var(--gray8);
    --palette_highlight: var(--grey3);
    --palette_highlightedText: var(--text);
    --palette_text: var(--text);
    --palette_text_active: var(--text);
    --palette_text_disabled: var(--text_disabled);
    --palette_text_inactive: var(--text_inactive);
    --palette_button: var(--button_bg);
    --palette_buttonText: var(--text);
    --palette_link: var(--primary);
    --palette_linkVisited: {css_rgb(palette['magenta'])};
}}

/* Yami hard-codes selection-color / selected item text to --text (light on
 * dark themes). Override like Chroma GTK: contrasting ink on accent fills. */
QWidget {{
    selection-background-color: {css_rgb(palette['selected_bg'])};
    selection-color: var(--text_on_selected);
}}

QDockWidget::title {{
    background-color: var(--bg_base);
}}

/* Menubar sits on bg_window; keep selected items on the softened accent +
 * contrasting ink (Yami defaults to raw --primary + --text). */
QMenuBar {{
    background-color: var(--bg_window);
    color: var(--text);
}}

QMenuBar::item {{
    background-color: transparent;
    color: var(--text);
}}

QMenuBar::item:selected,
QMenuBar::item:pressed {{
    background-color: var(--list_item_bg_selected);
    color: var(--text_on_selected);
}}

QStatusBar {{
    background-color: var(--bg_window);
    color: var(--text);
}}

QMenu::item:selected,
QMenu > QWidget:selected,
QListView::item:selected,
QListWidget::item:selected,
QTreeView::item:selected,
QTreeWidget::item:selected,
QComboBox QAbstractItemView::item:selected,
QComboBox QAbstractItemView::item:hover {{
    background-color: var(--list_item_bg_selected);
    color: var(--text_on_selected);
}}

QMenu::item:selected:hover,
QListView::item:selected:hover,
QListWidget::item:selected:hover,
QTreeView::item:selected:hover,
QTreeWidget::item:selected:hover {{
    background-color: var(--list_item_bg_hover);
    color: var(--text_on_hover);
}}

QMenu::item:hover,
QListView::item:hover,
QListWidget::item:hover,
QTreeView::item:hover,
QTreeWidget::item:hover {{
    background-color: var(--list_item_bg_hover);
    color: var(--text_on_hover);
}}

/* Yami hardcodes slider/T-bar fills to --blue2, so every theme without an
 * override kept OBS blue. Follow the theme accent instead. */
QSlider::sub-page:horizontal,
QSlider::add-page:vertical,
.slider-tbar::sub-page:horizontal {{
    background-color: var(--primary);
}}

/* Mixer category badges — Catppuccin's OBS variant remaps Yami's fixed
 * blue/purple/yellow badges onto the neutral surface ramp plus accent roles. */
VolumeControl .mixer-category {{
    background: var(--grey3);
    color: {css_rgb(palette['magenta'])};
}}

VolumeControl.volume-pinned .mixer-category {{
    background: var(--grey2);
    color: var(--text);
}}

VolumeControl.volume-hidden .mixer-category {{
    background: var(--grey5);
    color: {css_rgb(palette['magenta'])};
}}

VolumeControl.volume-unassigned .mixer-category {{
    background: var(--grey5);
    color: {css_rgb(palette['yellow'])};
}}

VolumeControl.volume-inactive .mixer-category {{
    background: var(--grey5);
    color: var(--text_muted);
}}

VolumeControl.volume-preview .mixer-category {{
    background: var(--grey5);
    color: {css_rgb(palette['green'])};
}}

/* Checked buttons sit on the raw accent; Yami keeps --text on them, which
 * clashes on light accents. Use the contrast ink like Catppuccin's variant. */
QPushButton:checked,
QPushButton:checked:hover,
QPushButton:checked:focus {{
    color: var(--text_on_accent);
}}

.button-primary,
.button-primary:hover,
.button-primary:focus {{
    color: var(--text_on_accent);
}}

#streamButton:!hover:!pressed.state-active,
#recordButton:!hover:!pressed.state-active,
#pauseRecordButton:!hover:!pressed.state-active,
#replayBufferButton:!hover:!pressed.state-active,
#virtualCamButton:!hover:!pressed.state-active,
#modeSwitch:!hover:!pressed.state-active,
#broadcastButton:!hover:!pressed.state-active {{
    background: var(--button_bg_red);
    border-color: var(--button_bg_red);
    color: var(--text_on_red);
}}

#streamButton:hover:!pressed.state-active,
#recordButton:hover:!pressed.state-active,
#pauseRecordButton:hover:!pressed.state-active,
#replayBufferButton:hover:!pressed.state-active,
#virtualCamButton:hover:!pressed.state-active,
#modeSwitch:hover:!pressed.state-active,
#broadcastButton:hover:!pressed.state-active {{
    background: var(--button_bg_red_hover);
    color: var(--text_on_red);
}}

.list-grid SceneTree::item:selected,
.list-grid SceneTree::item:checked,
.list-grid SceneTree::item:selected:hover {{
    background-color: var(--list_item_bg_selected);
    color: var(--text_on_selected);
}}

.list-grid SceneTree::item:hover {{
    background-color: var(--list_item_bg_hover);
    color: var(--text_on_hover);
}}

OBSQTDisplay {{
    qproperty-displayBackgroundColor: var(--bg_preview);
}}

VolumeMeter {{
    qproperty-backgroundNominalColor: {css_rgb(palette['meter']['nominal'])};
    qproperty-backgroundWarningColor: {css_rgb(palette['meter']['warning'])};
    qproperty-backgroundErrorColor: {css_rgb(palette['meter']['error'])};

    qproperty-foregroundNominalColor: {css_rgb(palette['meter']['peak_nominal'])};
    qproperty-foregroundWarningColor: {css_rgb(palette['meter']['peak_warning'])};
    qproperty-foregroundErrorColor: {css_rgb(palette['meter']['peak_error'])};

    qproperty-backgroundNominalColorDisabled: {css_rgb(palette['meter']['nominal_off'])};
    qproperty-backgroundWarningColorDisabled: {css_rgb(palette['meter']['warning_off'])};
    qproperty-backgroundErrorColorDisabled: {css_rgb(palette['meter']['error_off'])};
    qproperty-foregroundNominalColorDisabled: {css_rgb(palette['meter']['peak_nominal_off'])};
    qproperty-foregroundWarningColorDisabled: {css_rgb(palette['meter']['peak_warning_off'])};
    qproperty-foregroundErrorColorDisabled: {css_rgb(palette['meter']['peak_error_off'])};

    qproperty-magnitudeColor: {css_rgb(palette['meter']['magnitude'])};
    qproperty-majorTickColor: {css_rgb(palette['meter']['major_tick'])};
    qproperty-minorTickColor: {css_rgb(palette['meter']['minor_tick'])};
}}
"""
    if not palette["dark"]:
        # OBS's own icons are drawn for dark themes; light ones get its
        # dark-on-light set, rule for rule as Catppuccin's port does for Latte.
        ovt += "\n" + (Path(__file__).resolve().parent / "light-icons.css").read_text(encoding="utf-8")
    return ovt


def contextlib_suppress(*exceptions):
    class _Suppress:
        def __enter__(self):
            return None

        def __exit__(self, exc_type, exc, tb):
            return exc_type is not None and issubclass(exc_type, exceptions)

    return _Suppress()


def write_ovt(slug: str) -> Path:
    palette = palette_from_theme(slug)
    target = paths()["obs_themes"] / THEME_FILE
    atomic_write(target, render_ovt(palette))
    # Nudge mtime even when content is unchanged so OBS AutoReload fires.
    os.utime(target, None)
    return target


def load_user_ini(path: Path) -> configparser.ConfigParser:
    # OBS stores Qt binary blobs (geometry, docks) that contain '%'; disable
    # interpolation so ConfigParser does not treat them as format strings.
    parser = configparser.ConfigParser(interpolation=None)
    parser.optionxform = str  # type: ignore[attr-defined]
    if path.is_file():
        parser.read(path, encoding="utf-8")
    return parser


def ensure_obs_theme_selected() -> bool:
    """Write Appearance Theme + AutoReload. Returns True if Theme key changed."""
    ini_path = paths()["user_ini"]
    parser = load_user_ini(ini_path)
    if "Appearance" not in parser:
        parser["Appearance"] = {}

    appearance = parser["Appearance"]
    previous = appearance.get("Theme", "")
    # Written only when something changes: OBS keeps user.ini in memory while
    # it runs and writes it back on exit, so every needless rewrite is one
    # more chance to cross it.
    if (previous == THEME_ID and appearance.get("AutoReload") == "true"
            and "FontScale" in appearance and "Density" in appearance):
        return False
    appearance["Theme"] = THEME_ID
    appearance["AutoReload"] = "true"

    # Preserve FontScale / Density defaults OBS expects.
    appearance.setdefault("FontScale", "10")
    appearance.setdefault("Density", "1")

    buf = tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", delete=False, dir=ini_path.parent, prefix=".user.ini."
    )
    try:
        with buf:
            parser.write(buf, space_around_delimiters=False)
            buf.flush()
            os.fsync(buf.fileno())
        os.replace(buf.name, ini_path)
    finally:
        with contextlib_suppress(FileNotFoundError):
            os.unlink(buf.name)

    return previous != THEME_ID


def obs_present() -> bool:
    """OBS is installed, or has a config folder of its own already."""
    return shutil.which("obs") is not None or paths()["user_ini"].parent.is_dir()


def obs_running() -> bool:
    try:
        result = subprocess.run(
            ["pgrep", "-x", "obs"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        return result.returncode == 0
    except FileNotFoundError:
        return False


def notify(title: str, body: str) -> None:
    for cmd in (
        ["omarchy-shell", "notifications", "send", title, body],
        ["notify-send", title, body],
    ):
        try:
            subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
            return
        except FileNotFoundError:
            continue


def set_theme(slug: str, *, quiet: bool = False) -> int:
    slug = slugify(slug)
    if theme_dir(slug) is None:
        note(f"theme not found: {slug}")
        return 1

    if not obs_present():
        # No OBS: nothing of OBS's is written. Install OBS and the next theme
        # switch or login themes it.
        if not quiet:
            note("OBS isn't installed (omarchy pkg add obs-studio); nothing to theme yet")
        return 3
    ovt = write_ovt(slug)
    theme_changed = ensure_obs_theme_selected()

    state = paths()["state"]
    state.mkdir(parents=True, exist_ok=True)
    atomic_write(state / "current", slug + "\n")

    if not quiet:
        note(f"wrote {ovt}")
        note(f"OBS theme id {THEME_ID} ← {pretty_name(slug)}")

    if obs_running():
        if theme_changed:
            notify(
                "OmaOBS",
                f"Applied {pretty_name(slug)}. Restart OBS once to load the Omarchy theme.",
            )
            if not quiet:
                note("OBS is running — restart it once so it picks up the Omarchy theme")
        else:
            # AutoReload watches the ovt; rewrite + utime already happened.
            if not quiet:
                note("OBS should hot-reload via Appearance.AutoReload")
    return 0


@lru_cache(maxsize=None)
def try_font(size: int) -> ImageFont.ImageFont:
    candidates = [
        "/usr/share/fonts/TTF/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/noto/NotoSans-Regular.ttf",
        "/usr/share/fonts/TTF/LiberationSans-Regular.ttf",
    ]
    for path in candidates:
        if Path(path).is_file():
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def draw_round_rect(
    draw: ImageDraw.ImageDraw,
    box: tuple[int, int, int, int],
    fill: str,
    radius: int = 8,
    outline: str | None = None,
    width: int = 1,
) -> None:
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


# omarchy-menu-images thumbnails every source to 1536×864 (16:9) with
# smartcrop BEFORE the Appearance carousel shows it in a 768×475 tile. Matching
# omarchy-menu-images serves 1536×864 then crops to a 768×475 tile
# (PreserveAspectCrop — shaves the sides). Keep the OBS chrome inside ~8%.
MOCKUP_SIZE = (1536, 864)
SAFE_X = 120
SAFE_Y = 48
# Bump when render_mockup chrome changes so cached tiles re-draw.
MOCKUP_LAYOUT_VERSION = "8"

_WALLPAPER_SUFFIXES = (".png", ".jpg", ".jpeg", ".webp")
# OBS draws the selected source's frame in its own fixed red; themes don't
# change it, so the mockup doesn't either.
_OBS_SELECTION_RED = (255, 48, 48)


def _first_wallpaper(slug: str) -> Path | None:
    """The theme's first still wallpaper, the one Omarchy shows first."""
    directory = theme_dir(slug)
    folder = (directory / "backgrounds") if directory else None
    if not folder or not folder.is_dir():
        return None
    for path in sorted(folder.iterdir()):
        if path.suffix.lower() in _WALLPAPER_SUFFIXES and path.is_file():
            return path
    return None


def _preview_fingerprint(slug: str) -> str:
    directory = theme_dir(slug)
    colors = (directory / "colors.toml") if directory else None
    wall = _first_wallpaper(slug)
    return (
        f"layout:{MOCKUP_LAYOUT_VERSION}|colors:{_input_token(colors)}"
        f"|wall:{wall.name if wall else ''}:{_input_token(wall) if wall else ''}"
        f"|scenes:{hashlib.sha256(json.dumps(read_obs_scenes()).encode()).hexdigest()[:16]}"
    )


# ---------------------------------------------------------------- your scenes
# The Scenes and Sources docks show your current scene collection: its scenes
# in order, the current one selected, and that scene's sources, top first.
# Repo pictures use the sample (OMAOBS_SAMPLE_SCENES=1), so nobody's own scene
# names end up published.
SAMPLE_SCENES = {
    "scenes": ["Desktop", "Game", "Be right back"], "current": 0,
    "sources": ["Display Capture", "Webcam", "Overlay"], "selected": 0,
}


def read_obs_scenes(config: Path | None = None) -> dict[str, Any]:
    if os.environ.get("OMAOBS_SAMPLE_SCENES") == "1":
        return SAMPLE_SCENES
    base = config or Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "obs-studio"
    name = "Untitled.json"
    try:
        for line in (base / "user.ini").read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("SceneCollectionFile="):
                name = line.split("=", 1)[1].strip() or name
                if not name.endswith(".json"):
                    name += ".json"
                break
    except OSError:
        pass
    try:
        data = json.loads((base / "basic" / "scenes" / Path(name).name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return SAMPLE_SCENES
    scene_sources = {
        src.get("name"): src for src in data.get("sources", [])
        if isinstance(src, dict) and src.get("id") == "scene"
    }
    order = [x.get("name") for x in data.get("scene_order", []) if isinstance(x, dict)]
    scenes = [n for n in order if isinstance(n, str) and n] or [n for n in scene_sources if n]
    if not scenes:
        return SAMPLE_SCENES
    current_name = data.get("current_scene")
    current = scenes.index(current_name) if current_name in scenes else 0
    items = (scene_sources.get(scenes[current], {}).get("settings") or {}).get("items") or []
    items = [i for i in reversed(items) if isinstance(i, dict) and i.get("name")]
    selected = next((n for n, i in enumerate(items) if i.get("selected")), -1)
    return {
        "scenes": scenes, "current": current,
        "sources": [str(i["name"]) for i in items], "selected": selected,
    }


@lru_cache(maxsize=None)
def _ui_font(size: int, medium: bool = False) -> ImageFont.ImageFont:
    names = ["NotoSans-Medium.ttf", "NotoSans-Regular.ttf"] if medium else ["NotoSans-Regular.ttf"]
    for name in names:
        path = Path("/usr/share/fonts/noto") / name
        if path.is_file():
            try:
                return ImageFont.truetype(str(path), size=size)
            except OSError:
                pass
    return try_font(size)


def _cover(image: Image.Image, box_w: int, box_h: int) -> Image.Image:
    image = image.convert("RGB")
    scale = max(box_w / image.width, box_h / image.height)
    resized = image.resize(
        (max(1, int(image.width * scale + 0.5)), max(1, int(image.height * scale + 0.5))),
        Image.Resampling.LANCZOS,
    )
    left = (resized.width - box_w) // 2
    top = (resized.height - box_h) // 2
    return resized.crop((left, top, left + box_w, top + box_h))


def render_mockup(
    palette: dict[str, Any],
    dest: Path,
    size: tuple[int, int] = MOCKUP_SIZE,
    wallpaper: Path | None = None,
    border: list[tuple[int, int, int]] | None = None,
) -> Path:
    """OBS Studio mid-stream, wearing the theme through OmaOBS.

    Dock layout follows current OBS: Scenes and Sources on the left, the
    preview in the middle, mixer, transitions and controls along the bottom.
    The preview holds a display capture of the theme's own first wallpaper,
    so the picker's side stripes show the theme itself. Every UI color comes
    from the same roles the generated .ovt theme uses. Not a live capture.
    """
    w, h = size
    rgb = lambda key: hex_to_rgb(palette[key])  # noqa: E731
    img = Image.new("RGB", size, rgb("gray8"))
    # On the theme's own desktop, like Omarchy's theme previews: wallpaper
    # behind, the window framed by the theme's active border.
    paint_wallpaper(img, wallpaper, rgb("gray8"))
    draw = ImageDraw.Draw(img)

    f_menu = _ui_font(17)
    f_head = _ui_font(21, medium=True)
    f_body = _ui_font(19)
    f_btn = _ui_font(19, medium=True)

    # The expanded picker card is slanted and cropped: anything left of
    # x≈121 or right of x≈1415 is cut at one corner.
    x0, y0, x1, y1 = 120, 24, w - 120, h - 24
    draw.rectangle((x0, y0, x1, y1), fill=rgb("grey7"))
    window_border(img, (x0, y0, x1, y1), border or [rgb("accent")])

    # Menu bar
    menu_h = 34
    # Text stays out of the middle band (about 604-932 of 1536) that the
    # picker's side stripes show; only the preview, meters and panels cross it.
    draw.text(
        (x0 + 14, y0 + 6),
        "  ".join(("File", "Edit", "View", "Docks", "Profile", "Scene Collection", "Tools", "Help")),
        font=f_menu,
        fill=rgb("text"),
    )

    status_h = 32
    dock_h = 236
    body_top = y0 + menu_h
    body_bottom = y1 - status_h - dock_h
    left_w = 300

    def dock(box: tuple[int, int, int, int], title: str) -> None:
        draw.rectangle(box, fill=rgb("grey6"))
        draw.text((box[0] + 12, box[1] + 8), title, font=f_head, fill=rgb("text"))

    def rows(box: tuple[int, int, int, int], items: list[str], selected: int) -> None:
        y = box[1] + 44
        fit = max(1, (box[3] - y) // 38)
        if len(items) > fit:
            items = items[: fit - 1] + [f"+{len(items) - fit + 1} more"]
            selected = selected if selected < fit - 1 else -1
        for index, label in enumerate(items):
            room = box[2] - box[0] - 40
            if draw.textlength(label, font=f_body) > room:
                while label and draw.textlength(label + "…", font=f_body) > room:
                    label = label[:-1]
                label += "…"
            row = (box[0] + 8, y, box[2] - 8, y + 34)
            if index == selected:
                draw.rectangle(row, fill=rgb("selected_bg"))
                ink = rgb("on_selected")
            else:
                ink = rgb("text")
            draw.text((row[0] + 12, y + 5), label, font=f_body, fill=ink)
            y += 38

    mid_y = body_top + (body_bottom - body_top) // 2
    scenes = (x0 + 6, body_top + 4, x0 + 6 + left_w, mid_y - 3)
    sources = (x0 + 6, mid_y + 3, x0 + 6 + left_w, body_bottom - 4)
    yours = read_obs_scenes()
    dock(scenes, "Scenes")
    rows(scenes, list(yours["scenes"]), yours["current"])
    dock(sources, "Sources")
    rows(sources, list(yours["sources"]), yours["selected"])

    # Preview: a 16:9 canvas centered in what's left, holding the wallpaper.
    area = (scenes[2] + 8, body_top + 4, x1 - 6, body_bottom - 4)
    draw.rectangle(area, fill=rgb("darker_background"))
    avail_w, avail_h = area[2] - area[0] - 24, area[3] - area[1] - 24
    canvas_w = min(avail_w, int(avail_h * 16 / 9))
    canvas_h = int(canvas_w * 9 / 16)
    cx0 = area[0] + (area[2] - area[0] - canvas_w) // 2
    cy0 = area[1] + (area[3] - area[1] - canvas_h) // 2
    picture = None
    if wallpaper is not None:
        try:
            with Image.open(wallpaper) as source:
                source.draft("RGB", (canvas_w * 2, canvas_h * 2))
                picture = _cover(source, canvas_w, canvas_h)
        except (OSError, ValueError):
            picture = None
    if picture is None:
        draw.rectangle((cx0, cy0, cx0 + canvas_w, cy0 + canvas_h), fill=rgb("background"))
    else:
        img.paste(picture, (cx0, cy0))
    # Selected source frame with its corner and edge handles.
    red = _OBS_SELECTION_RED
    draw.rectangle((cx0, cy0, cx0 + canvas_w - 1, cy0 + canvas_h - 1), outline=red, width=2)
    for hx in (cx0, cx0 + canvas_w // 2, cx0 + canvas_w - 1):
        for hy in (cy0, cy0 + canvas_h // 2, cy0 + canvas_h - 1):
            if hx == cx0 + canvas_w // 2 and hy == cy0 + canvas_h // 2:
                continue
            draw.rectangle((hx - 5, hy - 5, hx + 5, hy + 5), fill=red)

    # Bottom docks
    dock_top = body_bottom + 4
    dock_bottom = y1 - status_h - 4
    span = x1 - x0 - 12
    mixer = (x0 + 6, dock_top, 952, dock_bottom)
    transitions = (mixer[2] + 6, dock_top, mixer[2] + 6 + int(span * 0.17), dock_bottom)
    controls = (transitions[2] + 6, dock_top, x1 - 6, dock_bottom)
    dock(mixer, "Audio Mixer")
    dock(transitions, "Scene Transitions")
    dock(controls, "Controls")

    meter = palette["meter"]
    track_w = mixer[2] - mixer[0] - 40
    for index, (label, db, level) in enumerate(
        (("Desktop Audio", "-9.4 dB", 0.74), ("Mic/Aux", "-21.0 dB", 0.46))
    ):
        top = mixer[1] + 48 + index * 84
        draw.text((mixer[0] + 20, top), label, font=f_body, fill=rgb("text"))
        lw = draw.textlength(label, font=f_body)
        draw.text((mixer[0] + 20 + lw + 18, top), db, font=f_body, fill=rgb("text_muted"))
        bar_y = top + 34
        left = mixer[0] + 20
        # Track in the meter's background colors, the live level over it.
        for start, end, role in ((0.0, 0.6, "nominal"), (0.6, 0.85, "warning"), (0.85, 1.0, "error")):
            seg = (left + int(track_w * start), bar_y, left + int(track_w * end) - 2, bar_y + 14)
            draw.rectangle(seg, fill=hex_to_rgb(meter[role]))
            lit_end = min(end, level)
            if lit_end > start:
                draw.rectangle(
                    (seg[0], bar_y, left + int(track_w * lit_end) - 2, bar_y + 14),
                    fill=hex_to_rgb(meter["peak_" + role]),
                )
        draw.line((left, bar_y + 22, left + track_w, bar_y + 22), fill=rgb("grey4"), width=4)
        knob = left + int(track_w * (0.82 if index == 0 else 0.64))
        draw.ellipse((knob - 9, bar_y + 13, knob + 9, bar_y + 31), fill=rgb("primary"))

    draw_round_rect(
        draw,
        (transitions[0] + 12, transitions[1] + 48, transitions[2] - 12, transitions[1] + 84),
        palette["grey5"],
        radius=5,
    )
    draw.text((transitions[0] + 24, transitions[1] + 54), "Fade", font=f_body, fill=rgb("text"))
    draw.text((transitions[0] + 12, transitions[1] + 98), "Duration  300 ms", font=f_body, fill=rgb("text_muted"))

    buttons = [
        ("Stop Streaming", palette["button_bg_red"], palette["on_red"]),
        ("Start Recording", palette["grey5"], palette["text"]),
        ("Studio Mode", palette["grey5"], palette["text"]),
        ("Settings", palette["grey5"], palette["text"]),
    ]
    by = controls[1] + 44
    for label, fill, ink in buttons:
        box = (controls[0] + 12, by, controls[2] - 12, by + 36)
        draw_round_rect(draw, box, fill, radius=6)
        tw = draw.textlength(label, font=f_btn)
        draw.text((int((box[0] + box[2] - tw) / 2), by + 6), label, font=f_btn, fill=hex_to_rgb(ink))
        by += 44

    # Status bar
    sy = y1 - status_h
    draw.rectangle((x0, sy, x1, y1), fill=rgb("grey7"))
    status = "LIVE 00:42:17    CPU 2.1%    60.00 / 60.00 FPS"
    sw = draw.textlength(status, font=f_body)
    sx = max(950, int(x1 - 16 - sw))
    draw.ellipse((sx - 20, sy + 11, sx - 10, sy + 21), fill=rgb("red"))
    draw.text((sx, sy + 4), status, font=f_body, fill=rgb("text_muted"))

    dest.parent.mkdir(parents=True, exist_ok=True)
    img.save(dest, format="PNG", compress_level=3)
    return dest


def preview_path(slug: str) -> Path:
    return paths()["cache"] / "previews" / f"{slugify(slug)}.png"


def generate_preview(slug: str, *, force: bool = False) -> Path:
    dest = preview_path(slug)
    fp = _preview_fingerprint(slug)
    if not force and _preview_fresh(dest, fp):
        return dest
    palette = palette_from_theme(slug)
    render_mockup(
        palette, dest,
        wallpaper=_first_wallpaper(slug),
        border=active_border_colors(theme_dir(slug)),
    )
    _write_preview_meta(dest, fp)
    return dest


def _preload_render() -> None:
    """Import Pillow before forking so every worker inherits it."""
    Image._load()


def generate_all_previews() -> list[Path]:
    out: list[Path] = []
    preview_root = paths()["cache"] / "previews"
    preview_root.mkdir(parents=True, exist_ok=True)
    wanted = sorted(set(list_theme_slugs()))
    wanted_set = set(wanted)
    for existing in preview_root.glob("*.png"):
        if existing.stem not in wanted_set:
            existing.unlink(missing_ok=True)
            _preview_meta_path(existing).unlink(missing_ok=True)
    dirty = [
        slug
        for slug in wanted
        if not _preview_fresh(preview_path(slug), _preview_fingerprint(slug))
    ]
    if not dirty:
        return out
    _preload_render()
    # Respect CPU affinity (containers, taskset); fall back on older Pythons.
    cpus = getattr(os, "process_cpu_count", os.cpu_count)() or 2
    workers = max(1, min(len(dirty), cpus))
    from concurrent.futures import as_completed  # only when rendering
    with _preview_pool(workers) as pool:
        futures = {
            pool.submit(generate_preview, slug, force=True): slug for slug in dirty
        }
        for fut in as_completed(futures):
            slug = futures[fut]
            try:
                out.append(fut.result())
            except Exception as error:  # noqa: BLE001
                note(f"preview {slug}: {error}")
    return out


def cmd_list(_: argparse.Namespace) -> int:
    for slug in list_theme_slugs():
        print(slug)
    return 0


def cmd_current(_: argparse.Namespace) -> int:
    slug = current_omaobs_slug()
    if not slug:
        return 1
    print(slug)
    return 0


def cmd_generate(args: argparse.Namespace) -> int:
    targets = [slugify(args.theme)] if args.theme else list_theme_slugs()
    if args.theme and theme_dir(args.theme) is None:
        note(f"theme not found: {args.theme}")
        return 1
    if not targets:
        note("no themes with colors.toml found")
        return 1
    # Only the selected/current palette is written into the live Omarchy.ovt;
    # generating "all" still only prepares previews unless --theme is given,
    # or sync writes the active desktop theme.
    if args.theme:
        write_ovt(args.theme)
        print(paths()["obs_themes"] / THEME_FILE)
        return 0
    for slug in targets:
        generate_preview(slug)
    print(len(targets))
    return 0


def cmd_preview(args: argparse.Namespace) -> int:
    if args.theme:
        if theme_dir(args.theme) is None:
            note(f"theme not found: {args.theme}")
            return 1
        path = generate_preview(args.theme)
        _prewarm_picker_cache(path.parent)
        print(path)
        return 0
    paths_written = generate_all_previews()
    _prewarm_picker_cache(paths()["cache"] / "previews")
    print(len(paths_written))
    return 0


def cmd_set(args: argparse.Namespace) -> int:
    rc = set_theme(args.theme, quiet=args.quiet)
    if rc == 0:
        pinned = omakit.record_pick(paths()["state"], slugify(args.theme), current_omarchy_slug())
        if not args.quiet:
            note(f"pinned to {slugify(args.theme)}; `omaobs follow` follows the desktop again"
                 if pinned else "following the desktop theme")
    return rc


def cmd_sync(args: argparse.Namespace) -> int:
    slug = omakit.sync_slug(paths()["state"], current_omarchy_slug(), lambda s: theme_dir(s) is not None)
    if not slug:
        note("no current Omarchy theme")
        return 1
    return set_theme(slug, quiet=args.quiet)


def cmd_follow(args: argparse.Namespace) -> int:
    omakit.clear_pin(paths()["state"])
    if not args.quiet:
        note("following the desktop theme")
    return cmd_sync(args)


def cmd_switcher(_: argparse.Namespace) -> int:
    """Build mockups and open omarchy-menu-images, printing the chosen slug."""
    generate_all_previews()
    preview_dir = paths()["cache"] / "previews"
    current = current_omaobs_slug() or current_omarchy_slug()
    selected = ""
    if current and (preview_dir / f"{current}.png").is_file():
        selected = str(preview_dir / f"{current}.png")

    cmd = [
        "omarchy-menu-images",
        # Our tiles are already 1536×864. Let the picker draw them immediately
        # and warm omarchy-menu-images' JPEG cache in the background instead of
        # blocking the open on a thumbnail pass.
        "--lazy-thumbnails",
        "--print-name",
        "--show-labels",
        "--filterable",
    ]
    if selected:
        cmd.extend(["--selected", selected])
    cmd.append(str(preview_dir))

    try:
        result = subprocess.run(cmd, check=False, capture_output=True, text=True)
    except FileNotFoundError:
        note("omarchy-menu-images not found")
        return 1

    choice = (result.stdout or "").strip()
    if result.returncode != 0 and not choice:
        return result.returncode or 1
    if choice:
        print(choice)
    return 0


MENU_START = "  // omaobs:start"
MENU_END = "  // omaobs:end"


def strip_jsonc(content: str) -> str:
    out: list[str] = []
    index = 0
    in_string = False
    escape = False
    while index < len(content):
        character = content[index]
        if in_string:
            out.append(character)
            if escape:
                escape = False
            elif character == "\\":
                escape = True
            elif character == '"':
                in_string = False
            index += 1
        elif character == '"':
            in_string = True
            out.append(character)
            index += 1
        elif content.startswith("//", index):
            index = content.find("\n", index)
            if index < 0:
                break
        elif content.startswith("/*", index):
            finish = content.find("*/", index + 2)
            index = len(content) if finish < 0 else finish + 2
        else:
            out.append(character)
            index += 1
    return re.sub(r",(\s*[}\]])", r"\1", "".join(out))


def menu_action() -> str:
    switcher = plugin_dir() / "bin" / "omaobs-switcher"
    setter = plugin_dir() / "bin" / "omaobs-set"
    return (
        f'theme="$({switcher})"; '
        f'[[ -n $theme ]] && {setter} "$theme"'
    )


def install_menu_entry() -> None:
    path = paths()["menu"]
    content = path.read_text(encoding="utf-8") if path.is_file() else "{\n}\n"
    content = remove_marked(content, MENU_START, MENU_END)
    entries = [
        (
            "appearance.extenders.obs",
            {
                "icon": "󰕧",
                "label": "OBS Studio",
                "aliases": ["obs", "obs studio", "streaming", "recording"],
                "description": "Give OBS Studio the colors of any Omarchy theme",
                "action": menu_action(),
            },
        )
    ]
    brace = content.find("{")
    if brace < 0:
        raise RuntimeError(f"menu config has no root object: {path}")
    body = [MENU_START]
    import json

    for key, value in entries:
        body.append(f"  {json.dumps(key)}: {json.dumps(value, ensure_ascii=False)},")
    body.append(MENU_END)
    insertion = "\n".join(body) + "\n"
    updated = content[: brace + 1] + "\n" + insertion + content[brace + 1 :]
    atomic_write(path, ensure_extender_parent(updated))


    normalize_style_extender_menu_order(path)


def uninstall_menu_entry() -> None:
    omakit.uninstall_menu_entry(paths()["menu"], MENU_START, MENU_END)


def cmd_install_menu(_: argparse.Namespace) -> int:
    install_menu_entry()
    note(f"menu entry → {paths()['menu']}")
    return 0


def cmd_uninstall_menu(_: argparse.Namespace) -> int:
    uninstall_menu_entry()
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="omaobs", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("list", help="List Omarchy theme slugs with colors.toml").set_defaults(func=cmd_list)
    sub.add_parser("current", help="Print the last applied OmaOBS theme slug").set_defaults(func=cmd_current)

    generate = sub.add_parser("generate", help="Write Omarchy.ovt for a theme, or warm all previews")
    generate.add_argument("theme", nargs="?", help="Theme slug or display name")
    generate.set_defaults(func=cmd_generate)

    preview = sub.add_parser("preview", help="Render mockup PNG(s)")
    preview.add_argument("theme", nargs="?", help="Theme slug; omit for all")
    preview.set_defaults(func=cmd_preview)

    set_cmd = sub.add_parser("set", help="Generate and apply a theme to OBS")
    set_cmd.add_argument("theme", help="Theme slug or display name")
    set_cmd.add_argument("--quiet", action="store_true")
    set_cmd.set_defaults(func=cmd_set)

    sync = sub.add_parser("sync", help="Apply the pinned theme, or the desktop theme when nothing is pinned")
    sync.add_argument("--quiet", action="store_true")
    sync.set_defaults(func=cmd_sync)
    follow = sub.add_parser("follow", help="Stop pinning a theme and follow the desktop again")
    follow.add_argument("--quiet", action="store_true")
    follow.set_defaults(func=cmd_follow)

    sub.add_parser("switcher", help="Open the mockup picker and print the selected slug").set_defaults(
        func=cmd_switcher
    )
    sub.add_parser("install-menu", help="Add Appearance > Extenders > OBS Studio to the Omarchy menu").set_defaults(
        func=cmd_install_menu
    )
    sub.add_parser("uninstall-menu", help="Remove the Appearance > Extenders > OBS Studio menu entry").set_defaults(
        func=cmd_uninstall_menu
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except BrokenPipeError:
        return 0
    except Exception as error:  # noqa: BLE001 — CLI boundary
        note(str(error))
        return 1


if __name__ == "__main__":
    sys.exit(main())
