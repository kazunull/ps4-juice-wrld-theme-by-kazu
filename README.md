# Juice Wrld Theme by Kazu (PS4)

Animated PS4 theme with a Juice WRLD / space look. Tested on firmware 14.02 with GoldHEN.

![Preview](docs/preview.gif)

**[Deutsch](#deutsch) | [English](#english)**

<details>
<summary>Standbild / Still image</summary>

![Still](docs/preview.png)
</details>

**Icons**

![Content icons](docs/icons_content.png)
![Function icons](docs/icons_function.png)

---

## Deutsch

### Was drin ist

- animierter Hintergrund (34 Frames, Endlosschleife): funkelnde Sterne, drehende Galaxie,
  schwebende Planeten, Sternschnuppe, leichte Bewegung in den Dreads, Blinzeln
- eigene Icons im Neon-Look
- eigene System-Sounds (Cursor, Bestätigen, Zurück)
- Hintergrundmusik: Toxic Humans
- weiße Schrift, kein weißer Balken hinter den Titeln, lila Auswahlfarbe

### Installation

1. Die PKG unter **Releases** runterladen.
2. Auf einen USB-Stick (FAT32 oder exFAT) kopieren.
3. Auf der PS4: Einstellungen → Debug Settings → Game → Package Installer → PKG auswählen.
4. Einstellungen → Themen → Theme auswählen → **Juice Wrld Theme by Kazu**.

Wenn eine ältere Version installiert ist: erst auf ein Standard-Theme wechseln, dann das alte Theme
in der Liste markieren und mit OPTIONS → Löschen entfernen.

### Selbst bauen

Die Skripte in `tools/` erzeugen alles aus `src/input.jpg`. Nicht im Repo enthalten sind:

- Python 3 mit `numpy` und `opencv-python-headless`
- ImageMagick 7 (mit RSVG) und ffmpeg
- Real-ESRGAN ncnn-vulkan → `tools/realesrgan/`
- PS4 Fake PKG Tools 3.87 → `tools/PS4-Fake-PKG-Tools-3.87/`
- PS4DynamicThemeSample (für `BG.mdx`) → `tools/PS4DynamicThemeSample/`
- eigene Musik als `src/bgm_home.at9` (48 kHz, höchstens ca. 2,5 MB, also etwa 2:20 bei 144 kbit/s; größere Dateien werden auf manchen Konsolen nicht abgespielt)

```
python tools/upscale_source.py
./run_all.sh
python tools/make_icons.py
python tools/make_sounds.py
python tools/assemble_image0.py --image0 Image0 --template tools/PS4DynamicThemeSample/PS4DynamicThemeSample-main
python tools/build_pkg.py --image0 Image0 --cid UP9000-CUSA00000_00-KAZUJUICETHEME09 --title "Juice Wrld Theme by Kazu" --provider Kazu --out out/release --sample-dds-header
```

Wichtig:

- Frames müssen 1280x720, DXT1, ohne Mipmaps sein. 34 Frames sind ca. 15 MB, mehr passt nicht ins 16-MB-Limit.
- Nach jeder Änderung eine neue Content-ID nehmen, sonst lässt sich das Theme nicht anwenden.
- Einstellungen für die Animation stehen in `tools/config.py`.

Der Ordner `theme/` enthält die fertigen Theme-Dateien (Icons, Sounds, `theme.xml`, `index.xml`, `param.sfo`).

---

## English

### What's included

- animated background (34 frames, seamless loop): twinkling stars, rotating galaxy, floating planets,
  a shooting star, slight movement in the dreads, eye blink
- custom neon icons
- custom system sounds (cursor, confirm, back)
- background music: Toxic Humans
- white text, no white bar behind titles, purple focus colour

### Install

1. Download the PKG from **Releases**.
2. Copy it to a USB stick (FAT32 or exFAT).
3. On the PS4: Settings → Debug Settings → Game → Package Installer → select the PKG.
4. Settings → Themes → Select Theme → **Juice Wrld Theme by Kazu**.

If an older version is installed: switch to a default theme first, then highlight the old theme
in the list and remove it with OPTIONS → Delete.

### Building it yourself

The scripts in `tools/` build everything from `src/input.jpg`. Not included in this repo:

- Python 3 with `numpy` and `opencv-python-headless`
- ImageMagick 7 (with RSVG) and ffmpeg
- Real-ESRGAN ncnn-vulkan → `tools/realesrgan/`
- PS4 Fake PKG Tools 3.87 → `tools/PS4-Fake-PKG-Tools-3.87/`
- PS4DynamicThemeSample (for `BG.mdx`) → `tools/PS4DynamicThemeSample/`
- your own music as `src/bgm_home.at9` (48 kHz, max. about 2.5 MB, roughly 2:20 at 144 kbps; bigger files don't play on some consoles)

```
python tools/upscale_source.py
./run_all.sh
python tools/make_icons.py
python tools/make_sounds.py
python tools/assemble_image0.py --image0 Image0 --template tools/PS4DynamicThemeSample/PS4DynamicThemeSample-main
python tools/build_pkg.py --image0 Image0 --cid UP9000-CUSA00000_00-KAZUJUICETHEME09 --title "Juice Wrld Theme by Kazu" --provider Kazu --out out/release --sample-dds-header
```

Notes:

- Frames have to be 1280x720, DXT1, no mipmaps. 34 frames are about 15 MB, more won't fit the 16 MB limit.
- Use a new content ID after every change, otherwise the theme won't apply.
- Animation settings are in `tools/config.py`.

The `theme/` folder has the finished theme files (icons, sounds, `theme.xml`, `index.xml`, `param.sfo`).

---

Fan project, not affiliated with Juice WRLD or his label. Music and artwork belong to their owners.
Only works on consoles running GoldHEN (fake PKG).
