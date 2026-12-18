#!/usr/bin/env bash
# Lightweight self-check for OmaOBS.
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
fail=0
pass() { printf 'ok  %s\n' "$1"; }
bad()  { printf 'FAIL %s\n' "$1"; fail=1; }

[[ -x $here/bin/omaobs ]] || bad "omaobs not executable"
[[ -x $here/bin/omaobs-switcher ]] || bad "omaobs-switcher not executable"
[[ -f $here/manifest.json ]] || bad "manifest.json missing"
[[ -f $here/lib/omaobs.py ]] || bad "lib/omaobs.py missing"

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/themes/fixture" "$tmp/obs-themes" "$tmp/state" "$tmp/cache" "$tmp/config/omarchy/extensions"
cat >"$tmp/themes/fixture/colors.toml" <<'EOF'
mode = "dark"
accent = "#FF3D9A"
background = "#0B0618"
foreground = "#F2E8FF"
dark_background = "#070412"
darker_background = "#04020C"
lighter_background = "#1A1030"
muted = "#5A4A78"
selection = "#2A1848"
red = "#FF3355"
green = "#3DFF9A"
yellow = "#FFD400"
orange = "#FF8800"
blue = "#5B7CFF"
magenta = "#FF3D9A"
cyan = "#00E8FF"
EOF

export OMAOBS_HOME="$tmp"
export OMAOBS_PLUGIN_DIR="$here"
real_omarchy="${OMARCHY_PATH:-/usr/share/omarchy}"
export OMARCHY_PATH="$tmp"
export OMAOBS_OBS_THEMES="$tmp/obs-themes"
export OMAOBS_USER_INI="$tmp/user.ini"
export OMAOBS_STATE_DIR="$tmp/state"
export OMAOBS_CACHE_DIR="$tmp/cache"
mkdir -p "$tmp/.config/omarchy/themes" "$tmp/.local/state/omarchy/current"
# Point list discovery at the fixture via OMARCHY_PATH/themes
mkdir -p "$tmp/themes"
# stock path is $OMARCHY_PATH/themes — already have fixture there

# Also need ~/.config path under OMAOBS_HOME — lib uses home()/...
mkdir -p "$tmp/.config/omarchy/themes" "$tmp/.config/omarchy/extensions" "$tmp/.config/obs-studio"
ln -s "$tmp/themes/fixture" "$tmp/.config/omarchy/themes/fixture" 2>/dev/null || true

printf 'fixture\n' >"$tmp/.local/state/omarchy/current/theme.name"
cat >"$tmp/user.ini" <<'EOF'
[General]
FirstRun=true

[Appearance]
FontScale=10
Density=1
EOF

if "$here/bin/omaobs" set fixture --quiet; then
  pass "set fixture"
else
  bad "set fixture"
fi

[[ -f $tmp/obs-themes/Omarchy.ovt ]] && pass "wrote Omarchy.ovt" || bad "wrote Omarchy.ovt"
grep -q "io.github.alxwolfenstein97.omaobs" "$tmp/obs-themes/Omarchy.ovt" && pass "ovt id" || bad "ovt id"
grep -q "rgb(255,61,154)" "$tmp/obs-themes/Omarchy.ovt" && pass "accent in ovt" || bad "accent in ovt"
grep -q "qproperty-backgroundWarningColor: rgb(255,136,0)" "$tmp/obs-themes/Omarchy.ovt" \
  && pass "meter track uses raw orange" || bad "meter track uses raw orange"
grep -q "qproperty-foregroundWarningColor: rgb(178,95,0)" "$tmp/obs-themes/Omarchy.ovt" \
  && pass "meter peak shifts orange lightness" || bad "meter peak shifts orange lightness"
grep -q "qproperty-foregroundNominalColor: rgb(0,240,115)" "$tmp/obs-themes/Omarchy.ovt" \
  && pass "meter nominal peak shifted" || bad "meter nominal peak shifted"
grep -q "peakDecayRate" "$tmp/obs-themes/Omarchy.ovt" \
  && bad "no unsupported peakDecayRate" || pass "no unsupported peakDecayRate"
grep -q "text_on_selected\|text_on_accent" "$tmp/obs-themes/Omarchy.ovt" && pass "on-accent text vars" || bad "on-accent text vars"
# Fixture accent is loud pink → on_accent should be the dark background (#0b0618)
grep -q "rgb(11,6,24)" "$tmp/obs-themes/Omarchy.ovt" && pass "dark ink on accent" || bad "dark ink on accent"
grep -q "^QSlider::sub-page:horizontal," "$tmp/obs-themes/Omarchy.ovt" \
  && pass "slider fill follows accent" || bad "slider fill follows accent"
grep -q "background-color: var(--primary);" "$tmp/obs-themes/Omarchy.ovt" \
  && pass "slider uses primary" || bad "slider uses primary"
