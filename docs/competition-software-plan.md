# Turnwettkampf-Manager – Domain Research & Product Plan

Scope: grassroots German artistic gymnastics (Gerätturnen, *wettkampforientierter Breitensport*) – Landkreismeisterschaften, Gauwettkämpfe/Gaufinals and similar entry-level events.
Programs: **P-Stufen (Pflicht) for male and female**, **Kür modifiziert (LK 1–4) for female** (and male as an option).

Research status: November 2026. Sources at the end. Wherever this says *"configurable"*, the reason is that the rule differs between Landesturnverbände, Gaue and individual Ausschreibungen.

---

## 0. Decisions (14 Nov 2026)

| Topic | Decision |
|---|---|
| Region | **Augsburg**: Bayerischer Turnverband (BTV), Turnbezirk Schwaben, **Turngau Augsburg**, Landkreis Augsburg. Reference event: **Landkreismeisterschaft Gerätturnen weiblich 2026** (section 1.11) |
| Formats | Individual **and** team |
| Men's Kür modifiziert | Not needed at the start (men's P-Stufen still in the data model) |
| Judge input | **One device per judge** (tablet, phone or PC) |
| Hosting | **Containers**: run locally in the gym now, hostable online later with the same images |
| Registration import | No GymNet/Excel samples → **registration happens in the app** (club portal + organiser entry). CSV import is only a fallback |
| Tie-break / rounding / vault | My recommendation, below |
| Corrections after publishing | D1 of the apparatus, Kampfrichtereinsatzleitung, Schiedsgericht. Not the Wettkampfleitung. Reason required, audited |
| E tolerance warning | Marks differ by more than 0.5 (per competition). A warning only; never blocks D1 |
| E-deduction input | 0.00–10.00 in 0.05 steps |
| Boden music upload | mp3/wav/m4a, checked by content, max. 15 MB |
| Seeing other marks | D1 sees every mark at once; every other seat only after giving its own E-mark |
| Not started on an apparatus | Counts nothing; the result row still counts as finished. No confirmed score at all → not listed |

**Recommendations for question 5:**

- **Ties: "Gleicher Platz für gleiche Leistung."** Equal totals share the place and the next place is skipped (1, 1, 3). This is the general rule in German Gerätturnen (e.g. Thüringer Wettkampfregeln) and fits grassroots events: both gymnasts get the medal. Where a single winner is unavoidable (the Landkreismeisterin trophy, the last qualifying place), the software **flags the tie to the Wettkampfleitung**. A tie-break chain can optionally be configured per competition (e.g. higher sum of E-Notes, then the best single apparatus score). It is off by default, because no Ausschreibung I found defines one.
- **Numbers: never use floats.** Store all values as integer thousandths (13.200 → `13200`), or as `Decimal`/`NUMERIC(6,3)`. Deductions come in 0.1 steps and E-averages are means of 2 values, so official scores land on 0.05 multiples and need no rounding. If a mean does not divide evenly (rare panel sizes), round half-up to 0.001 at the E-Note. The all-around total is the plain sum of the apparatus Endnoten. Show **3 decimals** (e.g. `13,200`), as is usual on German result lists; 2 decimals is a per-competition setting.
- **P-vault: best of the two vaults counts.** The Augsburg LKM requires *two identical* P vaults. For Kür the Ausschreibung says "der bessere Sprung kommt in die Wertung", and the DTB KM rules say the same. Using "best Endnote" for P keeps one rule for everything. "Average of both" stays available as a per-competition setting. *Please confirm with the Turngau, because "Regeln des Turngaues Augsburg" apply.*

---

## 1. Domain summary

### 1.1 Competition levels

| Level | Typical organiser | Typical format | Notes |
|---|---|---|---|
| Landkreismeisterschaft / Landkreissportfest | Host club + Sportkreis (e.g. BLSV) | Individual, Vierkampf, classes by Jahrgang | Often a "Neutral" contest (max P3/P4) next to the championship contest (P1–P9) |
| Gauwettkampf / Gaufinale / Gauentscheid | Turngau (part of a Landesturnverband) | Individual and/or team | First qualifying level; top N advance |
| Bezirksfinale | several Gaue together | same as Gau | Top N advance |
| Landesfinale | Landesturnverband | same | e.g. STB P-Stufen ends here |

The software is meant for the first two rows, but the same model covers Bezirk/Land.

### 1.2 Programs

| Program | Gender | Levels | Rule source (2026) |
|---|---|---|---|
| P-Stufen (Pflicht) | m + w | P1 (easiest) to P9 (hardest) | DTB Aufgabenbuch 2015 + Klarstellungen (w: 2019, AK40+: 2025) |
| Kür modifiziert (KM) | w | LK1 (hardest) to LK4 (easiest) | DTB-Arbeitshilfe GTw KM 2026 + CdP 2025–2028 |
| Kür modifiziert (KM) | m | LK1 to LK4 | DTB-Arbeitshilfe GTm KM 2026 + CdP 2025–2028 |

