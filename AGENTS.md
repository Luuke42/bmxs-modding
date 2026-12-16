# Anweisungen für Agents (Unity-PC / Gaming-PC)

Dieses Repo (`Luuke42/bmxs-modding`) enthält offen lizenzierte Mods für **BMX Streets**. Hauptprojekt ist die Map **Skatepark Bockenem** (`mods/bockenem-skatepark/`). Die Datei wird automatisch von Coding-Agents gelesen (Claude Code über `CLAUDE.md`, Antigravity/Codex über `AGENTS.md`).

## Arbeitsweise auf diesem PC

- **In kleinen Schritten arbeiten.** Nie viele große Dateien oder Bilder gleichzeitig öffnen (`viewer/index.html` ist ca. 6 MB, `output/*.obj` mehrere MB). Der Nutzer hat erlebt, dass zu viel parallele Last den PC und T3 Code abstürzen lässt.
- Die Geometrie wird **nur in Python erzeugt** (`generate_park.py`). In Unity nichts von Hand verschieben, sonst geht es beim nächsten Generieren verloren. Änderungen kommen in `layout.json` bzw. in den Generator.
- Nach jeder Änderung: committen und nach `origin` (`https://github.com/Luuke42/bmxs-modding`) pushen.
- **Referenzfotos nie committen.** Die Bilder in `mods/*/references/` bleiben lokal (`.gitignore`), auch die eigenen Fotos des Nutzers, Satellitenbilder und Google-Bilder (Maps, Street View). Sie gehören Dritten oder sind privat. Nur die README dort wird veröffentlicht. Credits stehen in `CREDITS.md` und in `mods/<map>/MAP_DESCRIPTION.md`.

- **Historie am 15.12.2026 neu geschrieben** (alte Referenzfotos entfernt). Ein älterer Klon darf weder `git pull` noch `git push` machen, sonst kommen die Fotos zurück. Stattdessen einmalig: lokale Änderungen sichern, dann `git fetch origin` und `git reset --hard origin/main`.

## Koordinaten (wichtig, nicht „reparieren“)

- `layout.json`: echte Meter, **+X = Osten (Jugendtreff Konfetti), +Z = Norden (Roll-in, Flatrail), −Z = Süden (Quarter, Mannypad), −X = Westen (Street-Line)**. Das ist genau die Unity-Weltkoordinate.
- `map_scale` (aktuell 1.15) skaliert den ganzen prozeduralen Park. Objekte unter `extras` (Populär-Kicker 1,25 m breit, 1,10 m hoch, 2,70 m lang, Basketballkorb, Tischtennisplatte, Biotonne) behalten ihre echte Größe.
- Die exportierten `.obj`/`.glb` sind **absichtlich an X gespiegelt**, weil Unity beim Import X negiert. Nicht zurückdrehen: Sonst ist die Map ingame seitenverkehrt (das war der Fehler vor Commit `c325aed`).
- Alle Rampen müssen **geschlossene Körper mit nach außen zeigenden Dreiecken** sein, sonst sind sie in BMX Streets unfahrbar und flackern. Prüfen: signiertes Volumen jeder Gruppe > 0.

## Map bauen und ins Spiel bringen

Voraussetzung: Unity **2022.3.5f1** mit einem **HDRP**-Projekt (exakt die Engine-Version von BMX Streets). Den Projektpfad beim Nutzer erfragen, falls unbekannt.

1. `git pull`
2. *(Nur wenn Python-Dateien oder `layout.json` geändert wurden)* im Ordner `mods/bockenem-skatepark/`:
   ```
   python generate_park.py
   python -c "import convert_foliage as c; c.write_placements_json(c.OUT_DIR)"
   python ../../tools/build_viewer.py
   ```
3. In das Unity-Projekt kopieren (bestehende Dateien überschreiben):
   - `mods/bockenem-skatepark/unity-package/Editor/` → `Assets/BockenemSkatepark/Editor/`
   - `mods/bockenem-skatepark/output/` → `Assets/BockenemSkatepark/output/`
4. Bauen, entweder per Menü **Tools → BMX Streets → Build All (Setup + Bake + Export)** oder per Kommandozeile (Unity-Editor vorher schließen):
   ```
   "<Unity 2022.3.5f1>\Editor\Unity.exe" -batchmode -projectPath "<HDRP-Projekt>" -executeMethod Luuke42.BockenemSkatepark.Editor.BockenemMapBuilder.BuildAll -logFile bockenem_build.log -quit
   ```
   Danach `bockenem_build.log` auf `[BockenemMapBuilder]`-Zeilen und Fehler prüfen.