grep -q "VolumeControl.volume-unassigned .mixer-category" "$tmp/obs-themes/Omarchy.ovt" \
  && pass "mixer badge roles" || bad "mixer badge roles"
grep -q "color: rgb(255,212,0);" "$tmp/obs-themes/Omarchy.ovt" \
  && pass "unassigned badge uses yellow" || bad "unassigned badge uses yellow"
grep -q -- "--scrollbar_bg: var(--gray8);" "$tmp/obs-themes/Omarchy.ovt" \
  && pass "scrollbar track on crust" || bad "scrollbar track on crust"
grep -q -- "--palette_link: var(--primary);" "$tmp/obs-themes/Omarchy.ovt" \
  && pass "palette link follows accent" || bad "palette link follows accent"
grep -q -- "--palette_linkVisited: rgb(255,61,154);" "$tmp/obs-themes/Omarchy.ovt" \
  && pass "palette visited uses magenta" || bad "palette visited uses magenta"
grep -q "QPushButton:checked," "$tmp/obs-themes/Omarchy.ovt" \
  && pass "checked button contrast rule" || bad "checked button contrast rule"
grep -q "Theme=io.github.alxwolfenstein97.omaobs" "$tmp/user.ini" && pass "user.ini Theme" || bad "user.ini Theme"
grep -q "AutoReload=true" "$tmp/user.ini" && pass "AutoReload" || bad "AutoReload"
[[ "$(cat "$tmp/state/current")" == "fixture" ]] && pass "state current" || bad "state current"

if "$here/bin/omaobs" preview fixture >/dev/null; then
  [[ -f $tmp/cache/previews/fixture.png ]] && pass "preview png" || bad "preview png"
else
  bad "preview fixture"
fi

# Hardware-only stock theme gate: Omarchy hides built-ins for other machines
# (anduril-bluechip is ARM-only). The pickers must not offer it on x86 while
# still keeping a user-installed theme that carries the same hardware file.
stock="${OMARCHY_PATH}/themes"
mkdir -p "$stock/stock-ok" "$stock/arm-only" "$tmp/.config/omarchy/themes/user-arm-only"
for theme_dir in "$stock/stock-ok" "$stock/arm-only" "$tmp/.config/omarchy/themes/user-arm-only"; do
  cp "$tmp/.config/omarchy/themes/fixture/colors.toml" "$theme_dir/colors.toml"
done
printf 'anduril,bluechip\n' >"$stock/arm-only/hardware"
printf 'anduril,bluechip\n' >"$tmp/.config/omarchy/themes/user-arm-only/hardware"
listed=$("$here/bin/omaobs" list)
grep -qx 'stock-ok' <<<"$listed" && pass "stock theme listed" || bad "stock theme listed"
grep -qx 'user-arm-only' <<<"$listed" && pass "user hardware theme kept" || bad "user hardware theme kept"
grep -qx 'arm-only' <<<"$listed" && bad "stock hardware theme hidden" || pass "stock hardware theme hidden"

# Catppuccin calibration: every OBS role, meter and badge must use the palette
# slot Catppuccin's own OBS port uses (tests/catppuccin_parity.py). This is the
# check that replaces eyeballing.
if [[ -f $real_omarchy/themes/catppuccin/colors.toml ]]; then
  if out=$(OMARCHY_PATH="$real_omarchy" HOME="$tmp/parity-home" python3 "$here/tests/catppuccin_parity.py" 2>&1); then
    pass "${out##*$'\n'}"
  else
    bad "catppuccin parity: $out"
  fi
fi

if command -v omarchy >/dev/null 2>&1; then
  if omarchy plugin validate "$here" >/dev/null 2>&1; then
    pass "omarchy plugin validate"
  else
    bad "omarchy plugin validate"
  fi
fi

# Theme mixing: a different theme pins; the desktop's own theme or `follow` unpins.
mkdir -p "$tmp/.config/omarchy/themes/second"
sed 's/^accent = .*/accent = "#33CC66"/' "$tmp/themes/fixture/colors.toml" >"$tmp/.config/omarchy/themes/second/colors.toml"
"$here/bin/omaobs" set second --quiet
[[ $(cat "$tmp/state/pin" 2>/dev/null) == second ]] && pass "picking another theme pins it" || bad "picking another theme pins it"
"$here/bin/omaobs" sync --quiet
[[ $("$here/bin/omaobs" current) == second ]] && pass "desktop sync keeps the pin" || bad "desktop sync keeps the pin"
"$here/bin/omaobs" set fixture --quiet
[[ ! -e $tmp/state/pin ]] && pass "picking the desktop theme unpins" || bad "picking the desktop theme unpins"
"$here/bin/omaobs" set second --quiet
"$here/bin/omaobs" follow --quiet
[[ ! -e $tmp/state/pin && $("$here/bin/omaobs" current) == fixture ]] && pass "follow unpins and catches up" || bad "follow unpins and catches up"
"$here/bin/omaobs" set second --quiet
rm -r "$tmp/.config/omarchy/themes/second"
"$here/bin/omaobs" sync --quiet
[[ ! -e $tmp/state/pin && $("$here/bin/omaobs" current) == fixture ]] && pass "a removed pinned theme falls back to the desktop" || bad "a removed pinned theme falls back to the desktop"
"$here/bin/omaobs" set second --quiet 2>/dev/null || true
[[ ! -e $tmp/state/pin ]] && pass "a failed set does not pin" || bad "a failed set does not pin"