**Important rule:** a gymnast may not start in P-Stufen *and* LK in the same season (STB Ausschreibungen 2025).

**Rule changes ahead:**
- The DTB is revising the **P-Stufen program**: presentation in January 2027, publication planned for 2027 (kari-turnen.de names 01.01.2027). The current program stays valid until then.
- Some Landesverbände already have their own P versions (e.g. Thüringen, valid from 01.07.2026).
- The KM Arbeitshilfen are reissued **every year** (valid 01.01.–31.12.).

→ **Rulesets must be versioned data, not hard-coded logic.**

### 1.3 Apparatus

| Gender | Olympic order | Notes for grassroots |
|---|---|---|
| m | Boden, Pauschenpferd, Ringe, Sprung, Barren, Reck | Young AKs do a 4-Kampf (no Pauschenpferd, no Ringe) or a 5-Kampf (no Pauschenpferd). Landkreis events often run Sprung, Barren, Reck, Boden only |
| w | Sprung, Stufenbarren, Balken, Boden | **P2–P6 are performed on the Reck (high bar), P7–P9 on the Stufenbarren** → the "bars" apparatus is the same scoring slot but a different device |

Equipment heights depend on the P-level (e.g. Sprung P6 Sprungtisch 1.10 m, P7 1.20 m, P8/P9 1.25 m (w)). This is useful as an info hint for the Gerätebetreuer, but not essential.

### 1.4 Competition classes (Wettkampfklassen)

Each Ausschreibung defines classes. Real examples:

**STB Mannschaft P-Stufen weiblich 2025**

| WK-Nr | Class | Jahrgang | Max P |
|---|---|---|---|
| 21908 | E-Jugend 7–9 J. | 2016–2018 | P5 |
| 21910 | D-Jugend 10–11 J. | 2014–2015 | P6 |
| 21912 | C-Jugend 12–13 J. | 2012–2013 | P7 |
| 21900 | offene Klasse | 2013 and older | P9 |

Team: up to 10 registered, **8 compete, 5 per apparatus, best 3 count**.

**STB Einzel P-Stufen männlich 2025**

| WK-Nr | AK | Max P | Mehrkampf |
|---|---|---|---|
| 21707 | AK 7 | P4 | 4-Kampf without Pauschenpferd and Ringe |
| 21708/09 | AK 8, AK 9 | P5 | 4-Kampf without Pauschenpferd and Ringe |
| 21710/11 | AK 10, AK 11 | P6 | 5-Kampf without Pauschenpferd |
| 21712/13 | AK 12, AK 13 | P7 | 6-Kampf |
| 21714 | AK 14+ | P9 | 6-Kampf |

**Landkreissportfest Ebersberg 2024 (BTV)**: individual Vierkampf. Classes go in 2-year Jahrgang steps with Jugend letters F, E, D, C, B, A, Tu. The "Neutral" contest is capped at P3/P4, the "Landkreismeister/in" contest allows P1–P9. **If a class has fewer than 4 entries, it is merged with the neighbouring classes.**

Patterns the model must support:
- A class is defined by gender, program, an age range (Jahrgang or AK) and a min/max level.
- The **gymnast chooses the P-level per apparatus** within the class range. Because the D-Note equals the P-level, a higher level means a higher possible score.
- The set of apparatus (4-, 5- or 6-Kampf) varies per class.
- Classes can be merged when there are too few entries.
- No starting in a higher age class. A minimum age applies (e.g. Jahrgang 2019 and younger may not start).

### 1.5 Scoring – P-Stufen (m + w)

```
D-Note   = P-level value (P5 → 5.00)  − W.d.E. deductions (missing/replaced elements)
E-Note   = 10.00 − average of the E-judges' total deductions
Endnote  = D + E − neutral deductions          (max = 10 + P, e.g. P7 → 17.00)
```

- **W.d.E.** (Wert des Elements): an element that is not shown loses its value from the D-Note. A required element replaced by a different one costs W.d.E. **+ 0.5 P.**
- Element assistance by the coach: no execution deductions for that element (the element-specific rules still apply).
- **Sprung:** typically two vaults. Under the Wechselprinzip the second vault may be a different P-level on the same device (e.g. P5 → P6). Some vaults have "alternativ" variants. *Which vault counts (best, or average) → configurable, default best.*
- The Aufgabenbuch contains *all* deductions. No other deductions apply.
- From P5 on, Boden is performed with music.

### 1.6 Scoring – Kür modifiziert weiblich (Arbeitshilfe 2026)

```
SW (Schwierigkeitswert) = 2 × sum(values of the counting elements)
D-Note  = SW + KA (Kompositionsanforderungen)
E-Note  = 10.00 − mean E-deduction (execution + artistry)
Endnote = D + E − neutral deductions
```

