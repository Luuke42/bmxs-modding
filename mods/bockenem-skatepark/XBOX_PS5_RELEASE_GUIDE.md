# Skatepark Bockenem — Xbox, PS5 & PC Release-Anleitung (MashBox SDK)

Diese Anleitung führt dich Schritt für Schritt durch die Veröffentlichung von **Skatepark Bockenem** auf **mod.io** für **Windows (PC), Xbox und PS5** über das offizielle **MashBox SDK**.

---

## 1. Voraussetzungen (bereits fertig eingerichtet)

- **Unity-Version:** `2022.3.62f2` *(Pflicht für BMX Streets / BMXS)*
- **Projektordner:** `C:\Users\roese\Documents\Modding\MashBoxMapsProject`
- **MashBox SDK (`com.mg.mashbox.sdk`):** installiert und einsatzbereit
- **Registriertes Map-Pack:** `Assets/Content/Map Pack Data/Bockenem Skatepark.asset`
  - **Scene:** `Assets/BockenemSkatepark/BockenemBlender.unity`
  - **In-Game Thumbnail:** `Assets/BockenemSkatepark/Bockenem Skatepark.png`
  - **Mod.io ID (`BMXS`):** `6601855` *(bereits fest in `Bockenem Skatepark.asset` eingetragen)*
  - **Inhalt (komplett in einer Map):** Haupt-Skatepark (mit korrigierten Jugendtreff-Konfetti-Fenstern) + abgeflachte, BMX-taugliche Transitions im geheimen Freibad (*Waldbad Bockenem*: Flachwasser `1,50 m / 65° / R=2,60 m`, Tiefwasser `2,35 m / 72° / R=3,40 m`, Roll-in `3,40 m`, Planschbecken `1,05 m / 60° / R=2,10 m`) + **Forest Miniramp** + AAA-Bäume.
- **Hinweis:** `Waldbad Pool` und `Forest Miniramp` sind zusätzlich als eigene Map-Packs angelegt (eigener Spawn). Das Hauptpaket `Bockenem Skatepark` (`BockenemBlender.unity`, ID `6601855`) enthält bereits alle drei Bereiche in einer Map.

---

## 2. Schritt-für-Schritt im MashBox SDK (Unity Editor)

1. **MashBox SDK öffnen**
   - In der oberen Unity-Menüleiste auf **`MashBox` → `SDK`** klicken.
2. **Zielspiel prüfen (`Setup` → `Game`)**
   - **`BMXS` (BMX Streets)** auswählen und **`Set Target`** klicken.
   - *(Prüfe, dass oben als Unity-Editor `2022.3.62f2` aktiv ist — keine Unity-6-Version.)*
3. **Bei mod.io anmelden (`Setup` → `Login`)**
   - Deine **mod.io-E-Mail-Adresse** eingeben.
   - Den per E-Mail erhaltenen **5-stelligen Security-Code** eingeben und einloggen.
4. **Map Exporter öffnen (`Map Tools` → `Map Exporter`)**
   - Links in der Pack-Liste **`Bockenem Skatepark`** auswählen.
   - Rechts prüfen:
     - **Scene:** `BockenemBlender`
     - **In-Game Thumbnail:** `Bockenem Skatepark`
     - **Validation:** `Errors=0` *(sollte bereits grün/fehlerfrei sein)*
   - Unter **Mod.io Mod IDs** → Zeile **`BMXS`**:
     - Die bestehende **Mod-ID `6601855`** ist bereits fest eingetragen (lädt ein Update hoch).
5. **Für PC + Xbox + PS5 veröffentlichen**
   - Auf **`Publish Map To BMXS Mod.io`** klicken.
   - Im Plattform-Auswahldialog alle drei Plattformen aktivieren:
     - **`Windows`** (`inbox-windows`)
     - **`Xbox`** (`inbox-xbox`)
     - **`PS5`** (`inbox-ps5`)
   - Upload starten und **Unity geöffnet lassen**, bis die Fortschrittsanzeige 100 % meldet.
   - **Automatischer Konsolen-Build:** Der MashBox-SDK-Cloud-Cooker erstellt anschließend automatisch die Xbox- und PS5-Pakete und schickt dir eine E-Mail, sobald sie auf mod.io bereitstehen.
   - Status später prüfen: **`MashBox` → `Dev` → `My Publishes`**.

---

## 3. Fertige mod.io-Metadaten (Copy & Paste)

- **Name:** `Skatepark Bockenem`
- **Summary (≤ 250 Zeichen):**
  `1:1 rebuild of the concrete skatepark next to youth centre Konfetti in Bockenem, Germany — plus the hidden Waldbad Bockenem drained outdoor pool with mellow BMX bowl transitions.`
