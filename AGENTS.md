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
2. **Licht ingame zu dunkel (Feedback vom 14.12.2026):** Auf dem Screenshot ist alles dunkelblau, und weder Fahrer noch Gebäude werfen Sonnenschatten.
   - Laut Community legt BMX Streets ein eigenes globales Volume mit Nebel und Farbfilter über Mod-Maps. Die Mod „Mod Map Visual Fix“ auf mod.io schaltet genau dieses Volume ab.
   - Deshalb hat das Map-Volume jetzt Priorität 1000. Es überschreibt außerdem Farbkorrektur, Weißabgleich, Vignette, Tonemapping (ACES), den Indirect-Lighting-Controller und den Nebel (nicht volumetrisch) mit neutralen Werten.
   - Die HDRP-Werte sind sonst unverändert: Sonne 80.000 lx, HDRI-Himmel EV 14,1, feste Belichtung EV100 13,5.
   - **Testen:**
     1. Map neu bauen (Setup, Bake, Export) und ingame ansehen. Wichtig: erst schauen, wenn der Ladebalken („Checking content catalog …“) weg ist.
     2. Ist es dann noch dunkel, testweise die Tageszeit im Spiel ändern und „Mod Map Visual Fix“ ausprobieren. Ändert sich damit etwas, liegt es am Licht des Spiels.
     3. `Player.log` des Spiels lesen (unter `%USERPROFILE%\AppData\LocalLow\`, Ordner von BMX Streets). Darin nach Fehlern zu Lightmaps, Shadern oder Volumes suchen.
   - **Fallback, wenn ingame weiter keine Sonnenschatten zu sehen sind:** Menü **Option: Toggle Sun Fully Baked (fallback)**, danach neu baken und exportieren. Dann steckt das direkte Sonnenlicht samt Schatten in den Lightmaps und funktioniert auch, falls das Spiel die Map-Sonne entfernt. Der Fahrer wirft dann von dieser Sonne keinen Schatten.
   - Das Ergebnis dem Nutzer berichten und hier eintragen.
3. **Maße:** `map_scale` = 1.15 wurde aus dem Satellitenbild geschätzt (Platz ca. 28 × 32 m). Falls ingame noch zu klein oder zu groß, nur `map_scale` in `layout.json` ändern und neu generieren.

## Weitere Mods im Repo

- `mods/khe-mac2-tires/`, `mods/odyssey-aitken-seat/`, `mods/stolen-etrain-frame/`: Bike-Teile. Den Rahmen (Stolen E-Train, mint, umgekehrte Feinguss-Sattelklemme, S vorne am Steuerrohr) gibt es in zwei Geometrie-Versionen (siehe `mods/stolen-etrain-frame/README.md`). Reifen und Sattel sind an die Screenshots in ihren `references/` angepasst. Offen ist bei allen Bike-Teilen, wie BMX Streets eigene Teile lädt: Ein vorhandenes Rahmen- oder Teile-Mod von mod.io untersuchen (Bundle-Aufbau, Namen, Pivot) und das Ergebnis hier dokumentieren.
- `mods/silberhoehe-skatepark/`: zweite Map (Skatepark Silberhöhe, Halle), **dritter Entwurf**: Die Anordnung folgt dem Grundriss des Nutzers (`references/plan_owner_v2.png`, nur lokal auf dem Laptop, oben = Norden, nicht maßstabsgetreu) und den Fotos ref11 bis ref14. Die Umgebung (Gebäude, Bäume, Straßen, leerer Parkplatz) ist aus einem Satellitenbild nachgebaut (`references/sat01` bis `sat03`, nur lokal, **nie veröffentlichen**). Darauf ist noch der alte Park zu sehen, deshalb folgt der Platz selbst weiter dem Grundriss. Die Hubba geht hoch, gerade, runter und ist oben so hoch wie die Spine daneben (1,0 m). Die Bank südlich der Pool-Ostwand sitzt in einem Ausschnitt im Ostdeck. Transitions haben Rohr-Coping, Banks flache Stahlwinkel. Boden, Decks und grüne Farbe haben eigene Texturen (`generate_textures.py`, nach den Farbfotos des Nutzers). Bauen wie Bockenem, aber mit eigenem Builder (Menü **Tools → BMX Streets → Silberhoehe**). Wichtig: Zusätzlich zu `output/` die Texturen aus `mods/bockenem-skatepark/output/textures/` in denselben Ordner `Assets/SilberhoeheSkatepark/output/textures/` kopieren. Details stehen in `mods/silberhoehe-skatepark/README.md`. Der Builder ist in Unity noch nicht kompiliert worden.
- `mods/ochtersum-skatepark/`: dritte Map (Skatepark Ochtersum, Hildesheim), **erster Entwurf** des **alten Holzparks** (nicht des neuen Betonparks auf den Satellitenbildern; der KREO-DIY-Park nebenan ist nur vereinfacht in der Umgebung). Die Anordnung folgt dem Grundriss des Nutzers (`references/plan_owner_layout_nw_up.png`, nur lokal, **oben = Nordwesten** = +Z, etwa 11,5 px pro Meter) und den Fotos ref01 bis ref11. Die Umgebung ist aus Satelliten- und Schrägluftbildern nachgebaut (`references/sat01` bis `sat04`, nur lokal, **nie veröffentlichen**). `generate_park.py` nutzt die Rampen-Bausteine aus `mods/silberhoehe-skatepark/generate_park.py`. Eigene Texturen (Farben aus den Fotos gemessen): Sperrholz rotbraun, anthrazit, hellgrau und weiß, dunkle Holzlatten, warmgraues Pflaster. Links/rechts am Plateau gilt aus Sicht von jemandem, der davor steht und nach unten schaut (links = +X). Bauen wie Silberhöhe mit eigenem Builder (Menü **Tools → BMX Streets → Ochtersum**, Kommandozeile `-executeMethod Luuke42.OchtersumSkatepark.Editor.OchtersumMapBuilder.BuildAll`): `unity-package/Editor/` → `Assets/OchtersumSkatepark/Editor/`, `output/` → `Assets/OchtersumSkatepark/output/`, dazu die Texturen aus `mods/bockenem-skatepark/output/textures/` nach `Assets/OchtersumSkatepark/output/textures/` (fehlt dort eine, nimmt der Builder sie aus `Assets/BockenemSkatepark/output/textures/`). Alle Grind-Splines sind per Ray-Cast gegen die Geometrie geprüft. Offene Annahmen stehen in `mods/ochtersum-skatepark/README.md`. Der Builder ist in Unity noch nicht kompiliert worden.
- `mods/troyes-bowl-2014/`: vierte Map (**Bowl de Troyes**, Rue Fernand Giroux / Rue Coulommière, Parc des Deux Rives, Troyes, Frankreich) im Zustand **2014** (originaler Beton-Bowl von 2006 vor der Sanierung 2025), **erster Entwurf**. Grundfläche (25 × 38 m, +Z = NNO) und Umgebung (Nord-Pavillon, Rue Fernand Giroux + roter Radweg, Parc des Deux Rives, Rue Coulommière, Wohnblöcke) stammen aus OpenStreetMap (`WAY 131879420`), der Innenaufbau folgt den dokumentierten Merkmalen (zwei verbundene Halb-Bowls, zentraler Dual-Height-Spine 1,55 → 2,20 m mit 180°-Volcano-Nase & Carve-Channel, 3,00 m Vert-Wall-Extension, zweiter N-S-Spine, West-Roll-in, kleine Street-Zone im Süden; geschätzte Tiefen/Radien siehe `mods/troyes-bowl-2014/README.md`). Eigene Texturen (`generate_textures.py`): verwitterter Bowl-Beton, Deck-Platten, Wall-Akzent, roter Radweg, Champagne-Putz, Kiesweg; restliche Texturen (Asphalt, Gras, Stahl, Skybox) über Fallback aus `Assets/BockenemSkatepark/output/textures/`. Bauen per Menü **Tools → BMX Streets → Troyes Bowl 2014** oder Kommandozeile `-executeMethod Luuke42.TroyesBowl2014.Editor.TroyesBowl2014Builder.BuildAll` (`unity-package/Editor/` → `Assets/TroyesBowl2014/Editor/`, `output/` → `Assets/TroyesBowl2014/output/`). 1810 geschlossene Solids (100 % positives Volumen, `normal_agree = 1.00`) und 60 geprüfte Grind-Splines (≤ 3,69 cm). Der Builder ist in Unity noch nicht kompiliert worden.
- `mods/skaterxl-skateboard/`: MelonLoader-Mod. Details stehen in `HANDOFF_GAMING_PC.md`.