| | LK1 | LK2 | LK3 | LK4 |
|---|---|---|---|---|
| Counting elements (hardest + dismount) | 7 + 1 | 6 + 1 | 6 + 1 | 5 + 1 |
| Minimum number of elements (short exercise) | 8 | 7 | 7 | 6 |
| Allowed element sources | CdP, NE | CdP, NE | CdP, NE | CdP, NE, TE |

- Element values: TE 0.00 (LK4 only), NE 0.05, A 0.10, B 0.20, C 0.30, D 0.40, E–I 0.50 → then **×2**.
- KA: 5 per apparatus per LK, 0.50 each → max 2.50 (Stufenbarren, Balken, Boden).
- Short exercise: **1.00 neutral deduction per missing element**. If no element is shown: 10.00.
- Sprung: D = vault value (CdP table/NE) **+ 1.50 for groups 1–5**. **2 vaults, the higher Endnote counts.** A third run-up costs −1.00. An invalid vault scores 0.00.
- Deduction scale: 0.1 / 0.3 / 0.5 / 1.0.
- Behaviour/equipment deductions are set by D1/D2, e.g. 0.30 for incorrect clothing, 1.00 from the team score for a wrong start order, 0.50 for incorrect mat use.

### 1.7 Scoring – Kür modifiziert männlich (Arbeitshilfe 2026)

| | LK1 | LK2 | LK3 | LK4 (AK60+/70+) |
|---|---|---|---|---|
| Elements | 7 + Abgang | 6 + Abgang | 5 + Abgang | 5/4 + Abgang |
| Element values | NE 0.00, A 0.20, B 0.40, C 0.60, D+ 0.80 | same | same | TE 0.00, NE 0.30, A 0.50, B 0.70, C 0.90, D+ 1.10 |
| Element groups (EG I–III, Boden I–IV) | 0.50 each (min. A-Teil) | 0.50 each (min. NE) | 0.50 each (min. NE) | none |
| EG IV dismount (not Boden) | value of the dismount: NE 0, A 0.2, B 0.4, C 0.6, D+ 0.8 | same | same | – |

- Missing element or dismount: 1.00 nA each. No recognised element at all: Endnote 0.00.
- Standbonus +0.10 for a stuck landing (not on Pauschenpferd). No connection bonus.
- **Sprung: 2 vaults, the higher Endnote counts. D × 1.5 unless the gymnast falls.**
- **E-Note averaging: 4 judges → mean of the middle two. 3 judges → mean of the two closest. 2 judges → mean of both.**
- Boden: in LK1/2 all four corners must be used (otherwise 0.30 nA). Using the same diagonal more than twice in a row costs 0.30 nA.

### 1.8 Judging panel (Kampfgericht)

The panel size depends on how many judges are available (example from the Arbeitshilfe):

| Judges per apparatus | D-panel | E-panel |
|---|---|---|
| 5 | D1, D2 | E1–E4 (E1 = D1 and D2 jointly) |
| 4 | D1, D2 | E1–E4 (E1 = D1, E2 = D2) |
| 3 | D1, D2 | E1, E2 (E1 = D1 and D2 jointly) |
| 2 | D1, D2 | E1 = D1, E2 = D2 |

At Gau and Landkreis level, **2 judges per apparatus** (D1/E1 + D2/E2) is very common.

- **D1** leads the apparatus panel. D1 gives the start signal, sets the neutral deductions and is **responsible for the correct Endnote**.
- E-judges work independently and **hand in only the sum of their deductions**.
- Assistants: timer (Balken/Boden duration, 30 s start window), line judges (Boden), **secretary** (enters and displays the score together with D1).
- **Kampfrichtereinsatzleitung** (head judge): assigns judges and decides on written inquiries together with D1. Video is not admissible as evidence.
- Clubs must bring judges: e.g. 1 per team (D-Lizenz) or 1–2 per AK (STB), 1 per 8 female / per 4 male gymnasts (Landkreis Ebersberg). Without the required judge, the club's gymnasts compete **außer Konkurrenz**. Bundesebene requires a B-Lizenz.

### 1.9 Team scoring