5. `<HDRP-Projekt>/Exports/BockenemSkatepark/Skatepark Bockenem` (ohne Endung) und `Skatepark Bockenem.png` nach `%USERPROFILE%\Documents\BMX Streets\Maps\` kopieren.
6. BMX Streets starten, Map laden und die Test-Checkliste unten abarbeiten.

Einzelne Menüpunkte: `1. Setup Bockenem Scene`, `2. Bake Realistic Lighting`, `3. Export BMX Streets Map Bundle`, `Fix Lighting & Exposure (current scene)`, `Rebuild Grind Colliders (current scene)`.

## Test-Checkliste ingame (Stand nach Feedback vom 14.12.2026)

- [ ] Steht man vor dem Roll-in mit dem Konfetti links, kommen nacheinander Roll-in → Pyra → Quarter sowie Flatrail → Mannypad.
- [ ] Spawn ist im Flat zwischen Street-Line und Pyra, nicht am Fuß der Quarter.
- [ ] Quarter, Roll-in, Hubba und die Schräge neben dem Hubba sind fahrbar und flackern nicht.
- [ ] Platz rechteckig, Obstacles parallel zum Rand, Rasenstreifen um den Platz.
- [ ] Roter Populär-Kicker steht westlich neben dem Roll-in, Low-End nach Westen.
- [ ] Ein zweiter rot-schwarzer Kicker steht genauso westlich neben der Quarter, Low-End nach Westen. Beide haben einen roten Rahmen und eine schwarze Fahrfläche, unten an der Auffahrt eine leichte Rundung und oben eine Plattform (etwa 0,76 m). Sie sind etwa 1,10 m hoch, also knapp zwei Drittel der Quarter.
- [ ] Das Geländer der Quarter ist etwa 1,08 m hoch, mit Pfosten an den Ecken und in der Mitte, drei Querstangen und Stäben im Abstand von etwa 12 cm.
- [ ] Basketballkorb an der Nordkante zwischen Flatrail und Roll-in.
- [ ] Hinter dem Roll-in rechts (Nordosten) führt ein Weg an der Tischtennisplatte vorbei durch ein Tor im Zaun.
- [ ] Biotonne steht direkt am Ostrand neben der Pyra.
- [ ] Flatrail und Mannypad stehen nah am Westrand (gegenüber vom Konfetti), etwa 2 m vom Rand.
- [ ] Hinter der Quarter ist noch ein Stück Platz (etwa 2,3 m), dann 2 m Rasen, dann die Bäume, dahinter wieder Rasen.
- [ ] Die Hubba ist an beiden Enden 50 cm hoch, ihre Schrägen sind flacher als die Banks daneben.
- [ ] Das Bodenblech der Pyra läuft auch um die beiden Ecken in Richtung Flatrail und Mannypad.
- [ ] Die Schräge hinter der Hubba, die zur Treppe führt, ist höher und steiler als die Nord-Bank der Pyra.
- [ ] Die Rampen haben die neue Betontextur (hell, leicht wolkig, Poren, keine Fuge). Dazu `output/textures/` neu kopieren, auch für Silberhöhe.
- [ ] **Licht:** Sonne wirft Schatten, Himmel ist die Wolken-Skybox, keine Über- oder Unterbelichtung. Falls ingame keine Sonnenschatten zu sehen sind, obwohl es in Unity passt: Vermutlich ersetzt das Spiel das Map-Licht. Das untersuchen und dem Nutzer berichten.
- [ ] **Grinds:** Flatrail, Mannypad-Kanten, Hubba und Coping grindbar?

## Offene Punkte

1. **Grinds (ungeklärt):** BMX Streets dokumentiert nicht, wie Mod-Maps Grind-Kanten markieren. Aktuell legt der Builder dünne `CapsuleCollider` entlang `output/grind_splines.json` an (`Bockenem_GrindEdges`). Falls das nicht reicht:
   - eine Map mit funktionierenden Rails von mod.io laden, z. B. „Skate 3 Art Gallery (Working rails)“, oder die Map „Chelmski spot“ nehmen (Unity-2022.3.5f1-Scene-AssetBundle ohne Endung in `Documents\BMX Streets\Maps\`),
   - das Bundle mit UnityPy (`pip install UnityPy`) oder AssetRipper öffnen und Layer, Tags, Komponenten und Namen der Rail-Objekte auslesen,
   - `GrindLayerName` bzw. den Builder entsprechend anpassen.
2. **Licht ingame zu dunkel (Ursache & Fix vom 16.12.2026):**
   - Die bisherige feste Belichtung (`FixedExposureEV100 = 13.5`, `SunLux = 80.000`, `ACES`-Tonemapping) war 2–3 Blendenstufen zu dunkel – besonders, weil BMX Streets beim Laden von Mod-Maps das Sonnenlicht oft durch ein eigenes, deutlich dunkleres Time-of-Day-Licht ersetzt oder dimmt, während unser Volume die Kamera hart auf `EV100 = 13.5` festgenagelt hat.
   - **Geändert in allen 4 Buildern** (`Bockenem`, `Silberhöhe`, `Ochtersum`, `Troyes Bowl 2014`):
     - `Exposure.mode = Automatic` mit sicheren Grenzen `limitMin = 6.5`, `limitMax = 11.8`, `compensation = +0.6` (passt sich automatisch an, egal ob BMX Streets unsere Sonne behält oder sein eigenes Licht nutzt).
     - `SunLux = 25.000` explizit mit `SetIntensity(SunLux, LightUnit.Lux)`, `SkyExposureEV = 12.8`, `Tonemapping = Neutral` (kein dunkler ACES-Schatten-Crush), `IndirectDiffuse = 1.6`, `VolumePriority = 10000`.
   - **Testen auf dem Gaming-PC:**
     1. `git pull`, Builder-`.cs` ins Unity-Projekt kopieren, Map neu bauen (`Build All` oder `Fix Lighting & Exposure` → neu baken → neu exportieren).
     2. Wichtig: Beim Testen **BMX Streets frisch starten** und direkt die Map laden (BMX Streets hat einen bekannten Map-Wechsel-Bug, bei dem das Licht dunkel/kaputt bleibt, wenn man vorher auf einer anderen Map war).
     3. Falls es im **Unity-Editor** hell ist, aber **ingame** trotzdem noch dunkel bleibt: „Mod Map Visual Fix“ (mod.io) testen bzw. **Option: Toggle Sun Fully Baked (fallback)** aktivieren, neu baken und `Player.log` auf Volume-/Lightmap-Fehler prüfen.
3. **Maße:** `map_scale` = 1.15 wurde aus dem Satellitenbild geschätzt (Platz ca. 28 × 32 m). Falls ingame noch zu klein oder zu groß, nur `map_scale` in `layout.json` ändern und neu generieren.

## Weitere Mods im Repo

- `mods/khe-mac2-tires/`, `mods/odyssey-aitken-seat/`, `mods/stolen-etrain-frame/`: Bike-Teile. Den Rahmen (Stolen E-Train, mint, umgekehrte Feinguss-Sattelklemme, S vorne am Steuerrohr) gibt es in zwei Geometrie-Versionen (siehe `mods/stolen-etrain-frame/README.md`). Reifen und Sattel sind an die Screenshots in ihren `references/` angepasst. Offen ist bei allen Bike-Teilen, wie BMX Streets eigene Teile lädt: Ein vorhandenes Rahmen- oder Teile-Mod von mod.io untersuchen (Bundle-Aufbau, Namen, Pivot) und das Ergebnis hier dokumentieren.
- `mods/silberhoehe-skatepark/`: zweite Map (Skatepark Silberhöhe, Halle), **dritter Entwurf**: Die Anordnung folgt dem Grundriss des Nutzers (`references/plan_owner_v2.png`, nur lokal auf dem Laptop, oben = Norden, nicht maßstabsgetreu) und den Fotos ref11 bis ref14. Die Umgebung (Gebäude, Bäume, Straßen, leerer Parkplatz) ist aus einem Satellitenbild nachgebaut (`references/sat01` bis `sat03`, nur lokal, **nie veröffentlichen**). Darauf ist noch der alte Park zu sehen, deshalb folgt der Platz selbst weiter dem Grundriss. Die Hubba geht hoch, gerade, runter und ist oben so hoch wie die Spine daneben (1,0 m). Die Bank südlich der Pool-Ostwand sitzt in einem Ausschnitt im Ostdeck. Transitions haben Rohr-Coping, Banks flache Stahlwinkel. Boden, Decks und grüne Farbe haben eigene Texturen (`generate_textures.py`, nach den Farbfotos des Nutzers). Bauen wie Bockenem, aber mit eigenem Builder (Menü **Tools → BMX Streets → Silberhoehe**). Wichtig: Zusätzlich zu `output/` die Texturen aus `mods/bockenem-skatepark/output/textures/` in denselben Ordner `Assets/SilberhoeheSkatepark/output/textures/` kopieren. Details stehen in `mods/silberhoehe-skatepark/README.md`. Der Builder ist in Unity noch nicht kompiliert worden.
- `mods/ochtersum-skatepark/`: dritte Map (Skatepark Ochtersum, Hildesheim), **erster Entwurf** des **alten Holzparks** (nicht des neuen Betonparks auf den Satellitenbildern; der KREO-DIY-Park nebenan ist nur vereinfacht in der Umgebung). Die Anordnung folgt dem Grundriss des Nutzers (`references/plan_owner_layout_nw_up.png`, nur lokal, **oben = Nordwesten** = +Z, etwa 11,5 px pro Meter) und den Fotos ref01 bis ref11. Die Umgebung ist aus Satelliten- und Schrägluftbildern nachgebaut (`references/sat01` bis `sat04`, nur lokal, **nie veröffentlichen**). `generate_park.py` nutzt die Rampen-Bausteine aus `mods/silberhoehe-skatepark/generate_park.py`. Eigene Texturen (Farben aus den Fotos gemessen): Sperrholz rotbraun, anthrazit, hellgrau und weiß, dunkle Holzlatten, warmgraues Pflaster. Links/rechts am Plateau gilt aus Sicht von jemandem, der davor steht und nach unten schaut (links = +X). Bauen wie Silberhöhe mit eigenem Builder (Menü **Tools → BMX Streets → Ochtersum**, Kommandozeile `-executeMethod Luuke42.OchtersumSkatepark.Editor.OchtersumMapBuilder.BuildAll`): `unity-package/Editor/` → `Assets/OchtersumSkatepark/Editor/`, `output/` → `Assets/OchtersumSkatepark/output/`, dazu die Texturen aus `mods/bockenem-skatepark/output/textures/` nach `Assets/OchtersumSkatepark/output/textures/` (fehlt dort eine, nimmt der Builder sie aus `Assets/BockenemSkatepark/output/textures/`). Alle Grind-Splines sind per Ray-Cast gegen die Geometrie geprüft. Offene Annahmen stehen in `mods/ochtersum-skatepark/README.md`. Der Builder ist in Unity noch nicht kompiliert worden.
- `mods/troyes-bowl-2014/`: vierte Map (**Bowl de Troyes 2014 + Skatepark de La Chapelle-Saint-Luc** direkt nebeneinander über zwei Beton-Verbindungswege). 1:1 nach den 7 Bodenfotos und 2 Satellitenbildern des Nutzers (alle nur lokal, nie committen) sowie OpenStreetMap (`WAY 131879420` & `WAY 434862561`) aufgebaut: Troyes Bowl 2014 (zwei U-förmige versenkte Halb-Bowls + durchgehender Dual-Height-Spine `1,35 → 1,75 m`, 45°-Einzug auf breites Ost-Deck mit 3 Sitzblöcken & erhöhter Quarter, Außen-Roll-in → Box-Quarter → freistehende konische Beton-Vert-Wand, 90°-Eck-Bank, erhöhter Street-Plaza `y=0,65 m`, 4 parallele Bahnen am Nord-Drop: Ost-Hubba, paralleles Doppel-Vierkant-Rail über 5 Stufen, abgeknickter West-Hubba mit rostigem Stahlwinkel, Poller, Grashügel & 2014er Umgebung) sowie links daneben La Chapelle-Saint-Luc im exakten 9-Eck-Zuschnitt mit 3 gestuften Ebenen (`y = 2,15 m → 1,65 m → 0,85 m`): tieferes breites Ende (`0,85 m`) mit zentraler Quarter + Schrägen links/rechts + Betonbank oben drauf + großer Eck-Hip rechts, Drop-Bank & 4 Stufen mit korallenrotem und grauem Hubba, korallenrotem Long-Ledge + Gap-Block, 3 cremefarbenen Pflanzkästen mit Baum, drittem Nord-Red-Block, Durchfahrt zum Nord-Verbindungsweg & Corten-Laternen. 12 fotokalibrierte PBR-Textursets (`generate_textures.py`, Übersicht in `output/textures_preview.png`), Rest per Fallback aus `Assets/BockenemSkatepark/output/textures/`. Alle Solids 100 % vol > 0 (`normal_agree = 1.00`), 96 geprüfte Grind-Splines (≤ 0,01 cm). Bauen per Menü **Tools → BMX Streets → Troyes Bowl 2014** oder `-executeMethod Luuke42.TroyesBowl2014.Editor.TroyesBowl2014Builder.BuildAll`. Der Builder ist in Unity noch nicht kompiliert worden.
- `mods/skaterxl-skateboard/`: MelonLoader-Mod. Details stehen in `HANDOFF_GAMING_PC.md`.