# Your scenes: the Scenes and Sources docks read the current collection.
scenes_out=$(python3 - "$here/lib" <<'PY'
import sys, json, tempfile, pathlib
sys.path.insert(0, sys.argv[1])
import omaobs as o
d = pathlib.Path(tempfile.mkdtemp())
(d / "basic" / "scenes").mkdir(parents=True)
(d / "user.ini").write_text("[Basic]\nSceneCollectionFile=Show\n")
(d / "basic" / "scenes" / "Show.json").write_text(json.dumps({
    "current_scene": "Two", "scene_order": [{"name": "One"}, {"name": "Two"}],
    "sources": [{"id": "scene", "name": "Two", "settings": {"items": [
        {"name": "Bottom"}, {"name": "Top", "selected": True}]}}]}))
r = o.read_obs_scenes(d)
print(r == {"scenes": ["One", "Two"], "current": 1, "sources": ["Top", "Bottom"], "selected": 0})
print(o.read_obs_scenes(d / "missing") == o.SAMPLE_SCENES)
PY
)
[[ $scenes_out == $'True\nTrue' ]] && pass "reads your OBS scenes" || bad "reads your OBS scenes"

# Hook ownership: a foreign file named `omaobs` must never be replaced or removed
# as if it were ours.
[[ $(grep -c 'omaobs:managed-hook' "$here/omarchy/theme-set-hook") -eq 1 ]] \
  && pass "hook ownership marker" || bad "hook ownership marker missing"
grep -q 'hook_is_ours' "$here/install.sh" "$here/uninstall.sh" \
  && pass "hook ownership checks wired" || bad "hook ownership checks missing"


# Without OBS nothing of OBS's is written; with it, a repeat switch leaves
# user.ini alone (OBS keeps it in memory while running).
obs_out=$(env -u OMAOBS_USER_INI -u OMAOBS_OBS_THEMES -u OMAOBS_HOME -u OMAOBS_STATE_DIR -u OMAOBS_CACHE_DIR HOME="$tmp/obshome" python3 - "$here" <<'PY'
import sys, os, shutil
sys.path.insert(0, sys.argv[1] + "/lib")
import omaobs as o
from pathlib import Path
home = Path(os.environ["HOME"])
o.theme_dir = lambda s: home
real = shutil.which
o.shutil.which = lambda n: None if n == "obs" else real(n)
rc = o.set_theme("x", quiet=True)
print("none" if rc == 3 and not (home / ".config/obs-studio").exists() else f"wrote rc={rc}")
(home / ".config/obs-studio").mkdir(parents=True)
o.ensure_obs_theme_selected()
ini = home / ".config/obs-studio/user.ini"
a = os.stat(ini); o.ensure_obs_theme_selected(); b = os.stat(ini)
print("kept" if (a.st_ino, a.st_mtime_ns) == (b.st_ino, b.st_mtime_ns) else "rewrote")
PY
)
[[ $(sed -n 1p <<<"$obs_out") == none ]] && pass "no OBS, nothing of OBS's written" || bad "no OBS, but OBS files written ($obs_out)"
[[ $(sed -n 2p <<<"$obs_out") == kept ]] && pass "a repeat switch leaves user.ini alone" || bad "user.ini rewritten on a repeat switch ($obs_out)"

# Every message names the menu row by its real label.
label=$(grep -oE '"label": "[^"]+"' "$here/lib/omaobs.py" | grep -v Extenders | head -1 | cut -d'"' -f4)
stale=$(grep -rhoE 'Extenders (→|>) [A-Za-z]+( [A-Z][a-z]+)?' "$here" --include=*.sh --include=*.md --include=*.py --include=*.qml \
  | sed -E 's/Extenders (→|>) //' | sort -u | grep -vxF "$label" || true)
[[ -n $label && -z $stale ]] && pass "messages name the menu row \"$label\"" || bad "messages name the menu row \"$label\", not: ${stale//$'\n'/, }"

if (( fail )); then
  echo "omaobs check: FAILED"
  exit 1
fi
echo "omaobs check: all good"
exit 0
