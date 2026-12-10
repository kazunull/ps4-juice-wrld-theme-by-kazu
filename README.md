# Juice Wrld Theme by Kazu – PS4 Dynamic Theme

Animiertes PS4-Theme im Juice-WRLD-/Space-Look: nahtlos loopender Hintergrund
(34 Frames), eigene Neon-Icons, eigene Space-System-Sounds und Hintergrundmusik.

Getestet auf **PS4 Firmware 14.02 mit GoldHEN**.

## Download & Installation

1. Die fertige PKG unter **Releases** herunterladen:
   `UP9000-CUSA00000_00-KAZUJUICETHEME01-A0000-V0100.pkg`
2. Auf einen USB-Stick (FAT32/exFAT) ins Hauptverzeichnis kopieren.
3. PS4: **Einstellungen → Debug Settings → Game → Package Installer** → PKG installieren.
4. **Einstellungen → Themen → Theme auswählen → „Juice Wrld Theme by Kazu“** anwenden.

Ältere Versionen vorher löschen: auf ein Standard-Theme wechseln, dann in der Theme-Liste
das alte Theme markieren → **OPTIONS → Löschen**.

## Features

- **Animierter Hintergrund**: Sterne funkeln, die Galaxie dreht sich, Planeten und UFOs
  schweben, die Dreads bewegen sich leicht, Augenzwinkern. 34 Frames, nahtloser Loop.
- **Scharfe Optik**: Ausgangsbild 4× hochskaliert (Real-ESRGAN, Hybrid aus Anime-Modell für
  die Figur und Allgemein-Modell für den Weltraum), dann auf 1280×720 heruntergerechnet.
- **Eigene Icons**: 10 Inhalts-Icons (512×512) und 9 Funktions-Icons (128×128 + Glow).
- **Eigene System-Sounds**: weicher Sonar-Blip (Cursor), verträumte Glocken (Bestätigen),
  absteigender Gleitton (Zurück).
- **Saubere UI**: weiße Schrift mit lila Schatten, kein weißer Balken hinter den Titeln,
  lila Fokusfarbe.

## Selbst bauen

### Benötigt (nicht im Repo enthalten)

- Python 3 mit `numpy` und `opencv-python-headless`
- [ImageMagick 7](https://imagemagick.org) (mit RSVG für die Icons)
- [Real-ESRGAN ncnn-vulkan](https://github.com/xinntao/Real-ESRGAN/releases) → nach `tools/realesrgan/`
- PS4DynamicThemeSample (Vorlage für `BG.mdx`, auf GitHub zu finden) → nach `tools/PS4DynamicThemeSample/`
- PS4 Fake PKG Tools 3.87 (`orbis-pub-cmd.exe`) → nach `tools/PS4-Fake-PKG-Tools-3.87/`
- eigene Musik als `src/bgm_home.at9` (48 kHz, mit at9tool aus WAV konvertiert)

### Ablauf

```bash
python tools/upscale_source.py          # src/input.jpg -> src/input_x4.png (Real-ESRGAN Hybrid)
./run_all.sh                            # Frames rendern -> DDS -> index.xml -> Vorschau -> Checks
python tools/make_icons.py              # Icons nach Image0/texture
python tools/make_sounds.py             # System-Sounds nach Image0/sound (+ WAV-Vorschau)
python tools/assemble_image0.py --image0 Image0 --template tools/PS4DynamicThemeSample/PS4DynamicThemeSample-main
python tools/build_pkg.py --image0 Image0 --cid UP9000-CUSA00000_00-KAZUJUICETHEME01 \
    --title "Juice Wrld Theme by Kazu" --provider Kazu --out out/release --sample-dds-header
```

Der Ordner `theme/` enthält die fertigen eigenen Theme-Dateien (Icons, Sounds, `theme.xml`,
`index.xml`, `param.sfo`) als Referenz.

### Wichtige Grenzen

- Frames: 1280×720, DXT1, **ohne Mipmaps**, je 460.928 Bytes. 34 Frames = 14,95 MiB < 16 MiB.
- `index.xml` braucht genau einen `<case wait="...">` pro Frame.
- Nach **jeder** Änderung eine **neue Content-ID** verwenden, sonst lässt sich das Theme
  nicht anwenden.

## Skripte

| Skript | Aufgabe |
|---|---|
| `tools/upscale_source.py` | 4× Hochskalierung (Hybrid Anime/Allgemein), Sterne zurückholen |
| `tools/render_frames.py` | 34 nahtlose Frames (Sterne, Galaxie, Planeten, Haare, Blinzeln) |
| `tools/config.py` | alle Koordinaten und Bewegungsstärken |
| `tools/masks.py`, `tools/blink.py` | Masken für Figur, Haare, Galaxie, Sterne, Augen |
| `tools/convert_dds.sh` | PNG → DXT1-DDS |
| `tools/make_index_xml.py` | Frame-Timing in `index.xml` |
| `tools/make_icons.py` | Neon-Icons im Space-Look |
| `tools/make_sounds.py` | System-Sounds + PS-ADPCM-/VAG-Encoder |
| `tools/assemble_image0.py` | Image0-Ordner zusammenstellen und prüfen |
| `tools/build_pkg.py` | `param.sfo` setzen, `.gp4` schreiben, PKG bauen |
| `tools/verify.py` | Loop-, Lock- und Größen-Checks |

## Hinweise

Fan-Projekt ohne kommerzielle Absicht. Juice WRLD und die verwendete Musik gehören den
jeweiligen Rechteinhabern. Als Fake-PKG ist das Theme nur mit GoldHEN nutzbar.
