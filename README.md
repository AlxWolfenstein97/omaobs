# OmaOBS

**Omarchy themes your desktop. OmaOBS carries the same palette into OBS Studio —
mockup previews in the Appearance menu, then a real Yami variant OBS can load.**

![OmaOBS on Hackerman — live OBS Studio wearing the Omarchy palette](preview.png)

Stock Omarchy paints Hyprland, the terminal, and your GTK apps. OBS keeps its
own skin. Your desktop wears Hackerman neon; the encoder wears default gray.

OmaOBS closes that gap the way Appearance → Theme works: a
labelled image picker, one mockup per installed theme, and an apply step that
writes what OBS understands. Pick once, or let `omarchy theme set` keep OBS in
lockstep forever after.

## Goals (and honest limits)

These plugins extend Omarchy’s theme system **without requiring theme
authors — or you — to ship anything extra**. Official themes, your forks, and
third-party installs all work as long as they have a `colors.toml`. That
“every theme” contract is intentional: once the desktop can follow farther,
making *another* theme is more worth it. Longer origin story, stop-line, and
marketplace notes live in [Chroma](https://github.com/AlxWolfenstein97/chroma).

| Goal | What that means here |
|------|----------------------|
| Zero extra assets | No per-theme OBS screenshots in themes. Colors come from `colors.toml` alone. |
| Extreme compatibility | Stock + user + foreign themes all appear in the picker automatically. |
| True Theme Vibe | Dock layout tracked from a live OmaOBS window; recolored per theme. **Not** grim’ing OBS twenty times. |
| Carousel-safe | Mockups are 1536×864, with the window inside the part the expanded tile keeps. The preview fills the middle, so the picker's side stripes show each theme's wallpaper and colors. |
| Snappy pickers | Mockups warm in parallel across CPU cores and **skip tiles whose `colors.toml` (and layout version) haven’t changed**. Reopening with nothing changed takes about 60 ms, against about 10 ms for Omarchy’s own theme picker; both stay under the tenth of a second where a wait starts to show. |

The applied `Omarchy.ovt` *is* real Yami. Only the picker art is drawn — same
True Theme Vibe idea as [OmaBoot](https://github.com/AlxWolfenstein97/omaboot) /
[OmaVT](https://github.com/AlxWolfenstein97/omavt).

### Why a picker if `theme-set` already syncs?

Chroma can stay silent — it rewrites toolkit CSS for the whole desktop. OBS is
one specific surface with a real theme format. The Appearance carousel is still
worth it: you can skim how OBS would look across **every** installed theme
faster than applying and eyeballing each one by hand. Pick once (or never —
the hook keeps pace after that). Same idea as OmaCursor / OmaBoot / OmaVT.

## What you get

- **Appearance → Extenders → OBS** in the Omarchy menu — the same image
  picker Omarchy uses for Theme and Background.
- **Live theme discovery** — every Omarchy theme with a `colors.toml` under
  `~/.config/omarchy/themes` or `$OMARCHY_PATH/themes`. Stock themes built for
  other hardware are hidden, matching `omarchy theme list`.
- **Mockups** — OBS mid-stream in that theme's colors: scenes and sources
  with the accent selection, a display capture of the theme's own first
  wallpaper, live audio meters, and the control stack.
- **OBS format** — a Yami variant at
  `~/.config/obs-studio/themes/Omarchy.ovt`.
- **Apply** — sets `Appearance.Theme` + `AutoReload=true` in `user.ini`, so a
  running OBS that already uses Omarchy hot-reloads when the palette changes.
- **theme-set hook** — `omarchy theme set …` keeps OBS in step automatically.
- **Theme mixing** — pick a different theme than the desktop's and OBS keeps
  it through desktop theme switches. Pick the desktop's own theme, or run
  `omaobs follow`, and it follows the desktop again.

## Mockups: True Theme Vibe (live OBS as layout base)

OBS has a real theme format, so we do not need per-theme screenshots in theme
repos. One clean window capture locks the dock silhouette; Pillow recolors it
from every `colors.toml`.

**How it was done**

1. Apply OmaOBS on official **Hackerman** and capture a bare OBS window
   (OMCP + grim) to lock the dock layout: Scenes and Sources on the left,
   the preview in the middle, Audio Mixer, Scene Transitions and Controls
   along the bottom.
2. Trace that layout in `lib/omaobs.py`, then fill it the way OBS looks in
   use: a few scenes and sources, two audio channels with meters in the
   theme's meter colors, and a display capture in the preview.
3. The display capture is the theme's own first wallpaper, so each picture
   shows that theme, and the picker's narrow side stripes land on it.
   OBS's red selection frame stays red, as in OBS itself.

**Color parity.** The window/content/preview roles follow Omarchy’s palette
(`dark_background` chrome, `background` content, `darker_background` preview),
which is the same ordering Catppuccin’s OBS variant uses for
`mantle` / `base` / `crust`. The rest of the neutral ramp follows the same
mapping Catppuccin applies to Yami:

- scrollbars: `darker_background` track, `lighter_background` handle,
  `selection` hover, `muted` down.
- tabs: window-coloured tabs, `selection` hover, `lighter_background` pressed,
  muted borders, accent focus/selected.
- inputs and buttons: `lighter_background` raised, `selection` hover,
  `darker_background` pressed, `background` disabled; inputs sink to
  `background` on hover/focus with a `muted` border.
- sliders and the T-bar follow the theme accent, since Yami hard-codes its
  own blue for them.
- mixer category badges: `selection`/magenta, `muted`/text (pinned),
  `lighter_background` with magenta, yellow, muted and green for
  hidden/unassigned/inactive/preview.
- Qt palette roles, links and visited links derive from the same ramp
  (accent and magenta), and checked buttons use the contrast ink.

Volume-meter tracks use the raw palette tone; peaks shift HSL lightness by
15% away from the track (down on dark flavours, up on light ones), exactly
like Catppuccin’s OBS theme — nominal and error peaks match Mocha/Latte to
within one channel, and the same rule runs against each theme’s own green,
orange and red. Disabled tracks and ticks use the same Yami/Catppuccin roles.
OBS 33 does not expose `peakDecayRate`, so OmaOBS leaves it out (Catppuccin’s
variant still sets it and logs a warning).

**Compare — live OmaOBS window vs generated mockup (same theme):**

| Real OBS (Hackerman / OmaOBS) | OmaOBS mockup (Hackerman) |
| --- | --- |
| ![Live OBS on Hackerman — reference](reference-obs-hackerman.png) | ![Generated OmaOBS mockup — same docks, drawn from colors.toml](preview-mockup.png) |

Hero above is the live capture. Picker tiles are the drawn mockups.


## Marketplace consent (hooks & Appearance menu)

Installing the plugin only drops the code. Appearance menu rows and theme-set hooks
edit your Omarchy config, so they stay **opt-in**.

**Fast path (no prompts)** — from your home folder:

```sh
~/.config/omarchy/plugins/io.github.alxwolfenstein97.omaobs/install.sh --yes
```

`--yes` means: I consent — arm everything this plugin supports, skip Y/n. Interactive `./install.sh` (no `--yes`) still asks — Workshop-safe; `--yes` / arm-all are optional shortcuts.
Same for the small helpers: `./tools/install-style-menu.sh --yes` /
`./tools/install-theme-hook.sh --yes`.

**Arm the whole family in one shot** (arms only what’s already installed — omit any `plugin add` you don’t want):

```sh
~/.config/omarchy/plugins/io.github.alxwolfenstein97.chroma/tools/arm-all-family.sh
```

**Full wipe (this plugin)** — same ease as `install.sh --yes`
(full teardown + `plugin remove`; ledger-only `pkg drop` — only packages this install
recorded pulling; pre-existing deps stay; drop may fail and the package stays if something
else still needs it — that’s fine):

```sh
~/.config/omarchy/plugins/io.github.alxwolfenstein97.omaobs/uninstall.sh --yes
```

**Wipe the whole family** (runs each plugin’s `uninstall.sh --yes` — same full
teardown as a single-plugin wipe; ledger-only pkg drops, no blanket shared-dep sweep —
drop may fail and stay if something else still requires the package):

```sh
~/.config/omarchy/plugins/io.github.alxwolfenstein97.chroma/tools/wipe-all-family.sh
# optional OCD: add --purge-tombstones (see Tombstones below)
```

### Tombstones (after wipe)

Harmless sticky note at `~/.local/state/omarchy/<plugin>/uninstalled`. The next
install (quiet or loud) uses it to clear same-session `/run` package-prompt
stamps / shared Pillow claims, then deletes the note. Logout/reboot clears those
stamps anyway. The menu entry stays off after wipe because armed state is gone — not
because of the stone. Normal boom-out → loud boom-in (arm-all) does **not** need
`--purge-tombstones`.

Optional OCD wipe of the notes themselves:

```sh
~/.config/omarchy/plugins/io.github.alxwolfenstein97.chroma/tools/wipe-all-family.sh --purge-tombstones
```


Interactive `./install.sh` still asks [Y/n] if you prefer. Quiet shell restarts
only restore what you already armed. `./uninstall.sh --yes` is a full wipe for
that plugin (same teardown family wipe runs); without `--yes` you get TTY
prompts for optional package drops.



## Install

OmaOBS does not install OBS and does not pull it (Omarchy does not ship OBS on
a fresh 4.5+ install either — that is not a bug). Bring your own OBS fork whose
themes land in the standard path. Tested target: Arch `obs-studio` plus
`obs-pipewire-audio-capture` for per-app audio.

Workshop-style one paste (enable + integrate; installer asks [Y/n]):

```bash
omarchy plugin add https://github.com/AlxWolfenstein97/omaobs.git --enable
~/.config/omarchy/plugins/io.github.alxwolfenstein97.omaobs/install.sh
```

That clones into `~/.config/omarchy/plugins/io.github.alxwolfenstein97.omaobs` and arms hooks and the Appearance menu after you
confirm. Skip prompts: `~/.config/omarchy/plugins/io.github.alxwolfenstein97.omaobs/install.sh --yes`.

Or from an existing checkout:

```bash
~/.config/omarchy/plugins/io.github.alxwolfenstein97.omaobs/install.sh
omarchy plugin enable io.github.alxwolfenstein97.omaobs
```


## How it works

1. `bin/omaobs-switcher` renders PNG mockups into
   `~/.cache/omarchy/omaobs/previews/`, then opens `omarchy-menu-images`.
2. On selection, `bin/omaobs-set` maps `colors.toml` → Yami `@OBSThemeVars`
   (grays, primary/accent, text, stream/record reds, meter tracks/peaks) and writes
   `Omarchy.ovt` with a stable id `io.github.alxwolfenstein97.omaobs`.
3. `user.ini` gets `Appearance.Theme` + `AutoReload=true`.
4. `~/.config/omarchy/hooks/theme-set.d/omaobs` runs `omaobs sync` after every
   desktop theme change (it keeps a pinned theme).

First time with OBS already open: restart OBS once so it discovers the Omarchy
theme. After that, palette switches hot-reload via `Appearance.AutoReload`.

CLI:

```sh
omaobs list
omaobs preview              # warm all mockups
omaobs switcher             # picker → prints slug
omaobs set tokyo-night      # generate + apply; pins unless it's the desktop's theme
omaobs follow               # stop pinning, follow the desktop
omaobs sync                 # apply the pin, or the desktop's theme
omaobs current
```

## Disable vs remove

| Action | What happens |
|--------|----------------|
| `omarchy plugin disable …` | Shell service stops. **Theme-set hook still runs** — OBS keeps getting `Omarchy.ovt` on every desktop theme flip. |
| `./uninstall.sh` then disable / remove | Menu, hook, `Omarchy.ovt`, our `Appearance.Theme` key, state/cache gone. Scenes untouched. `Omarchy.ovt` is removed only when it carries OmaOBS's generated id — a hand-written file at that path survives. Quiet Service only restores what was already armed — after wipe that’s nothing until a loud install. Optional TTY y/N for `pkg drop`. |
| `omarchy pkg drop python-pillow` | Optional — only if this install recorded pulling it; may fail/stay if something else still requires it. TTY shows `pacman Required By`. Clear/uninstall still work without Pillow. |

Quiet Service install (`--quiet`): restores already-armed wiring only. Deps + menu consent come from interactive `install.sh`, `--yes`, or
family `arm-all-family.sh`. Menu written only if `// omaobs:start` markers are
missing; `omarchy.menu refresh` + `shell rescanPlugins` so Appearance → Extenders → OBS shows
without a manual shell restart; also scrubs orphan Extender rows for siblings removed
without `uninstall.sh`.

**Full wipe** — one shot (`--yes` skips pkg Y/n, ledger-only drops of packages this install recorded pulling (may fail and stay if something else still needs them), and removes the plugin):

```sh
~/.config/omarchy/plugins/io.github.alxwolfenstein97.omaobs/uninstall.sh --yes
```

## Limits, honestly

- OBS only hot-reloads the *current* theme file. Switching *to* Omarchy for the
  first time needs one OBS restart (or pick Omarchy under Settings → Appearance).
- Individual stock OBS variants (Acri, Rachni, …) are left alone; OmaOBS owns
  only `Omarchy.ovt`.

## Check

```sh
bash ~/.config/omarchy/plugins/io.github.alxwolfenstein97.omaobs/check.sh
```

## Credits

- **Layout reference:** [`reference-obs-hackerman.png`](reference-obs-hackerman.png)
  — live OBS on official **Hackerman** via OmaOBS (Display Capture removed for a
  clean preview). Captured with [OMCP](https://github.com/btsouth/omarchy-omcp)
  + grim. Compare to [`preview-mockup.png`](preview-mockup.png).
- Sibling extenders: [OmaBoot](https://github.com/AlxWolfenstein97/omaboot),
  [OmaVT](https://github.com/AlxWolfenstein97/omavt),
  [OmaCursor](https://github.com/AlxWolfenstein97/omacursor),
  [OmaHud](https://github.com/AlxWolfenstein97/omahud),
  [Chroma](https://github.com/AlxWolfenstein97/chroma),
  [OmaOffice](https://github.com/AlxWolfenstein97/omaoffice).
- [Omarchy](https://omarchy.org/) — theme pipeline, Appearance menu image picker, and
  `theme-set` hooks this plugin hooks into.

## License

MIT — see [LICENSE](LICENSE).
