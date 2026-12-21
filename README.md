# OmaOBS

**OBS Studio keeps its own gray look no matter which Omarchy theme you pick.
OmaOBS gives OBS a real theme made from your Omarchy colors, and swaps it live
every time you switch themes.**

Catppuccin-inspired: the colors follow [Catppuccin's OBS theme](https://github.com/catppuccin/obs), and it works with every Omarchy theme.

![OmaOBS on Hackerman: OBS Studio in Omarchy's colors](preview.png)

## Install

OmaOBS themes OBS, so you need OBS first. Omarchy doesn't install it. Add it
with:

```bash
omarchy pkg add obs-studio
```

Then add OmaOBS by pasting this into a terminal:

```bash
omarchy plugin add https://github.com/AlxWolfenstein97/omaobs.git --enable
~/.config/omarchy/plugins/io.github.alxwolfenstein97.omaobs/install.sh
```

The second line asks before it adds an OBS Studio entry to your Appearance menu and
keeps OBS in step with theme switches. If Pillow (`python-pillow`, which draws
the picker's pictures) isn't installed yet, it offers to install that too. Add
`--yes` to answer yes to everything.

If OBS was open while you installed, restart it once so it finds the new
theme. After that, theme switches show up in OBS straight away. Installed
OBS after OmaOBS? It's themed at your next theme switch or login; until then
nothing of OBS's is written.

## Use it

- **Switch themes as usual.** OBS picks up the new colors on its own, even
  while it's open.
- **Pick a look by hand** in **Appearance > Extenders > OBS Studio**. It's the same
  image picker as Theme and Background, with one picture per installed theme.
- **Mix themes.** Pick a different theme there than your desktop's, and OBS
  keeps it when you change the desktop theme, so it stays the same while you
  try themes on the desktop you're streaming. Pick your desktop's own theme
  again, or run `omaobs follow`, to follow it once more.

Each picture shows OBS in the middle of a stream, in that theme's colors, with
the theme's own wallpaper as the captured screen. The Scenes and Sources lists
are your own: the scenes of the collection OBS last had open, with the current
one selected, and that scene's sources. With no collection yet, you see a
sample, like this one for Hackerman:

![OmaOBS's picture for Hackerman: OBS mid-stream with the sample scenes, colors from colors.toml](preview-mockup.png)

## Turn it off or remove it

| You want to | Do this |
|-------------|---------|
| Use another OBS theme | Pick it in OBS under **Settings > Appearance**. OmaOBS only owns its own "Omarchy" theme, but a theme switch selects it again until you remove OmaOBS |
| Remove OmaOBS completely | `~/.config/omarchy/plugins/io.github.alxwolfenstein97.omaobs/uninstall.sh --yes` |

Removing it deletes the Omarchy theme and, if OBS was still set to it, puts
OBS back on its default theme. Your scenes and settings aren't touched. OBS
stays installed.

## Good to know

- **Updating:** `omarchy update` doesn't update plugins; `omarchy plugin
  update` does. So none slips by, the end of `omarchy update` tells you
  (in the terminal and as a notification) when OmaOBS or my other plugins
  have a newer version. It only looks, from a post-update hook at
  `~/.config/omarchy/hooks/post-update.d/io.github.alxwolfenstein97.omaobs-update-notice`.
  `install.sh` asks first (`--yes` counts as yes); the quiet start-up never
  turns it on by itself, and it leaves alone any hook of that name it didn't
  write.
  After updating there's nothing to run: the shell reloads its plugins and
  OmaOBS picks up from there.

## Siblings

Same idea for other parts of the desktop, one plugin each:
[Chroma](https://github.com/AlxWolfenstein97/chroma) (GTK apps, matched to
Qt), [OmaBoot](https://github.com/AlxWolfenstein97/omaboot) (the Limine boot
menu), [OmaVT](https://github.com/AlxWolfenstein97/omavt) (the text console),
[OmaOffice](https://github.com/AlxWolfenstein97/omaoffice) (LibreOffice),
[OmaHud](https://github.com/AlxWolfenstein97/omahud) (MangoHud),
[OmaCursor](https://github.com/AlxWolfenstein97/omacursor) (the mouse
pointer), [OmaWeb](https://github.com/AlxWolfenstein97/omaweb) (websites),
[OmaSteam](https://github.com/AlxWolfenstein97/omasteam) (Steam) and
[OmaChat](https://github.com/AlxWolfenstein97/omachat) (Discord).
[OmaMenu](https://github.com/AlxWolfenstein97/omamenu) makes long names in the
Omarchy menu scroll. None of them needs another. [Chroma's
README](https://github.com/AlxWolfenstein97/chroma#why-these-plugins-exist-no-reason-left-for-gray)
tells the longer story.

<details>
<summary><strong>How it works</strong> (for marketplace review and the curious)</summary>

### What it writes

- **A link to `omaobs`** in `~/.local/bin`, so the commands below work as
  written. Uninstall removes it.
- **An OBS theme**, `~/.config/obs-studio/themes/Omarchy.ovt`: a variant of
  OBS's own Yami theme with its color variables set from `colors.toml`. It
  carries the id `io.github.alxwolfenstein97.omaobs`, and only a file with
  that id is ever removed.
- **Two keys in `~/.config/obs-studio/user.ini`**, under `[Appearance]`:
  `Theme` set to that id and `AutoReload=true`, so OBS reloads the theme file
  when it changes. The file is only rewritten when one of these needs to
  change, since OBS keeps it in memory while it runs. If the section had no `FontScale` or `Density`, OBS's
  defaults (10 and 1) are written too. Uninstall removes `Theme` only while it
  still points at OmaOBS.
- **The Appearance menu entry**, between `// omaobs:start` markers. Install
  keeps the Extenders in one order (`Boot Menu`, `Console`, `OBS Studio`, `Office`, `Game Overlay`,
  `Pointer`; [Chroma's README](https://github.com/AlxWolfenstein97/chroma#the-extenders-menu) says why) under a shared lock, and removes leftover rows of siblings
  whose folder was deleted without their uninstaller.
- **A theme-set hook** at `~/.config/omarchy/hooks/theme-set.d/omaobs`,
  which runs `omaobs sync` after every theme change. It's marked
  `# omaobs:managed-hook v1`. A same-named hook from someone else is backed up
  to `omaobs.pre-omaobs.<timestamp>` before it's replaced, and left alone on
  uninstall.
- **Picker pictures** in `~/.cache/omarchy/omaobs/previews/`.

OBS's other themes (Yami, Acri, Rachni and the rest) are never touched.

### Colors

Window, content and preview follow Omarchy's `dark_background`, `background`
and `darker_background`, the same order Catppuccin's OBS theme uses for
mantle, base and crust. The rest follows the map Catppuccin applies to Yami:

- scrollbars: `darker_background` track, `lighter_background` handle,
  `selection` on hover, `muted` when pressed;
- tabs: window-colored, `selection` on hover, `lighter_background` pressed,
  accent when focused or selected;
- inputs and buttons: `lighter_background` raised, `selection` on hover,
  `darker_background` pressed, `background` disabled;
- sliders and the transition bar take the accent, where Yami hard-codes blue;
- mixer badges, links and Qt palette roles come from the same colors.

On light themes, OBS's white icons would vanish, so the theme adds the
dark-on-light icon rules from Catppuccin's Latte flavor.

Volume meters use the theme's green, orange and red for the track. The peak
is the same color 15% lighter or darker in HSL (darker on dark themes,
lighter on light ones), as in Catppuccin's OBS theme: on Mocha and Latte the
results match theirs to within one step per channel. OBS 33 doesn't know
`peakDecayRate`, so OmaOBS leaves it out.

### Pictures

OBS has a real theme format, so theme authors aren't asked for OBS
screenshots. Instead, a screenshot of a real OBS window on Hackerman fixed
the layout:
Scenes and Sources on the left, the preview in the middle, the mixer,
transitions and controls along the bottom. Pillow redraws that layout for
every theme from its `colors.toml`, as OBS looks mid-stream: your scenes and
sources, two audio channels with live meters, and the theme's first wallpaper
as the display capture, with OBS's red selection frame. The window sits on
the same wallpaper, framed by Hyprland's 2 px border in the theme's
active-border color, as in Omarchy 4.6.1's own theme previews. The picker's
narrow side stripes land on the capture and the meters.

The scene names come from `read_obs_scenes`: `SceneCollectionFile` in
`~/.config/obs-studio/user.ini` names the collection under `basic/scenes/`.
Its `scene_order` gives the scenes and `current_scene` the selected one; the
current scene's items, reversed (OBS stores them bottom first), give the
sources, with the one marked selected highlighted. Long names are shortened
and a full list ends in "+N more". Only names are read. The repo's pictures
are drawn with `OMAOBS_SAMPLE_SCENES=1`, so a published picture never shows
anyone's own scenes.

Pictures render in parallel and skip themes whose `colors.toml`, wallpaper
and scene lists haven't changed: reopening with nothing changed takes about 60 ms. Stock
themes made for other hardware are left out, as in `omarchy theme list`.

### Setup, consent and removal

`omarchy plugin add` only copies the code. The menu entry and the hook change
your Omarchy config, so `install.sh` asks first; `--yes` answers yes to both.
When the shell starts, OmaOBS's service only restores what you already agreed
to. Family shortcuts live in Chroma:
`chroma/tools/arm-all-family.sh` sets up every installed sibling, and
`chroma/tools/wipe-all-family.sh` runs each one's `uninstall.sh --yes`.

`uninstall.sh --yes` removes the menu entry, hook, `Omarchy.ovt`, OmaOBS's
`Theme` key, cache and state, removes Pillow only if this install pulled it in
and nothing else needs it, then removes the plugin. Without `--yes` it asks
about the package in the terminal. It leaves a small note at
`~/.local/state/omarchy/omaobs/uninstalled` that the next install reads and
deletes; `wipe-all-family.sh --purge-tombstones` removes the notes too.

`omarchy plugin disable` stops the shell service only: the theme-set hook
keeps theming OBS until you uninstall.

### Command line

```sh
omaobs list                 # themes with a colors.toml
omaobs set tokyo-night      # write and select the theme; pins unless it's the desktop's
omaobs follow               # stop pinning, follow the desktop
omaobs sync                 # apply the pin, or the desktop's theme
omaobs preview              # draw every picture
omaobs switcher             # open the picker, print the chosen theme
omaobs current              # the theme last applied
bash ~/.config/omarchy/plugins/io.github.alxwolfenstein97.omaobs/check.sh
```

A weekly job also compares the Catppuccin files those checks use with Catppuccin's current OBS theme (`tests/upstream.txt`), so a change on their side shows up on its own. It also watches OBS itself: when a new OBS release adds or drops one of its own theme's color variables (`tests/app-watch.txt`), the job fails so somebody looks.

### Credits

- [Catppuccin's OBS theme](https://github.com/catppuccin/obs): the color map, and the light icon rules in `lib/light-icons.css` (MIT).
- [OBS Studio](https://obsproject.com/) and its Yami theme.
- [Omarchy](https://omarchy.org/): the theme pipeline, image picker and
  `theme-set` hooks.

</details>

## License

MIT, see [LICENSE](LICENSE).