The general pattern is **N : M : K** = gymnasts in the team : gymnasts per apparatus : scores counted per apparatus.
Examples: STB P weiblich 8:5:3 (10 registered), DTB 6:3:3 or 6:4:3.
- The line-up per apparatus is announced to the Wettkampfleitung before the competition starts.
- Uniform leotards are required (otherwise 1.00 from one gymnast's Endnote).
- No moving gymnasts between a club's teams after the Gau stage.

### 1.10 Organisation & admin

- Registration usually comes through **GymNet** (DTB) at Gau level and above, or through an Excel Meldebogen at Landkreis level.
- Riegen (squads), Durchgänge (rounds) and Olympic rotation. Riegenführer: 1 per 10 gymnasts. Einturnzeit (warm-up): Sprung 3 vaults, Stufenbarren 50 s, Balken/Boden 30 s (KM w).
- Awards: a certificate for everyone, medals for places 1–3 per class.
- Qualification: top N per class to the next level (e.g. STB w team top 3, m individual top 6 / top 10).
- Data protection: results may be published with name, Jahrgang and club.

### 1.11 Reference event: Landkreismeisterschaft Gerätturnen weiblich, Landkreis Augsburg

The 2026 edition is on 21 Nov 2026 in Untermeitingen (organiser: Landkreis Augsburg, host club: SV Untermeitingen, technical lead: Turngau Augsburg). In 2025 it had **251 gymnasts aged 4–29**: 70 in LK4, 25 in LK3, the rest mostly P-Stufen. It is a realistic sizing target and the **acceptance test fixture** for Phase 1.

**P-Stufen classes (one Jahrgang each, Vierkampf Sprung / Reck / Balken / Boden):**

| WK | Age | Jahrgang | Sprung | Reck, Balken, Boden |
|---|---|---|---|---|
| W 20 | 5 | 2021 and younger | P1, S2–S3 | P1–P3 |
| W 21 | 6 | 2020 | P1, S2–S3 | P1–P3 |
| W 22 | 7 | 2019 | P1, S2–S4, P5B | P1–P5 |
| W 23 | 8 | 2018 | P1, S2–S4, P5B, P6 | P1–P6 |
| W 24 | 9 | 2017 | S2–S4, P5B, P6–P7 | P2–P7 |
| W 25 | 10 | 2016 | S3–S4, P5B, P6–P8 | P3–P8 |
| W 26 | 11 | 2015 | S4, P5B, P6–P9 | P4–P9 |

**Kür modifiziert classes:**

| WK | Level | Jahrgang | Title |
|---|---|---|---|
| WK 30–33 | LK4 | 2015–13 / 2012–11 / 2010–09 / 2008+ | – |
| WK 34–37 | LK3 | 2017–14 / 2013–11 / 2010–09 / 2008+ | **Landkreissiegerin** = highest score across LK3 |
| WK 39–41 | LK2 | 2017–14 / 2013–11 / 2010+ | – |
| WK 44–46 | LK1 | 2017–14 / 2013–11 / 2010+ | **Landkreismeisterin** = highest score across LK1 |

**What this means for the software:**
- **Minimum *and* maximum level per class and apparatus** (W 26: P4–P9). The allowed range can also differ per apparatus (Sprung differs from the others).
- **A custom vault catalogue.** Turngau-specific vaults **S2, S3, S4** sit next to DTB vaults, along with variants **P5 B, P8 A/B, P9 A/B**. Each entry needs its own code, label, D-value, equipment note and allowed classes. *The D-values of the S vaults come from the Turngau Augsburg rules (open question).*
- **The vault rule differs by program.** P: "zwei **gleiche** Sprünge". Kür: two different vaults over the same height, the better one counts.
- **Bars device by level:** P1–P5 Reck only, P6 Reck *or* Stufenbarren (gymnast's choice), P7+ Stufenbarren. In LK4, Reck is allowed too.
- **Cross-class titles:** "highest all-around score across classes X…Y". If the title level is empty, **it moves automatically to the next occupied level**.
- **Ruleset per competition:** this Ausschreibung references *Arbeitshilfe 2025 + NE-Liste 01/2025*, not 2026. So the ruleset is selected per competition, and older versions stay available.
- **Eligibility:** main residence and club in Landkreis Augsburg (a declaration checkbox). The gymnast must start "in the same or a higher class than in the current season" (a warning, checked against her results earlier in the season if they are in the system).
- **Judges:** **1 judge per 5 gymnasts per club**. Each is registered with their area (P or LK), license and **one apparatus they don't want to judge**. Up to 2 judges per club can be scheduled for an extra Durchgang.
- **Boden music:** clubs currently upload files named `Verein_Nachname_Vorname` to a file share. → The software takes the music upload with the registration and **plays it at the Boden station** when the gymnast is called.
- **Awards:** trophy for Meisterin and Siegerin, places 1–3 per class get awards plus a certificate, everyone gets a certificate.
- **Schiedsgericht** (appeals panel) is provided by the Turngau → needs a role with correction rights.

**Other formats in the region:**
- **Turngau Augsburg team competition:** in 2026, 365 gymnasts, 76 teams, 8 classes (Mering).
- **BTV Schwaben Bezirksmannschaftsmeisterschaft w 2026:** **6 : 5 : 4** (max 6 gymnasts, 5 per apparatus, 4 count), max 3 teams per Gau, classes merged when fewer than 3 teams.
- **BTV Schwaben Bezirkseinzelmeisterschaft w 2026:** Pokal = KM LK3/LK2/LK1 by age group. 2 judges per class. Classes merged when fewer than 3 entries ("into the next higher age class").
- Merge thresholds differ between events (Ebersberg < 4, Schwaben < 3), so they are configurable.
- The Bezirk levels also run the **DTB AK program (Talentiade, AK 6–11)** and **Kür laut CdP**. This is out of scope for now, but the ruleset model should not block it.

---

## 2. What the software must cover

### 2.1 Before the competition

1. **Competition setup:** name, date, level (Landkreis/Gau/…), organiser, venue, **ruleset version**, apparatus available.
2. **Class designer:** WK-Nr, gender, program (P/LK), age range (Jahrgang or AK), min/max level, apparatus list, individual/team, team mode N:M:K, min. entries + merge rule, "Neutral"/außer Konkurrenz flag. Start from **templates** ("STB Mannschaft P w 2025", "Einzel P m AK-Klassen", …) so organisers don't build classes from scratch.
3. **Registration in the app (club portal):** the organiser opens registration with a deadline. Each club's Meldeverantwortliche logs in through an invite link and enters gymnasts (name, Jahrgang, gender, class, declared levels), **uploads Boden music** (auto-named `Verein_Nachname_Vorname`) and registers judges (area P/LK, license, apparatus they don't want). The organiser sees the live entry count and judge-quota status per club, can add late entries ("vereinzelte Nachmeldungen") and can export a club invoice/fee list. Gymnasts are kept across competitions, so next season's registration is just "tick who starts". **Bulk import from Excel** (.xlsx with Vorname, Nachname, Jahrgang, Wettkampfklasse; optional Verein and one column per apparatus for the P-levels; downloadable template). A file with any invalid row imports nothing; already registered gymnasts are skipped.
4. **Eligibility checks** (warnings, D1/Wettkampfleitung can override): Jahrgang fits the class, level within the class range, no P+LK in the same season, team size, missing judge for the club.
5. **Declared level per apparatus** (P-level or LK) per gymnast, changeable until the start, plus team line-up per apparatus.
6. **Judges:** list with license level and club. Mark the club's judge obligation as fulfilled or not. **Panel assignment** per apparatus and Durchgang with roles D1/D2/E1–E4.
7. **Riegen & rotation:** auto-build Riegen (by class/club, max size), assign a start apparatus, Olympic rotation per gender, time plan per Durchgang, start numbers.
8. **Printouts:** start lists, Riegen cards, **judge sheets per apparatus/Riege** (paper fallback), registration confirmation.

### 2.2 During the competition – the judging flow ("easy judging")

Core principle: **each judge enters one number on their own device; the system does the maths; D1 confirms.**

0. **Seat login without accounts:** judges are volunteers, so nobody should need a password. The Kampfrichtereinsatzleitung prints a **QR code + short PIN per seat** ("Balken – E2 – Durchgang 1"). The judge scans it with any phone, tablet or PC browser and is bound to that seat and role for the Durchgang. Re-seating is a single click for the Einsatzleitung. This reuses the existing PIN-based auth idea.
1. Apparatus view: the queue of the current Riege in start order. The next gymnast shows with name, start number, class and declared level, all **pushed live** to every seat at that apparatus (WebSocket/SSE), so all judges always see the same gymnast.
2. **E-judge screen:** one large number pad for the deduction total (0.1 steps; 0.05 where needed). Submit, done. No sight of other judges' values before submitting.
3. **D1 screen:**
   - **P-Stufen:** D pre-filled with the P-value. Quick buttons for W.d.E. (−element value, +0.5 for a replacement). Change the P-level if the gymnast performed a different one.
   - **KM:** either enter the D directly, or use the **D-calculator** (tap element values A/B/C…, KA checkboxes or EG checkboxes; shows ×2 / short-exercise deductions automatically).
   - **Sprung:** two attempts, each with its own vault/level and D. The best is picked automatically. Run-up counter (third run-up −1.00).
   - Neutral deductions as buttons (Linie 0.1/0.3, Zeit, Kurzübung 1.0 per element, Mattenlage 0.5, Kleidung 0.3, Vorstellen 0.3, …) from the ruleset.
   - The E-average is computed live (correct rule for 2/3/4 judges and gender). A **tolerance warning** appears when E-values differ too much, so D1 can discuss before confirming.
   - **Confirm** → the score is published.
4. **Fallback mode – secretary entry:** a keyboard-only fast entry from the paper judge sheets (start no. → D, E1…E4, nA), for gyms without tablets.
5. **Corrections:** after publishing, only D1 + Kampfrichtereinsatzleitung can change a score. Every change is logged (who, when, old and new value, reason, e.g. "schriftliche Anfrage").
6. **Status board** for the Wettkampfleitung: which apparatus is done, which gymnasts are missing, running time vs. plan.
7. **Live results:** scoreboard/beamer view per apparatus and per class, plus a read-only public page (QR code in the hall).
8. **Boden music player:** when D1 gives the start signal at Boden, the registered music for that gymnast plays from the Boden device or the hall PC.
9. **Hosting with containers, the same images for local and online:**
   - *Local (now):* `docker compose up` on a laptop + a dedicated Wi-Fi router. No internet needed. Judges' devices join that Wi-Fi.
   - *Online (later):* the same compose file on a VPS with ACME certificates (already prepared: `SITE_ADDRESS` in the [Caddyfile](../Caddyfile)).
   - **HTTPS in the gym is the practical trap:** Caddy's internal CA makes every judge's phone show a certificate warning. Options were: (a) a real domain with a DNS-challenge certificate that points to the laptop's LAN IP (best UX), (b) installing the root CA on club-owned tablets, or (c) plain HTTP on an isolated hall network. **Decided 2026-11-16: (a) real domain + HTTPS, and live updates by WebSocket; the hall network is sufficient.**
   - Devices tolerate short Wi-Fi drops: input is queued locally and re-sent, and the server de-duplicates by an idempotency key.
   - **Backups during the event:** **decided 2026-11-16: the laptop's own disk is enough** (Postgres WAL archive in `./backups/`, the append-only journal, and the "export competition" JSON). No USB rotation.

### 2.3 After the competition

1. **Rankings** per class: all-around total, apparatus scores. Ties handled according to the configurable tie-break.
2. **Team ranking** with N:M:K counting, showing which scores counted.
3. **Qualification list** (top N per class) as an export for the next level.
4. **Certificates** (Urkunden) printed onto **pre-printed forms**: only the text (Vorname, Nachname, Verein, Jahrgang, Wettkampfklasse, Platz, Punkte, Wettkampf, Datum) at configurable mm positions, with a calibration page for a test print. All gymnasts or only places 1–N; only from final results unless provisional printing is chosen.
5. **Exports:** results list as **Excel** (one sheet per class: Platz, Startnummer, Name, Jahrgang, Verein, Klasse, apparatus scores, Gesamt, Status), result PDFs, and later a GymNet/Turnverband format.
6. **Archive:** the competition is frozen together with the ruleset version used, so it can still be reproduced after rules change.

---

## 3. Rule engine design

Rules are **data**, versioned per season and federation. Scoring formulas are pure functions in the backend (single source of truth). The frontend shows previews but never decides the official score.

```yaml
ruleset:
  id: dtb-2026
  valid: 2026-01-01..2026-12-31
  programs:
    - code: P_W
      gender: F
      levels: [P1..P9]
      d_note: { type: fixed_by_level, value: "level_number" }   # P5 -> 5.00
      e_note: { max: 10.0, averaging: drop_high_low_if_4 }
      apparatus_variants:
        - { slot: BARS, device: Reck, levels: [P2..P6] }
        - { slot: BARS, device: Stufenbarren, levels: [P7..P9] }
      vault: { attempts: 2, counts: best }
      neutral_deductions: [linie_0.1, linie_0.3, zeit_0.1, ...]
    - code: KM_W
      gender: F
      levels: [LK1, LK2, LK3, LK4]
      d_note:
        type: sw_plus_ka
        element_values: { TE: 0.0, NE: 0.05, A: 0.1, B: 0.2, C: 0.3, D: 0.4, E+: 0.5 }
        sw_multiplier: 2
        counting: { LK1: 7+1, LK2: 6+1, LK3: 6+1, LK4: 5+1 }
        ka: { count: 5, value: 0.5 }
        short_exercise: { min: {LK1: 8, LK2: 7, LK3: 7, LK4: 6}, per_missing: 1.0, none: 10.0 }
      vault: { attempts: 2, counts: best_endnote, bonus_groups_1_5: 1.5 }
    - code: KM_M
      e_note: { averaging: { 4: middle_two, 3: closest_two, 2: mean } }
      vault: { attempts: 2, counts: best_endnote, d_multiplier: 1.5, unless: fall }
      # ...
```

The **competition-level config** (from the Ausschreibung) sits on top: classes, team mode, tie-break, rounding, qualification places, judge obligations.

---

## 4. Gap analysis against the current code

Written against the original club-league code (`/api/`, `#/liga`), which was removed on 2026-11-24 once the competition workflow replaced it.

| Area | Current state | Needed |
|---|---|---|
| Competition | `name`, `date`, `active` (`tournament/models.py`) | level, organiser, venue, **ruleset version**, Durchgänge, status |
| Classes | only `Gymnast.competition_class` string | `CompetitionClass` entity (section 2.1.2) |
| Entry | Gymnast belongs directly to a Team | `Entry` = gymnast × class with start no., declared level **per apparatus**, a.K. flag. Team is optional |
| Team | `Team.gymnastIds` | `TeamEntry` with class, members and **line-up per apparatus** |
| Score | one row: `d_note`, `e_note`, `neutral` | `Performance` (entry × apparatus × attempt) + `JudgeMark` rows (judge, role, value) + computed D/E/Endnote + status (draft → submitted → approved → published → corrected) + audit log |
| Apparatus | fixed enum. Female set lacks Reck | apparatus **slot** + **device**, defined per gender and per level in the ruleset |
| Judges | `User` + `UserContextRole(apparatus)` | `Judge` (license level, club) + `PanelAssignment` (apparatus, Durchgang, role D1/D2/E1–E4) |
| Squads | `Squad.starting_apparatus` | Riege with ordered start list, Durchgang, rotation plan |
| Number type | scores are `Float` columns / JS `number` | integer thousandths or `NUMERIC(6,3)`. Floats produce ties that aren't ties (0.1 + 0.2 ≠ 0.3) |
| Vaults | none | vault catalogue per ruleset (DTB + Turngau "S" vaults, A/B variants) and 2 attempts per performance |
| E-averaging | `services/scoringLogic.ts`: 3 judges → mean of all 3, logic lives in the frontend | rule from the ruleset (men: two closest), computed in the backend |
| P scoring | `Startwert − deductions` (`P_DEFAULTS` 11…19 in `constants.ts`) | D = P − W.d.E., E = 10 − avg. E-deductions (result is the same, but D and E must be stored separately for result lists and corrections) |
| KM scoring | `D + E − neutral` with D typed in | optional D-calculator, vault rules, short exercise |
| Roles | ADMIN, JUDGE, COACH | + Wettkampfleitung, Kampfrichtereinsatzleitung, D1, E-judge, secretary, public viewer |

---

## 5. Roadmap

Acceptance target for Phase 1: **replay the Landkreismeisterschaft Augsburg 2026 setup** (classes W20–W26, WK30–46, ~250 gymnasts, 4 apparatus, several Durchgänge) end-to-end. A realistic live pilot is a smaller club or Gau event in spring 2027, then **LKM 2027**. The 2026 LKM is on 21 Nov, one week away, which is too soon.

**Phase 0 – Foundations (refactor before building features)**
- Switch scores to exact decimals. Move all scoring into the backend (pure functions + unit tests from the rule examples in sections 1.5–1.7)
- Versioned ruleset model: programs, levels, apparatus slots/devices, vault catalogue, deduction buttons
- Data model per section 4 (Competition, CompetitionClass, Entry, Performance, JudgeMark, Panel)
- DB migrations (Alembic) and a seed for "DTB 2026 + Turngau Augsburg 2026"

**Phase 1 – Individual competition, female P + Kür modifiziert (the LKM format)**
- Competition + class designer with min/max level per apparatus. Template "LKM Augsburg"
- Club portal: registration, music upload, judge registration, quota check. Organiser late entries
- Riegen/Durchgänge/rotation, start lists, printable judge sheets (paper fallback)
- Seat login via QR/PIN. E-judge pad. D1 screen for P (W.d.E. buttons) and KM (direct D entry first). Vault with 2 attempts + catalogue. Neutral-deduction buttons. Live push to the panel
- D1 confirm → publish. Corrections by D1/Schiedsgericht with an audit log
- Rankings per class with shared places. Cross-class titles (Meisterin/Siegerin with fallback). Result PDFs, certificates, medal list
- Local compose deployment + HTTPS with a real domain (backups stay on the laptop)

**Phase 2 – Teams (Gau team competition, Bezirk 6:5:4)**
- Team entries, N:M:K counting with "counted" markers, line-up per apparatus before the start
- Class merging (threshold per competition), qualification lists for the next level

**Phase 3 – Kür comfort & men**
- KM_W D-calculator (SW ×2, KA checklist, short exercise automatically)
- Men's P-Stufen classes/templates (4/5/6-Kampf), men's rotation
- *Optional:* KM_M (SW table per LK, EG, Standbonus, vault ×1.5, "closest two" averaging)

**Phase 4 – Comfort & online**
- Scoreboard/beamer mode, public live-results page (QR in the hall)
- Online hosting profile, season history (supports the "same or higher class" check)
- **Ruleset update for the revised DTB P-Stufen program (2027)**

---

## 6. Open questions (best answered by the Turngau Augsburg technical lead)

1. **"Regeln des Turngaues Augsburg":** is there a written document? In particular the **D-values of the Turngau vaults S2, S3, S4** (and P5 B), and whether the two P vaults count as best or average.
2. **Turngau Augsburg team competition:** the classes and the N:M:K mode used there (8 classes in 2026).
3. **Panel size at the LKM:** usually 2 judges per apparatus (D1/E1 + D2/E2), or more?
4. ~~**HTTPS in the hall**~~ — decided 2026-11-16: real domain with HTTPS; WebSocket push.
5. **Certificates:** layout, logos (Landkreis, host club, Turngau), sponsor lines?
6. **Result publication:** is a public live-results page wanted, or only PDFs afterwards?

---

## Sources

- Landkreis Augsburg – Ausschreibung LKM Gerätturnen weiblich 2026 – <https://www.landkreis-augsburg.de/fileadmin/user_upload/Sport/LKM_Ausschreibung_2026_Geraetturnen_edit.pdf>
- Landkreis Augsburg – Nachbericht LKM Gerätturnen weiblich 2025 – <https://www.landkreis-augsburg.de/fileadmin/user_upload/Sport/Nachbericht_LKM_Geraetturnen_weibl.pdf>
- Landkreis Augsburg – Landkreismeisterschaften – <https://www.landkreis-augsburg.de/politik-landkreis/freizeit-tourismus/sport/landkreismeisterschaften/>
- BTV Turnbezirk Schwaben – Bezirksmeisterschaften Gerätturnen weiblich 2026 – <https://schwaben.btv-turnen.de/regionen/schwaben/aktuelles/2026/2026_ausschreibung_bzm_geraet_wbl_korrigiert.pdf>
- BTV Turnbezirk Schwaben – Bezirksmannschaftsmeisterschaft weiblich 2026 – <https://btv-turnen.de/regionen/schwaben/aktuelles/2026/Bezirksmannschaftsmeisterschaft%20weiblich%202026%20%C3%9Cberarbeitet.pdf>
- TSC Mering – Turngau Augsburg team competition report 2026 – <https://tsc-mering.de/category/turnen/geraeteturnen/>
- Thüringer TV – Wettkampfregeln Gerätturnen (tie rule "gleicher Platz für gleiche Leistung") – <https://www.thueringerturnverband.de/files/Sportwelt/Wettkampfsportarten/Geraetturnen/Dokumente/Wettkampfregeln%20GT.pdf>
- STB Ausschreibung Mannschaft P-Stufen weiblich 2025 – <https://www.turngau-hohenzollern.de/fileadmin/Microsites/Turngau_Hohenzollern/2025_Ausschreibung_Mannschaft__P-Stufen_weiblich_08_01_25.pdf>
- STB Ausschreibung Einzel P-Stufen männlich 2025 – <https://www.turngau-hohenzollern.de/fileadmin/Microsites/Turngau_Hohenzollern/2025_Ausschreibung_Einzel_P-Stufen_m%C3%A4nnlich.pdf>
- Landkreissportfest Ebersberg 2024 Gerätturnen (BTV) – <https://btv-turnen.de/regionen/oberbayern/wendelstein/w_ass_termine/w_ass_24_termine/2024-07-13_ausschreibung_ldkrs-sportfest-ebe_ger%C3%A4tturnen.pdf>
- DTB Leitfaden 2026 GTw Breitensport – <https://www.dtb.de/fileadmin/user_upload/dtb.de/2024/Wettkampfsport/Wettkampfsport_im_DTB/Ger%C3%A4tturnen/Dokumente/Breitensport/2026_Leitfaden_DTB_GTw-Breitensport.pdf>
- DTB-Arbeitshilfe Kür modifiziert LK1–4 weiblich 2026 – <https://www.kari-turnen.de/Wertungsvorschriften/Frauen/Downloads/01_DTB-Arbeitshilfe_Gtw_KuerMod_2026.pdf>
- DTB-Arbeitshilfe Kür modifiziert LK1–4 männlich 2026 – <https://www.dtb.de/fileadmin/user_upload/dtb.de/2024/Wettkampfsport/Wettkampfsport_im_DTB/Ger%C3%A4tturnen/Dokumente/Breitensport/2026_Arbeitshilfen_GTm.pdf>
- DTB Aufgabenbuch 2015 GTw – Klarstellungen 2019 – <https://www.dtb.de/fileadmin/user_upload/dtb.de/Sportarten/Ger%C3%A4tturnen/2019_09_09_DTB_Gtw_AB2015_Klarstellungen2019.pdf>
- DTB Breitensport downloads – <https://www.dtb.de/geraetturnen/breitensport>
- DTB: Überarbeitung P-Stufen-Programm – <https://www.dtb.de/artikel/ueberarbeitung-p-stufen-programm>
- Thüringer Turnverband, Gerätturnen (regional P programs from 07/2026) – <https://thueringerturnverband.de/geraetturnen.html>
- Thüringer TV, Boden P-Übungen ("P4 … D-Note = 4,0 Punkte") – <https://www.thueringerturnverband.de/files/Sportwelt/Wettkampfsportarten/Geraetturnen/Dokumente/Boden_P-Uebungen_Juli_2015.pdf>
- kari-turnen.de Wertungsvorschriften (P / LK, m / w) – <https://www.kari-turnen.de/>
