# Anweisungen für Agents (Unity-PC / Gaming-PC)

Dieses Repo (`Luuke42/bmxs-modding`) enthält offen lizenzierte Mods für **BMX Streets**. Hauptprojekt ist die Map **Skatepark Bockenem** (`mods/bockenem-skatepark/`). Die Datei wird automatisch von Coding-Agents gelesen (Claude Code über `CLAUDE.md`, Antigravity/Codex über `AGENTS.md`).

## Arbeitsweise auf diesem PC

- **KEINE Trick-Displays im Browsergame (`play/`):** Niemals Trick-Banner (`#trickBanner`), Trick-Namen-Einblendungen oder Combo-Lines (`#comboLine`) über dem Gameplay anzeigen – weder auf Desktop noch auf Mobil (auf Mobil verdeckt der Text sonst die Bildmitte).
- **Versionsnummer immer nennen:** Bei jeder Änderung an `bmxs-modding` die Version in `version.json`, `index.html` und `play/index.html` hochzählen und in der Antwort angeben.
- **In kleinen Schritten arbeiten.** Nie viele große Dateien oder Bilder gleichzeitig öffnen (`viewer/index.html` ist ca. 6 MB, `output/*.obj` mehrere MB). Der Nutzer hat erlebt, dass zu viel parallele Last den PC und T3 Code abstürzen lässt.
- Die Geometrie wird **nur in Python erzeugt** (`generate_park.py`). In Unity nichts von Hand verschieben, sonst geht es beim nächsten Generieren verloren. Änderungen kommen in `layout.json` bzw. in den Generator.
- Nach jeder Änderung: committen und nach `origin` (`https://github.com/Luuke42/bmxs-modding`) pushen.
- **Git-Identität IMMER `Luuke42`:** Jeder Commit und Push in diesem Repository MUSS ausschließlich unter `user.name = Luuke42` und `user.email = 319476619+Luuke42@users.noreply.github.com` erfolgen (`git config --local user.name "Luuke42"` und `git config --local user.email "319476619+Luuke42@users.noreply.github.com"`). Niemals andere globale Namen/E-Mails verwenden!
- **Referenzfotos nie committen.** Die Bilder in `mods/*/references/` bleiben lokal (`.gitignore`), auch die eigenen Fotos des Nutzers, Satellitenbilder und Google-Bilder (Maps, Street View). Sie gehören Dritten oder sind privat. Nur die README dort wird veröffentlicht. Credits stehen in `CREDITS.md` und in `mods/<map>/MAP_DESCRIPTION.md`.

- **Historie neu geschrieben** (alte Referenzfotos entfernt & komplette Commit-Historie auf `Luuke42` umgeschrieben). Ein älterer Klon darf weder `git pull` noch `git push` machen. Stattdessen einmalig: lokale Änderungen sichern, dann `git fetch origin` und `git reset --hard origin/main`, und lokal `git config --local user.name "Luuke42"` + `git config --local user.email "319476619+Luuke42@users.noreply.github.com"` setzen.

## Koordinaten (wichtig, nicht „reparieren“)

- `layout.json`: echte Meter, **+X = Osten (Jugendtreff Konfetti), +Z = Norden (Roll-in, Flatrail), −Z = Süden (Quarter, Mannypad), −X = Westen (Street-Line)**. Das ist genau die Unity-Weltkoordinate.
- `map_scale` (aktuell 1.15) skaliert den ganzen prozeduralen Park. Objekte unter `extras` (Populär-Kicker 1,25 m breit, 1,10 m hoch, 2,70 m lang, Basketballkorb, Tischtennisplatte, Biotonne) behalten ihre echte Größe.
- Die exportierten `.obj`/`.glb` sind **absichtlich an X gespiegelt**, weil Unity beim Import X negiert. Nicht zurückdrehen: Sonst ist die Map ingame seitenverkehrt (das war der Fehler vor Commit `c325aed`).
- Alle Rampen müssen **geschlossene Körper mit nach außen zeigenden Dreiecken** sein, sonst sind sie in BMX Streets unfahrbar und flackern. Prüfen: signiertes Volumen jeder Gruppe > 0.

## Map bauen und ins Spiel bringen

Voraussetzung auf dem Gaming-PC:
- **Unity `2022.3.62f2`** (exakte Engine-Version von BMX Streets lt. `BMX Streets_Data\globalgamemanagers`) mit **HDRP `14.0.12`** und **Addressables `1.22.3`**.
  - Pfad auf diesem PC: `C:\Program Files\Unity 2022.3.62f2\Editor\Unity.exe`
  - Bestehendes HDRP-Projekt auf diesem PC: `C:\Users\roese\Documents\Modding\UnityBockenemBuild`