- **Tags:** `Map`, `Skatepark`, `Real Location`, `Germany`, `Bowl`, `Pool`
- **Cover-Bild:** `C:\Users\roese\Documents\Modding\bmxs-modding\mods\bockenem-skatepark\output\hdrp_pool_verify\hdrp_bockenem_hero.png`

### Beschreibung (English — Pflicht-Credits behalten!)

```markdown
**Skatepark Bockenem** is a rebuild of the small concrete skatepark next to the youth centre "Konfetti" in Bockenem, Lower Saxony, Germany. The scale is 1:1, after an aerial image and photos of the park.

**What you can ride:**
- Roll-in bank, about 1.7 m high, with a railing on its deck
- Quarter pipe, about 1.7 m high, with steel coping and railing
- Central pyramid funbox with a hipped front, a hubba ledge (50 cm at both ends), a three-stair set and a steeper bank leading up to it
- Manual pad with steel edges and a square flat rail along the west edge
- Two red and black mobile kickers with a platform on top: one next to the roll-in, one next to the quarter
- Surroundings: the "Konfetti" building, fences, spruce and poplar trees, a basketball hoop, a table tennis table and a green bin
- Hidden drained outdoor pool ("Waldbad Bockenem") behind the west hedge with mellow BMX bowl transitions (shallow 1.50 m / 65° / R=2.60 m, deep 2.35 m / 72° / R=3.40 m, roll-in 3.40 m, kiddie bowl 1.05 m / 60° / R=2.10 m)

**Credits**
- Map, 3D models, textures and scripts: Luuke42, https://github.com/Luuke42/bmxs-modding (CC BY 4.0 — attribution to Luuke42 required)
- "Spruce tree" by Georgeous (https://sketchfab.com/intice184), https://sketchfab.com/3d-models/spruce-tree-7a5db417827244d98827459bce0cc944, licensed under CC-BY-4.0 (http://creativecommons.org/licenses/by/4.0/). Converted to OBJ, textures resized.
- "Poplar tree" by Georgeous (https://sketchfab.com/intice184), https://sketchfab.com/3d-models/poplar-tree-a5b96e45d2a3477ea46be04573abd72e, licensed under CC-BY-4.0. Converted to OBJ, textures resized.
- "Hanging Plants Pack (LODs, game-ready)" by LOLIPOP (https://sketchfab.com/lolipop_1707), https://sketchfab.com/3d-models/hanging-plants-pack-lods-game-ready-4adf9301069143ba8a855a451dc5b476, licensed under CC-BY-4.0. One LOD mesh extracted, textures resized.
- The obstacles are modelled after the real precast concrete elements in the park. This map is a fan project and is not affiliated with the manufacturer, the youth centre or the town of Bockenem.
```

### Beschreibung (Deutsch — Pflicht-Credits behalten!)

```markdown
**Skatepark Bockenem** ist ein Nachbau des kleinen Beton-Skateparks am Jugendtreff „Konfetti“ in Bockenem, Niedersachsen. Der Maßstab ist 1:1, nach einem Luftbild und Fotos des Parks.

**Was drin ist:**
- Roll-in-Bank, etwa 1,7 m hoch, mit Geländer auf dem Deck
- Quarterpipe, etwa 1,7 m hoch, mit Stahl-Coping und Geländer
- Pyramiden-Funbox in der Mitte mit abgeschrägter Front, Hubba (50 cm an beiden Enden), dreistufiger Treppe und einer steileren Bank dorthin
- Mannypad mit Stahlkanten und eine eckige Flatrail am Westrand
- Zwei rot-schwarze mobile Kicker mit Plattform: einer neben dem Roll-in, einer neben der Quarter
- Umgebung: das Gebäude „Konfetti“, Zäune, Fichten und Pappeln, ein Basketballkorb, eine Tischtennisplatte und eine Biotonne
- Geheimes abgelassenes Freibad („Waldbad Bockenem“) mit flacheren, BMX-tauglichen Bowl-Transitions (Flachwasser 1,50 m / 65° / R=2,60 m, Tiefwasser 2,35 m / 72° / R=3,40 m, Roll-in 3,40 m, Planschbecken 1,05 m / 60° / R=2,10 m)

**Credits:** siehe englischer Abschnitt oben. Die Fichten-, Pappel- und Efeu-Modelle stehen unter CC-BY-4.0 — die Namensnennung muss in der veröffentlichten Beschreibung bleiben.
```
