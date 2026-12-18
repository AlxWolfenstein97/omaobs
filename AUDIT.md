# OmaOBS audit

The "trust nothing" pass reads each README claim against the code and tries
it on a real Omarchy 4.6 box; where they disagree, the code or the README is
fixed. `./check.sh` covers everything marked *(check.sh)*.

Last pass: 2026-12-18, OmaOBS 1.1.33.

## What it touches

| Where | What |
|---|---|
| `~/.config/obs-studio/themes/Omarchy.ovt` | the theme, a Yami variant with OmaOBS's id |
| `~/.config/obs-studio/user.ini`, `[Appearance]` | `Theme`, `AutoReload`, and `FontScale`/`Density` only if missing |
| the Appearance menu entry, the theme-set hook | install |
| `~/.cache/omarchy/omaobs/previews/` | the picker's pictures |

## Checked

- **Live in OBS.** OBS repainted while open, switching Catppuccin to
  Catppuccin Latte and back (screenshots), through `AutoReload`. No restart
  and no Hyprland reload.
- **Without OBS.** Before 1.1.33, install made `~/.config/obs-studio/` and
  every theme switch wrote a theme and a `user.ini` for an app that wasn't
  there. Now nothing of OBS's is written until OBS is installed, and the
  next switch or login themes it *(check.sh)*.
- **`user.ini` is written only when a key changes.** Before 1.1.33, every
  switch rewrote it while OBS, which keeps it in memory, might be running
  *(check.sh)*.
- **Removal** deletes `Omarchy.ovt` only when it carries OmaOBS's id, and
  `Theme` only while it still points at OmaOBS. Read in `uninstall.sh`.
- **Menu names.** Every message names the row by its real label, "OBS
  Studio" *(check.sh)*.

## How to check again

1. `./check.sh`
2. With OBS open, switch Catppuccin ↔ Catppuccin Latte: OBS follows within
   a second.