- **KRITISCH — Color Space MUSS `Linear` sein (`m_ActiveColorSpace: 1` in `ProjectSettings\ProjectSettings.asset`)!** Im Gamma-Modus (`0`) bricht HDRP ab und sRGB-Texturen/Lightmaps werden kalt grau-blau.
- **Fertige Builds im Repo (`builds/`):**
  - `builds/Maps/<MapOrdner>/` → nach `%USERPROFILE%\Documents\BMX Streets\Maps\<MapOrdner>\` kopieren.
  - `builds/Customization/Luuke42Parts/` → nach `%USERPROFILE%\Documents\BMX Streets\Customization\Luuke42Parts\` **und** `<BMX Streets>\BMX Streets_Data\StreamingAssets\Addressables\Customization\Local Customs\luuke42parts\` kopieren.

### Neu bauen (alle 6 Skateparks + Bike-Parts)

1. `git fetch origin` und `git reset --hard origin/main` (oder `git pull`), lokal `user.name = Luuke42` & `user.email = 319476619+Luuke42@users.noreply.github.com` sicherstellen.
2. *(Nur wenn Python-Dateien oder `layout.json` geändert wurden)* im jeweiligen Map-Ordner `mods/<map>/`:
   ```
   python generate_park.py
   python -c "import convert_foliage as c; c.write_placements_json(c.OUT_DIR)"
   python ../../tools/build_viewer.py
   ```
3. Assets & Editor-Skripte ins Unity-Projekt kopieren (`mods/<map>/unity-package/Editor/` + `output/`, `mods/stolen-etrain-frame/output/` + `mods/khe-mac2-tires/output/` → `Assets/Luuke42Parts/`, sowie `tools/AllMapsBatchExport.cs` & `tools/BikePartsAddressablesExport.cs`).
4. Batch-Build per Kommandozeile (Unity-Editor vorher schließen; **ohne `-nographics`**):
   - **Alle 6 Maps (5 Outdoor-Parks mit Linear HDRP `PhysicallyBasedSky` + `100.000 Lux` 6100 K Realtime-Sonne + `Fixed EV 12.85` + `ACES` + `SSAO`, sowie `Harzroll BMX Halle` mit 23 Realtime-Innenlichtern & Indoor-HDRI):**
     ```powershell
     "C:\Program Files\Unity 2022.3.62f2\Editor\Unity.exe" -batchmode -quit -projectPath "C:\Users\roese\Documents\Modding\UnityBockenemBuild" -executeMethod Luuke42.BatchExport.Editor.AllMapsBatchExport.BuildAllSixMaps -logFile unity_build_all6.log
     ```
   - **Rahmen (`Stolen E-Train` v1 & v2) + Reifen (`KHE MAC2+` Blackwall & Tanwall) als Unity Addressables:**
     ```powershell
     "C:\Program Files\Unity 2022.3.62f2\Editor\Unity.exe" -batchmode -quit -projectPath "C:\Users\roese\Documents\Modding\UnityBockenemBuild" -executeMethod Luuke42.Parts.Editor.BikePartsAddressablesExport.BuildBikeParts -logFile unity_build_parts.log
     ```
5. Exportierte Bundles aus `<HDRP-Projekt>\Exports\` nach `%USERPROFILE%\Documents\BMX Streets\Maps\` bzw. `Customization\Luuke42Parts\` (+ `StreamingAssets\Addressables\Customization\Local Customs\luuke42parts\`) kopieren.
6. BMX Streets **frisch starten** und testen.

*(Hinweis zum Inspizieren fremder BMX-Streets-Bundles ohne Python: Unity `2022.3.62f2` bringt `WebExtract.exe` und `binary2text.exe` unter `C:\Program Files\Unity 2022.3.62f2\Editor\Data\Tools\` mit.)*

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

1. **Grind-Splines für Rails / Ledges / Copings (Unity-PC-Aufgabe):**
   - Alle 4 Maps exportieren bereits exakte 3D-Koordinaten (`p0`, `p1`, `id`, `type`) jeder Grind-Kante in `output/grind_splines.json` (inkl. aktuellem `map_scale`).
   - Alle 4 Builder (`CreateGrindColliders()`) hängen jetzt automatisch an jedes Grind-Objekt:
     - einen `CapsuleCollider`,
     - eine `UnityEngine.Splines.SplineContainer`-Komponente (sobald `com.unity.splines` im Unity-Projekt installiert ist) **oder** `Dreamteck.Splines.SplineComputer` (sobald Dreamteck installiert ist),
     - Layer `Grind` bzw. `Grindable` (falls in Unity angelegt) sowie Tag `Grind_Metal` / `Grind_Concrete` / `Grind` (falls im TagManager angelegt).
   - **Auf dem Unity-PC prüfen & final verdrahten:**
     1. Eine funktionierende mod.io-Map mit grindbaren Rails (z. B. `Chelmski spot` oder „Skate 3 Art Gallery (Working rails)“ in `Documents\BMX Streets\Maps\`) mit `UnityPy` (`pip install UnityPy`) oder `AssetRipper` öffnen **oder** die BMX-Streets-Spiel-Metadaten prüfen.
     2. Exakten **Komponenten-/Script-Namen (inkl. GUID)**, **Layer-Index/Name** und **Tag** der Rail-Splines auslesen (z. B. `UnityEngine.Splines.SplineContainer`, `Dreamteck.Splines.SplineComputer`, Mash/Volution `GrindSpline`-Component oder spezieller Layer/Tag).
     3. Falls BMX Streets eine eigene Komponente/GUID oder ein bestimmtes Spline-Paket braucht: das Paket bzw. die Stub-Komponente im Unity-Projekt ergänzen und `TryAttachGrindSplineComponent()` / `GrindLayerName` / `TryAssignGrindTag()` in allen 4 Buildern entsprechend anpassen — **keine Splines manuell in Unity ziehen**, alle Koordinaten kommen automatisch aus `output/grind_splines.json`!
2. **Belichtung, Texturschärfe, Bäume & Skalierung (Update vom 16.12.2026):**
   - **Belichtung** (`Automatic [6.5..11.8] +0.6`, `SunLux = 25000`, `Neutral` Tonemap, `VolumePriority = 10000`) wurde ingame als gut bestätigt. Zusätzlich wurden `profile.Add(t, false)`, `VisualEnvironment.skyAmbientMode = Dynamic`, `indirectDiffuseLightingMultiplier = 1.15` sowie eine neutralere Tageslicht-Skybox (`bockenem_skybox.png`) gesetzt, um den starken Blaustich in Schatten zu beseitigen.
   - **Texturschärfe & HDRP-Materialien (alle 4 Builder):** Albedo/Normal/MaskMap erhalten jetzt `anisoLevel = 16`, `FilterMode.Trilinear`, `maxTextureSize = 2048`, `CompressedHQ`, realistisches Meter-Tiling (keine 4–11 m gedehnten Kacheln mehr) und `HDMaterial.ValidateMaterial(mat)`. Bockenem-Asphalt/Beton und Troyes-Beton wurden auf feinkörnige Texturen ohne riesige weiche Wolken/Normal-Wellen umgestellt.
   - **Bockenem-Bäume entfernt:** `SpawnSketchfabFoliage()` wurde aus `OchtersumMapBuilder.cs`, `SilberhoeheMapBuilder.cs` und `TroyesBowl2014Builder.cs` entfernt (bleibt nur in `BockenemMapBuilder.cs`), damit keine Bockenem-Bäume mehr im Ochtersum-Plateau, in Silberhöhe oder in Troyes spawnen.
   - **Silberhöhe:** `SharedTexDir`-Fallback (`Assets/BockenemSkatepark/output/textures`) + Fallback-Farben im Builder ergänzt (keine weißen Texturen mehr!) und Map auf `map_scale = 1.35` hochskaliert (inkl. UVs, Splines, Spawn).
   - **Ochtersum:** Auf `map_scale = 1.2` hochskaliert; Lücke an der Plateau-Bank geschlossen (Bank endet flacher auf 0,58 m → flache Plattform → kleine 32-cm-Stufe auf das normale 0,90-m-Plateau).
   - **Troyes Bowl 2014:** Auf `map_scale = 1.2` hochskaliert; Spine-Richtung korrigiert (links/hinten hoch mit Coping 1,65 m, rechts/vorne flacher mit schmaler 0,70-m-Plattform ohne Coping auf 0,65 m, nahtlos C1-übergehend in den erhöhten Street-Boden); alle Quarters/Bowl-Ecken von 10 auf 18 Segmente + `smooth_curved_normals` geglättet.
3. **Maße:** `map_scale` = 1.15 wurde aus dem Satellitenbild geschätzt (Platz ca. 28 × 32 m). Falls ingame noch zu klein oder zu groß, nur `map_scale` in `layout.json` ändern und neu generieren.

## Weitere Mods im Repo

- `mods/khe-mac2-tires/`, `mods/odyssey-aitken-seat/`, `mods/stolen-etrain-frame/`: Bike-Teile. Den Rahmen (Stolen E-Train, mint, umgekehrte Feinguss-Sattelklemme, S vorne am Steuerrohr) gibt es in zwei Geometrie-Versionen (siehe `mods/stolen-etrain-frame/README.md`). **BMX-Streets-Format geklärt & gebaut (`tools/BikePartsAddressablesExport.cs` → `builds/Customization/Luuke42Parts/`):** BMX Streets lädt Custom-Parts über Unity **Addressables** (`catalog_<mod>.json` + `.hash` + `.bundle`s + `*_icons_assets_all.bundle`) ohne eigene `MonoBehaviour`-Skripte. Reifen: `BMX_Tire_<Brand>_<Model>_<Color>` (Pivot `(0,0,0)`, X = Achse, Y/Z = Rad-Ebene, 20"-Außenradius `0,2687 m`). Rahmen: `BMX_Frame_<Brand>_<Model>_<Color>` (1:1 Meter, Pivot `(0,0,0)` = Steuerrohr-Mitte, Steuerrohr senkrecht entlang `+Y`, 10 Child-Anker: `Headset_Anchor`, `Forks_Anchor`, `BB_Anchor`, `SeatClamp_Anchor`, `SeatPost_Anchor`, `RearWheel_Anchor` inkl. `Rear_Left/Right_Peg_Anchor` & `Rear_Left/Right_HubGuard_Anchor`).
- `mods/silberhoehe-skatepark/`: zweite Map (Skatepark Silberhöhe, Halle), **dritter Entwurf**: Die Anordnung folgt dem Grundriss des Nutzers (`references/plan_owner_v2.png`, nur lokal auf dem Laptop, oben = Norden, nicht maßstabsgetreu) und den Fotos ref11 bis ref14. Die Umgebung (Gebäude, Bäume, Straßen, leerer Parkplatz) ist aus einem Satellitenbild nachgebaut (`references/sat01` bis `sat03`, nur lokal, **nie veröffentlichen**). Darauf ist noch der alte Park zu sehen, deshalb folgt der Platz selbst weiter dem Grundriss. Die Hubba geht hoch, gerade, runter und ist oben so hoch wie die Spine daneben (1,0 m). Die Bank südlich der Pool-Ostwand sitzt in einem Ausschnitt im Ostdeck. Transitions haben Rohr-Coping, Banks flache Stahlwinkel. Boden, Decks und grüne Farbe haben eigene Texturen (`generate_textures.py`, nach den Farbfotos des Nutzers). Bauen wie Bockenem, aber mit eigenem Builder (Menü **Tools → BMX Streets → Silberhoehe**). Wichtig: Zusätzlich zu `output/` die Texturen aus `mods/bockenem-skatepark/output/textures/` in denselben Ordner `Assets/SilberhoeheSkatepark/output/textures/` kopieren. Details stehen in `mods/silberhoehe-skatepark/README.md`. Der Builder ist in Unity noch nicht kompiliert worden.
- `mods/ochtersum-skatepark/`: dritte Map (Skatepark Ochtersum, Hildesheim), **erster Entwurf** des **alten Holzparks** (nicht des neuen Betonparks auf den Satellitenbildern; der KREO-DIY-Park nebenan ist nur vereinfacht in der Umgebung). Die Anordnung folgt dem Grundriss des Nutzers (`references/plan_owner_layout_nw_up.png`, nur lokal, **oben = Nordwesten** = +Z, etwa 11,5 px pro Meter) und den Fotos ref01 bis ref11. Die Umgebung ist aus Satelliten- und Schrägluftbildern nachgebaut (`references/sat01` bis `sat04`, nur lokal, **nie veröffentlichen**). `generate_park.py` nutzt die Rampen-Bausteine aus `mods/silberhoehe-skatepark/generate_park.py`. Eigene Texturen (Farben aus den Fotos gemessen): Sperrholz rotbraun, anthrazit, hellgrau und weiß, dunkle Holzlatten, warmgraues Pflaster. Links/rechts am Plateau gilt aus Sicht von jemandem, der davor steht und nach unten schaut (links = +X). Bauen wie Silberhöhe mit eigenem Builder (Menü **Tools → BMX Streets → Ochtersum**, Kommandozeile `-executeMethod Luuke42.OchtersumSkatepark.Editor.OchtersumMapBuilder.BuildAll`): `unity-package/Editor/` → `Assets/OchtersumSkatepark/Editor/`, `output/` → `Assets/OchtersumSkatepark/output/`, dazu die Texturen aus `mods/bockenem-skatepark/output/textures/` nach `Assets/OchtersumSkatepark/output/textures/` (fehlt dort eine, nimmt der Builder sie aus `Assets/BockenemSkatepark/output/textures/`). Alle Grind-Splines sind per Ray-Cast gegen die Geometrie geprüft. Offene Annahmen stehen in `mods/ochtersum-skatepark/README.md`. Der Builder ist in Unity noch nicht kompiliert worden.
- `mods/troyes-bowl-2014/`: vierte Map (**Bowl de Troyes 2014 + Skatepark de La Chapelle-Saint-Luc** direkt nebeneinander über zwei Beton-Verbindungswege). 1:1 nach den 7 Bodenfotos und 2 Satellitenbildern des Nutzers (alle nur lokal, nie committen) sowie OpenStreetMap (`WAY 131879420` & `WAY 434862561`) aufgebaut. Bauen per Menü **Tools → BMX Streets → Troyes Bowl 2014** oder `-executeMethod Luuke42.TroyesBowl2014.Editor.TroyesBowl2014Builder.BuildAll`.
- `mods/harzroll-bmx-halle/`: fünfte Map (**Harzroll BMX Halle, Halberstadt** -- komplett geschlossene **Indoor-BMX-Halle**, `30,0 × 14,5 m`, skaliert mit `map_scale = 1.15` → `34,5 × 16,7 m`). Eigenständige 1024px-HDRP-PBR-Texturen (kein Bockenem-Textur-Fallback nötig): Birken-Sperrholz, Hallenboden, Backsteinwände, satiniertes emissives Profilglas-Fensterband, abgehängte weiße Decke mit 18 leuchtenden Deckenstrahlern, Foampit mit optisch einsinkbaren 3D-Schaumstoffwürfeln (ohne Collider über abgesenktem Boden), hohe Vert-Extension, lange Nordwand-Quarter mit orangefarbener Rückwand, Boxjump + Spine, A-Frame + Holz-Hubba + Manual-Pad + Flatbar, Ost-Wallride, große Quarter & breiter Roll-in. Indoor-HDRP-Beleuchtung: kein Außen-Sonnenlicht, 18 warme Deckenlichter (Mixed + Baked) + 5 kühle Nordfenster-Fills, warm-neutrales Indoor-HDRI (`harzroll_indoor_env.png`), Indoor-Auto-Exposure `[4.0..9.5 EV]`, Box-Reflection-Probe & 3-Ebenen-Light-Probes. Bauen per Menü **Tools → BMX Streets → Harzroll Halle → Build All** (`unity-package/Editor/` → `Assets/HarzrollBMXHalle/Editor/`, `output/` → `Assets/HarzrollBMXHalle/output/`, CLI `-executeMethod Luuke42.HarzrollBMXHalle.Editor.HarzrollMapBuilder.BuildAll`).
- `mods/garden-miniramp/`: sechste Map (**Garden Miniramp** -- fiktive Backyard-Waldrand-Map, `map_scale = 1.15`). Dunkle Holz-Miniramp (`15,0 m` breit wie Ochtersum, aber höher: `2,36 m` hoch), mit **Spine** (+ Rücklauf-Quarter auf der Rückseite), **Subbox** (`3,39 m` oben) auf derselben Seite, rustikalem **Holzgeländer** & seitlicher Holztreppe, auf grünem Rasen neben einem **2-stöckigen Einfamilienhaus mit Holzverkleidung**, Balkon & Terrasse, rundum umgeben von **82 echten 3D-Fichten & Pappeln** (`output/foliage_placements.json`, lädt automatisch aus `Assets/BockenemSkatepark/output/foliage/` oder lokal). Fotorealistische KI-generierte Holz- & Rasen-PBR-Texturen (`source_textures/` → `output/textures/`). Bauen per Menü **Tools → BMX Streets → Garden Miniramp → Build All** (`-executeMethod Luuke42.GardenMiniramp.Editor.GardenMinirampBuilder.BuildAll`).
- **Dezentes `Luuke42`-Graffiti-Stencil** (`tools/assets/luuke42_graffiti.png`, Schwarz-Weiß-Stencil ohne rote Eckpunkte): Liegt in allen 6 `output/textures/luuke42_graffiti.png` und wird von allen 6 Buildern per `PlaceLuuke42GraffitiDecal()` automatisch dezent an einer Seitenwand/Rückwand platziert.
- `mods/skaterxl-skateboard/`: MelonLoader-Mod. Details stehen in `HANDOFF_GAMING_PC.md`.
