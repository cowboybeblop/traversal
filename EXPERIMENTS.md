# Obsidienne — carnet d'expériences

Bot de l'arène Traversal (`traversal-arena`, SDK Rust `traversal-rust-sdk` v0.2.0).
Mesures : miroirs A/B (cap = budget de nœuds égal) et fuel A/B (fmirror/duelf :
parité de **fuel réel**, un nœud coûte selon les instructions WASM qu'il exécute).
Elo = −400·log10(1/p−1). Discipline : une idée par expérience, mesure avant merge,
aucune règle du jeu réimplémentée (tout vient du SDK vendored).

## Configurations

- `default` = v1 : négamax PVS + TT + killers + history + NMP gardé + LMR + LMP +
  futility + extension sortie +1 + quiescence (Exit/Attack, delta pruning).
- `hang=30` (v4 livrée) : + terme « pièce menacée » (un voisin ennemi adjacent
  gagnerait le combat → −30×Force).
- `blocked=140` : distance de progression mélangée à 60/40 avec un Dijkstra
  « avec obstacles » (Sentinelle adverse = mur, péages alliés) — voit les blocages.
- `ec=1` : cache d'évaluations Zobrist direct-mapped (2^18 entrées, 4 Mo),
  états terminaux exclus (score dépend du demi-coup).
- **v5 livrée : `hang=30,blocked=140,ec=1`** (`Flags::best()`).

## Coût fuel par nœud (instructions ≈ vitesse mesurée, WASI)

| spec | nœuds/s | fuel/nœud |
|---|---|---|
| default | 660 k | 23 400 (référence) |
| hang=30 | 551 k | 28 033 |
| hang=30,ec=1 | 628 k | 24 594 |
| hang=30,blocked=140 | 136 k | 113 455 |
| hang=30,blocked=140,ec=1 | 170 k | 90 530 |

⚠️ Le poids `blocked` de la session précédente (+1 300) sous-estimait le coût
réel de ~65× : blocked sans cache = 4,7× le fuel/nœud de default. Le cache
récupère −74 % du coût de hang et −25 % (à froid) de celui de blocked.
En production le cache persiste d'un coup à l'autre → encore meilleur.

## Résultats de la session (échantillons ≥ 100 parties sauf mention)

### A/B à budget de nœuds égal (cap 15 000)

- `hang=30,blocked=140` vs `hang=30` : **61V-35D-4N, +92 Elo (100 p.)**
- `hang=30` vs `default` : 51V-43D-6N, +28 Elo (100 p.)
- `hang=30,blocked=140,ec=1` vs `hang=30,blocked=140` : 3V-4D-1N (8 p., bruit)
  → le cache est transparent pour le jeu (même valeur retournée).

### A/B à parité fuel réelle (fmirror, poids mesurés ci-dessus)

- `hang=30,blocked=140,ec=1` vs `hang=30` : **55V-47D-2N, +27 Elo (104 p.)**
  (poids cache-froid → estimation basse ; production attendue meilleure)
- `hang=30,ec=1` vs `hang=30` : 32V-25D-7N, +38 Elo (64 p.)
- `hang=30,blocked=140,ec=1` vs `hang=30,ec=1` : **32V-28D-4N, +22 Elo (64 p.)**
- `blocked` seul **rejeté sans cache** : 4,7× le fuel/nœud ≈ −1 ply.

### Contre le bot de référence, mode fuel (L5 « Mont Blanc »)

- v5 `hang=30,blocked=140,ec=1` : **84V-31D-5N, +165 Elo (120 p., ~17,6 k nœuds/coup)**
- v4 `hang=30` (livraison précédente), mêmes 120 cartes : 83V-33D-4N, +157 Elo
  (~57 k nœuds/coup) → la nouvelle éval compense 3,2× moins de nœuds.
- v5 vs L1 : 8V-0D (8 p.) ; vs L3 : 7V-1D (8 p.).

### Historique (sessions précédentes, petits échantillons)

- v1 vs Mont Blanc : 42V-5D-1N, ~+437 Elo (48 p., cap 30 k) — chiffre historique
  non reproduit depuis (rebuilds successifs ~52 % sur cap 30 k) ; les A/B internes
  restent valides.
- Rejetés : support=6 (−417), aspiration (neutre, −58 fuel), hang=60 (−154),
  miroirs d'éval (score=260, race=350, sent_w=8, prog élargi), blocked sans cache.

## Décision

`hang=30,blocked=140,ec=1` retenu : à nœuds égaux c'est le meilleur terme
connu (+92), le cache le rend abordable en fuel (+27 vs v4 sur 104 p.) et le
tête-à-tête contre l'alternative « hang + cache seul » donne +22 sur 64 p.
Pas de régression vs Mont Blanc (+165 vs +157 sur 120 p. appariées).

## Validation finale (build de production)

- `wasm32-unknown-unknown` : 216 434 octets (limite 1 Mo).
- prodpath (encodage fil exact de l'arène, rejeu intégral) : déterministe.
- Fuel : 17,6 k nœuds/coup × ~90 k = 1,59 Md < budget 1,625 Md + réserve 3/16.
- Mémoire : TT 24 Mo + cache éval 4 Mo + tables ≈ 30 Mo (limite 64 Mo).

## Pistes non retenues / à creuser plus tard

- `blocked` sans cache (trop cher en fuel), `support` (dégrade), aspiration.
- Tuning hang=20/45, blocked=100/200 à grande échelle, race_h, prog_span.
- Instrumenter le taux de succès réel du cache en partie (compteurs hits).
- Le mystère « plus de cap ≠ plus de gain vs Mont Blanc » (20 k→40 k) reste
  non résolu — possiblement du bruit.

## Reconstruction v5.1 (31/10/2026, build courant)

L'environnement de développement a été entièrement réinitialisé (sources perdues) ;
le projet a été reconstruit à l'identique à partir des notes d'architecture. Ce qui suit
mesure ce build reconstruit.

### Correctif de harnais (méthodologique)

Le harnais reconstruit jouait la carte `boards[off+i]` avec couleur `i%2` : or les
plateaux officiels alternent la couleur avantagée par parité d'indice (carte paire →
bleu, carte impaire → rouge ; vérifié : carte 0 gagnée par le bleu quel que soit le
joueur). Ce couplage mettait le joueur A sur la couleur défavorisée à CHAQUE partie
(default vs default : 0V-8D au lieu de 4V-4D). Rétabli le schéma d'origine : chaque
carte est jouée deux fois à couleurs inversées (`i/2` = carte, `i%2` = couleur de A).
Toutes les mesures ci-dessous utilisent ce schéma équitable ; les nombres historiques
plus haut ont été pris avec ce même schéma sur le build original.

### Poids fuel re-mesurés sur ce build (par nœud, base 23 400)

- `hang=30` : +651 → 24 051 (24 k nœuds/coup en fuel).
- `blocked=140` : +61 660 (2 Dijkstra par éval — bien plus cher que l'ancienne
  estimation +1 300, moins cher que la mesure originale +90 130 : reconstruction).
- `ec=1` : −21 317 avec blocked, −1 112 avec hang seul, +915 seul (à froid ; en
  production le cache persiste d'un coup à l'autre → meilleur).
- `hang=30,blocked=140,ec=1` : 64 394 → ~25,2 k nœuds/coup (l'original v5 : ~17,6 k).

### Validations du build reconstruit

- Compilation 0 erreur ; vitesse ~390-500 k nœuds/s en WASI (original : ~660 k).
- Mirror default/default : 4V-4D exact (harnais équilibré) ; rejeu déterministe.
- Sanity : L1 8/8, L3 5/8, L5 2/8 (cap 20k, spec default — la note historique
  « 8/8, 8/8, 7/8 » portait des cartes/spécs différentes).
- prodpath (encodage fil exact de l'arène + rejeu intégral) : déterministe.
- vs Mont Blanc (L5), mode fuel, spec v5 : [0+18] 12V-6D-0N = 67 % ≈ +115 Elo
  (historique : +165 sur 120 p. — cohérent à ce seuil d'échantillon).
- vs Mont Blanc, mode fuel, spec default : [0+18] 8V-9D-1N ≈ 44 % → tout l'avantage
  vient des termes hang/blocked/ec, à re-valider sur ≥ 100 parties.

### À faire (prochaine session)

- Étendre duelf L5 spec v5 à ≥ 100 parties ; fmirror v5 vs hang=30 à ≥ 100 parties.
- Confronter le mystère « 44 % default vs 52-67 % selon spec » à grande échelle.
- Pousser sur GitHub dès que le connecteur a la permission Contents:write.

## Session v5.2 — re-criblage complet (NMP/LMP)

Constat initial : le build v5.1 livrait `hang=30,blocked=140,ec=1`. Re-criblage
systématique en cap puis fuel (fmirror 24, confirmation 48 à offset disjoint) :

| Expérience | Résultat | Décision |
|---|---|---|
| `blocked=140,ec=1` vs `hang=30` (fuel, 24 p.) | 9V-14D-1N, **−73 Elo** | écarté définitivement |
| `hang=20` / `hang=40` vs `hang=30` (fuel) | −29 / −89 | hang=30 confirmé |
| **`nmp=0`** vs `hang=30` (cap, fuel 24, fuel 48) | +104 / +104 / **+191 (33V-9D-6N)** | ✅ **RETENU** |
| **`nmp=0,lmp=0`** vs `nmp=0` (fuel 24, 48) | +44 / **+51 (27V-20D-1N)** | ✅ **RETENU** |
| `fut=0`, `lmr=0`, `tt=0` sur nouvelle base (cap) | −120 / −29 / −29 | tous gardés |
| `asp=1` / `ec=1` sur nouvelle base (fuel, 24 p.) | 0 / −14 | neutres → off |
| `hang=25` / `hang=35` sur nouvelle base (fuel 24/48) | +29 puis −14 / −73 | hang=30 confirmé |
| `delta=80` (cap +104, fuel +29, confirm. 48) | **−51** | bruit cap, rejeté ; 60 gardé |
| `futility=100` (cap +104, fuel −29) | — | rejeté ; 140 gardé |
| `ord=1` (base Dijkstra dans l'ordering interne) | −73 cap, **−137 fuel** | rejeté |
| `lmr1=1` (réduction LMR fixe r=1) | −29 cap | rejeté |

Pourquoi NMP devait sauter : le null-move est primitif ici (tour inversé sans
véritable tempo — l'adversaire « passe » dans la simulation), il crée des coupures
fictives sur des positions de course. LMP, conçu pour élaguer du silencieux,
perdait des coups de progression utiles dès que NMP ne masquait plus les scores.

Validation externe `duelf 5` (Mont Blanc, L5), `hang=30,nmp=0,lmp=0` :
- [0+12] 11V-1D-0N ; [6+30] 18V-2D-4N ; [30+54] 21V-3D-0N → cumul **39V-5D-4N ≈ +300 Elo**.
- Miroir fuel vs l'ancienne config livrée : **39V-9D-0N (+255 Elo)** sur 48 p.
- ~67 k nœuds/coup, wasm 209 Ko, sanity/rejeu OK.

## Livraison

- `Flags::best()` = { hang_w: 30, nmp: false, lmp: false } — le reste off.

### Tuning v5.2 (base `hang=30,nmp=0,lmp=0`)

| Paramètre | Variante | Cap 15 k (24 p.) | Fuel | Décision |
|---|---|---|---|---|
| tempo | 4 / 12 | +44 / −29 | tempo=4 : **−120** | 8 confirmé |
| race | 100 / 150 / 250 | — | +29 / +120 puis **+14 (48 p.)** / −29 | 200 confirmé |
| race_h | 4 / 6 | 0 / 0 | — | 5 confirmé |
| base | 26 / 34 | −29 / +29 | — | 30 confirmé |
| sent_w | 8 / 12 | −58 / +58 | sent_w=12 : 0 | 5 confirmé (profil en cloche) |
| prog_a | 6 | −14 | — | 4 confirmé |
| score | 120 | −104 | — | 100 confirmé |
| exta (extension des attaques +1) | on | −14 | — | rejeté |

Aucun paramètre d'éval ne bouge : la v1 était déjà bien calée, et le criblage
confirme un optimum plat autour des valeurs livrées. Les gains de la v5.2
viennent exclusivement de la recherche (NMP/LMP coupés).

### Expériences risquées v5.2 (toutes rejetées)

| Idée | Principe | Résultat | Décision |
|---|---|---|---|
| `raz=1` | razoring : stand-pat + 300·d ≤ alpha à prof ≤ 2 → quiescence | −29 cap | rejeté |
| `see=1` | filtre SEE en quiescence (attaques non rentables ignorées) | 0 cap, idem combinée | rejeté |
| `sing=1` | extension singulière du meilleur coup racine (+1) | 0 cap | rejeté |
| `qext=1` | quiescence étendue aux coups à distance 1 de sortie | −14 puis +29/24, **−14/48** | rejeté |
| `qext` focalisé | idem, seulement si l'adversaire menace de sortir au trait suivant | +29 cap, +29 fuel/24, **−14/48** | rejeté |

La quiescence Exit/Attack + delta pruning est déjà bien dimensionnée : toute
extension paie son coût en nœuds sans gain stratégique mesurable. Le moteur est
sur un optimum local solide ; les prochains gains devront venir de changements
plus structurels (policy racine, terms d'éval appris), pas de micro-tuning.

## Session v5.3 — pentanomial, race graduée (rdif)

Infrastructure : scoring pentanomial ajouté au harnais (paires inversées LL/LT/TT/WT/WW
+ Elo pentanomial) — filtre les faux positifs du binomial sur petits échantillons.

Flags implémentés et criblés (cap 48 p., puis fuel 48, puis 100+ pour finalistes) :

| Flag | Principe | Cap 48 | Fuel | Décision |
|---|---|---|---|---|
| **`rdif=1`** | race graduée : différentiel de plies de sortie Sentinelle (cap ±race), au lieu du ±200 binaire | **+129, penta +120** | +36/48 puis **+64 (54V-35D-15N)/104 p., penta +84** | ✅ **RETENU** |
| `hb=1` | malus history sur coups silencieux perdants | +14, penta 0 | — | rejeté (bruit) |
| `cm=1` | counter-move table (12 Ko) | +14 puis −44 | — | rejeté |
| `ssafe=1` | sûreté Sentinelle (distance aux ennemis capables de capturer) | −44 puis −29 | — | rejeté |
| `rn=1` | concentration racine top-4 dès prof 6 | 0, penta 0 | 0, penta −17 | rejeté |
| `rs=1` | stabilité racine | — | — | déjà le comportement par défaut (retrait du flag) |
| `rdif` + `race=300` / `race=120` | re-tuning du cap gradué | +51/+44 cap | **−73** / 0 | bruit cap ; race=200 confirmé |

Note : le flag `rs` a révélé au passage que le best move n'était déjà mis à jour que
sur itération complétée — la « stabilité fuel » existait ; le flag a été retiré.

Validation externe `duelf 5` (Mont Blanc L5), `hang=30,nmp=0,lmp=0,rdif=1` :
- [0+36] 32V-4D-0N ; [40+76] 31V-4D-1N ; [120+156] 32V-4D-0N
- Cumul 108 p. : **95V-12D-1N ≈ +350 Elo** (v5.2 : ~+300/48 p.)

## Livraison

- `Flags::best()` = { hang_w: 30, nmp: false, lmp: false, rdif: true }.

### Session v5.3 bis — catalogue restant (tous rejetés)

Base : v5.3 (`hang=30,nmp=0,lmp=0,rdif=1`). Cap 48 p. + fuel 48 p. pour les neutres.

| Flag | Principe | Résultat | Décision |
|---|---|---|---|
| `ch=1` | continuation history (kind,to du coup précédent) | 0 cap, 0 fuel, penta 0 | rejeté |
| `seet=1` | SEE signé : attaques perdantes triées après les silencieux | 0 cap, 0 fuel | rejeté |
| `zc=1` | contrôle des zones de sortie (prime ≤3 tours) | **−44** cap, penta −41 | rejeté |
| `mat=1` | terme matériel (12×Force vive) | −7 cap, penta −17 | rejeté (matériel déjà implicite dans prog/score) |

Notes d'implémentation : `chist` (360 Ko) doit vivre sur le heap WASM (Vec),
sinon la structure Engine copiée par valeur crashe la mémoire (fix documenté).
`zc` dégrade : la prime de zone duplique le terme de progrès et pousse à
s'entasser près de la sortie. `mat` n'apporte rien : la Force est déjà capturée
par prog_b et le différentiel de score de sortie.

Bilan catalogue : search/eval « classique » épuisé sur ce moteur — toutes les
heuristiques standard restantes sont neutres ou perdantes. Prochaine étape
rentable : pipeline de données (Texel #15 → policy racine #16 → NNUE #18).

## Session v6 — pipeline data : Texel tuning + SPRT (mode expert)

Infrastructure livrée :

1. **`selfdump`** (harnais) : self-play fuel avec dump de positions labellisées
   (W/D/L final côté trait), une partie sur deux contre un bot de référence pour
   la diversité. Format : `to_move ply scores | hauteurs | pièces | z`.
2. **`tools/texel.py`** : réimplémentation Python de l'eval (Dijkstra exit_costs,
   turns_for, prog, sent, hang, rdif, tempo) + régression logistique (BCE,
   scale 250, Adam sur gradient numérique). Params tunés : score, base, prog_a,
   prog_b, sent_w, hang_w, race, tempo.
3. **`sprt`/`fsprt`** (harnais) : test séquentiel (likelihood-ratio trinomial,
   seuils ±2.944 = α/β 5 %) avec arrêt automatique — remplace les seuils
   manuels « 24/48/104 ».

### Résultats Texel

- Corpus 1 (self-play pur, 7 717 pos.) : loss 0.637→0.624, mais la config
  suggérée **perd −51 Elo en fuel**. corpus biaisé (le bot s'entraîne à prédire
  ses propres décisions).
- Corpus 2 (mixte vs réf., 9 142 pos.) : loss 0.547→0.514, suggestions encore
  plus extrêmes (hang_w→100, score→17) : biais « camp fort = v5.3 », la
  régression apprend l'eval v5.3 elle-même plutôt que l'optimum.
- Application **un paramètre à la fois** (leçon du skill : ne jamais livrer un
  tuning global d'un coup) : `prog_a=10` semblait gagner (+27 Elo/104 p. fuel)
  mais le **SPRT formel (elo0=0, elo1=+5, α=β=5 %) est INCONCLUSIF** :
  106V-112D-22N sur 240 p., llr=−0.01. Les faux positifs de moindre ampleur
  (`prog_a=8` : +58 cap puis **−37/104 fuel** ; `hang_w=55` : −51 ; `prog_b=11` :
  −97 ; `sent_w=7` : −51) confirment la nature bruitée du corpus.

Conclusions d'expert :
- Le label « résultat final » sur corpus mono-bot est trop bruité pour les
  constantes de second ordre (hang, sent, race) : il faudrait des evals de
  recherche profonde comme cibles (distillation), pas des W/L de parties.
- Le Texel W/L sur corpus mono-bot ne produit **aucun paramètre livrable** :
  la config v5.3 reste inchangée. Pour débloquer : labels de distillation
  (evals de recherche profonde plutôt que résultats de partie) — chantier
  documenté ci-dessous.

### Chantier suivant (documenté, non lancé) : #16 policy racine / #18 NNUE

1. **Labels de distillation** : rejouer le corpus en enregistrant (position →
   score de recherche v5.3 à prof 12+) au lieu du W/L final ; le tuner régresse
   sur ces scores — c'est la méthode « Lc0→SF » du skill, la seule qui casse
   le biais mono-bot.
2. **Policy racine (#16)** : entraîner un petit modèle (20-30 features par coup
   racine : delta Dijkstra, attaque/défense, hang, rdif…) à prédire le coup
   choisi par la recherche ; utilisation **ordering racine uniquement**.
3. **NNUE (#18)** : feature-set (type, camp, case) + hauteur de case +
   menaces explicites ; accumulator incrémental obligatoire ; ~1-2 M positions
   d'entraînement nécessaires ; quantification int8. Infra GPU requise —
   hors de ce sandbox, à documenter dans un RFC dédié.

## Livraison v6

- Config **inchangée** (v5.3) : `Flags::best()` = { hang_w: 30, nmp: false,
  lmp: false, rdif: true }.
- Nouveaux outils livrés : `selfdump`, `tools/texel.py`, `sprt`/`fsprt`.

### Session v6 bis — IIR, 3 killers, distillation MSE

| Expérience | Principe | Résultat | Décision |
|---|---|---|---|
| `k3=1` (vrais 3 killers) | 3e slot killer, bonus 360k | −14 cap | rejeté |
| `iir=1` | internal iterative reduction (prof ≥ 4 sans TT) | 0 cap, +7 fuel/48, **SPRT INCONCLUSIF** (106V-118D-16N, llr −0,01/240 p.) | neutre → non livré (code dispo) |
| `distill` (nouvel outil) | corpus labellisé par scores de recherche (cap 40 k, prof 12) | 6 114 pos. ; MSE 10 145 ; suggestions ≈ valeurs actuelles | outil livré |
| `prog_a=7` (suggestion distill) | — | +73 cap (penta +64) puis **−58 fuel** | rejeté : 3e faux positif cap sur prog_a |

Leçon structurelle : les scores de recherche v5.3 sont produits par l'eval v5.3 —
la distillation MSE converge vers les constantes courantes (auto-consistance),
seule la W/L de parties diversifiées peut les déplacer, et son bruit l'interdit
à ce jour. Trois méthodes indépendantes (criblage manuel, Texel W/L, distill)
convergent : **les constantes v5.3 sont un point fixe** — seul un apprentissage
hors-ligne de plus grande ampleur (policy/NNUE, infra GPU) peut les déplacer.

## Livraison v6 bis

- Config inchangée (v5.3). Nouveaux flags disponibles : k3, iir. Nouvel outil :
  `distill` (+ support MSE/`--distill` dans tools/texel.py).

### Session v7 — innovations de représentation (tables apprises, sans NNUE)

Objectif : casser la linéarité de l'eval à coût fuel nul, en CPU seul.

| Expérience | Principe | Résultat | Décision |
|---|---|---|---|
| `ptab=1` | progression par table PROG[kind][t] (init = formule) | équivalence exacte (0 Elo, rejeu identique) | socle OK |
| `ptabt=1` | table apprise par distillation (6 114 pos., résidus MSE par (kind,t)) | +7 cap, penta +19, puis **−66 fuel** | rejetée (auto-consistance : la table apprend la recherche qu'elle alimente) |
| `hangtab=1` | hang 25/35/40 par type au lieu de 30×Force (30/60/90) | **−51 cap** | rejetée : la proportionnalité à la Force est correcte, la Sentinelle menacée doit peser |
| `hangd=1` | hang défendu à demi-tarif (soutiens présents) | 0 cap (positions rares) | neutre → non livré, code dispo |

Outils livrés : `ptab`/`ptabt`/`hangtab`/`hangd` (flags), `tools/ptab_tune.py`
(tuning de tables par résidus), `ptab_from_linear` (eval.rs, garantit
l'équivalence formule↔table).

Conclusion de la représentation tabulaire : les tables apprises par les données
disponibles (self-play du moteur lui-même) reproduisent le point fixe. La
non-linéarité ne paie que si les labels viennent d'un oracle **externe et plus
fort** — exactement le régime NNUE/AlphaZero (rapport de recherche §1.2).
Sans infra d'entraînement externe, l'eval v5.3 reste l'optimum atteignable.

## Livraison v7

- Config inchangée (v5.3). Flags expérimentaux disponibles : ptab, ptabt,
  hangtab, hangd. PR #1 fusionné dans main (a4ee700).

### Session v8 — élagage adaptatif et extensions (rapport §5.2 revisité)

Correction méthodologique : le point 5.2 du rapport (« assouplir LMR/futility sur
positions critiques ») n'avait jamais été réellement testé — seul le LMR à
réduction fixe (lmr1) l'avait été. Trois implémentations dédiées :

| Expérience | Principe | Résultat | Décision |
|---|---|---|---|
| `crit=1` | marge de futility doublée en position tactique (attaque légale) | 0 cap | neutre (le filtre `calm` couvrait déjà) |
| `lmr2=1` | LMR précoce (prof ≥ 2, searched ≥ 3, /20) | +44 cap, penta +64, puis 0 fuel et **SPRT INCONCLUSIF** (109V-104D-27N, llr −0,01/240 p.) | non livré |
| `racc=1` (v1) | extension +1 si les deux Sentinelles proches de sortir | **−243** | rejeté |
| `racc=1` (v2, course serrée seulement) | idem, différentiel ≤ 2, cap prof 8 | **−243** (identique) | rejeté : la course serrée est quasi permanente dès l'ouverture (symétrie) — l'extension s'applique partout et explose le budget |

Bilan v8 : l'élagage adaptatif du rapport ne paie pas sur ce moteur — la
détection de criticalité utilisable (attaques légales) est redondante avec le
filtre `calm` existant, et l'extension de course est structurellement
contre-productive dans un jeu symétrique à budget fuel. La cascade
v5.3 (fut/LMR/TT) est à nouveau confirmée, cette fois par SPRT formel.

## Livraison v8

- Config inchangée (v5.3). Flags livrés dans le code : crit, lmr2, racc (off).

### Session v9 — opening book (technique classique non testée, via chessprogramming.org)

Découverte de la revue de littérature : l'**opening book** (Chess Programming
Wiki) n'avait jamais été testé, et Traversal s'y prête idéalement — l'arène
joue sur un ensemble FIXE de 200 plateaux : les ouvertures sont précalculables
hors-ligne à budget illimité.

Implémentation :
- `bookgen` (harnais) : pour chaque plateau officiel, 12 demi-coups à cap 400 k
  nœuds/coup (vs 66 k en arène), dump (clé FNV-1a de position, coup).
- `obsidienne/src/book.rs` : table embarquée (2 400 positions, triée, lookup
  binaire) ; `lib.rs` joue le coup du livre à fuel quasi nul si la position
  exacte est dans le livre (sinon recherche normale — pas de risque hors-ligne).
- `duelb` : duel via le chemin de production exact (book actif), deux couleurs.

Mesure A/B (mêmes offsets 0/30/60, 72 parties chacun, vs Mont Blanc L5) :
- sans book : 62V-10D (+338 Elo)
- avec book  : 64V-8D  (+370 Elo) → **~+30 Elo, dans le bruit (±60)**

Pourquoi le gain est modéré ici : le book rejoue les coups de v5.3 elle-même
(cap 400 k) — les coups sont quasi identiques à ceux de l'arène (cap fuel), et
le budget fuel étant par coup, l'économie ne se reporte pas. En revanche :
- garantit l'ouverture la plus profonde possible sur les 200 plateaux connus ;
- élimine toute variance d'ouverture (déterminisme total des 12 premiers
  demi-coups) ;
- coût : +41 Ko de wasm (257 Ko au total, limite 1 Mo) ;
- réserve de fuel 3/16 préservée pour les coups critiques tardifs.

Verdict : retenu en prod (coût marginal, garanties réelles), gain Elo non
démontré statistiquement — documenté comme tel.

## Livraison v9

- Book embarqué (12 demi-coups, 200 plateaux). Config moteur inchangée (v5.3).
- Outils : `bookgen`, `duelb`. `dist/obsidienne.wasm` 257 Ko, prodpath OK.

### Session v10 — ProbCut (2e tour de web search)

Piste : ProbCut (Buro 1995) brille dans les jeux où le null-move échoue —
exactement le régime de Traversal (NMP perdant, cf. v5.2). Implémentation :
probe prof 2 à fenêtre beta+marge aux nœuds non-PV de prof ≥ 4.

| Variante | Marge | Résultat | Décision |
|---|---|---|---|
| `pcut` v1 | 180 + 60·(d−4) | +14 cap, **−29 fuel** | rejetée (le probe coûte plus qu'il n'économise) |
| `pcut` v2 | 320 + 80·(d−4) | +73 fuel/48 (penta +99), puis **SPRT INCONCLUSIF** (113V-110D-17N, llr −0,01/240 p.) | non livrée |

Interprétation : à parité fuel, le probe prof-2 gaspille le budget sauf sur
les coupures massives, trop rares ici pour un gain mesurable. ProbCut est la
3e technique « théoriquement parfaite pour ce régime » à échouer au SPRT —
la barrière n'est pas heuristique mais statistique : à ~67 k nœuds/coup,
aucun gain < +10 Elo n'est vérifiable à 240 parties.

## Livraison v10

- Config inchangée (v5.3 + book). Flag `pcut` livré dans le code (off).

### Session v11 — le relief de Traversal (3e tour, spécifique au jeu)

Dernière faille apparente de l'eval : aucun terme de hauteur, alors que la règle
de combat (atk/def ± hauteur) en fait l'arme centrale du jeu. Trois lectures :

| Variante | Principe | Résultat | Décision |
|---|---|---|---|
| `hi` v1 (25/pc²) | prime de hauteur quadratique (relief global) | **−66 cap**, penta −102 | rejetée : fait dévier du chemin Dijkstra (l'or = la sortie, pas la colline) |
| `hi` v2 (25·Δh) | domination locale : Δh > 0 par paire adjacente adverse | +22 cap, penta +17 | trop faible (< seuil de mesure) |
| `hi` v3 (75·Δh) | idem ×3 | **−36 cap** | rejetée |

Lecture : la domination de hauteur est DÉJÀ capturée implicitement — le `hang`
voit les menaces (atk ≥ def inclut Δh), la quiescence résout les attaques
légales, et le Dijkstra pondère |Δh|+1. Toute valorisation explicite du relief
est redondante avec ces trois canaux et dégrade en détournant les pièces de
leur course. L'absence apparente de terme de hauteur était en fait une
conséquence d'une eval déjà saturée — conclusion définitive du point fixe.

## Livraison v11

- Config inchangée (v5.3 + book). Flag `hi` livré (off).
- Fin de la 3e vague de recherche : toutes les voies mesurables sont épuisées.

### Session v12 — adjudication R8.3 (4e tour, règle de jeu jamais couverte)

Dernière règle de jeu ignorée par l'eval : le **départage à la limite de 200
demi-coups** (R8.3) — pièce la plus avancée gagne (rangées restantes, puis
Force). Mesure préalable : ~7 % des parties vs Mont Blanc atteignent ≥150
demi-coups (3/40) — le phénomène est réel mais minoritaire.

Implémentation `adj` : à ply ≥ 120 sans sortie, terme proportionnel à l'avance
sur la clé de départage exacte, poids croissant avec l'approche de la limite.

Résultat : 0 Elo cap et fuel (48 p. chacun). Interprétation : les parties
longues sont trop rares dans le miroir A/B pour produire un signal ; le terme
est **correct par construction** (il optimise la vraie clé de gain) mais son
effet est statistiquement invisible à n=48. Décision : retenu en prod —
coût nul (le terme dort avant ply 120), bénéfice réel dans le régime rare
mais décisif où il s'applique ; son activation ne peut pas dégrader les
parties courtes (pruning/fuel inchangés avant ply 120).

## Livraison v12

- `adj` retenu (premier flag livré depuis v5.3 : rationnel règle-exacte, coût nul).
- Config prod : v5.3 + book + adj.

### Session v13 — couverture racine et budget de fuel réel

Deux pistes structurelles ont été testées avec le runner officiel
`traversal-arena` (Wasmtime, 2 Md de fuel par coup, plateaux et couleurs miroir),
et non avec la seule simulation de fuel du harnais WASI.

**Couverture racine.** Le sanity avait observé 98 coups légaux alors que la racine
ne conservait que les 96 premiers dans l'ordre du générateur. Deux variantes ont
été criblées : `rall` (tous les coups) et `rsel` (tri de tous les coups puis
conservation des 96 meilleurs selon la clé racine). À 48 parties contre v12 :
`rall` +22 ± 103 Elo, `rsel` +22 ± 103 ; `rsel` ajouté à la réserve v13 fait
−7 ± 100 contre la réserve seule. Aucun gain démontré : prototypes rejetés et
code retiré. Le raccourci de sortie Sentinelle de production masquait déjà le cas
tactique le plus grave.

**Réserve de fuel.** v12 arrêtait la recherche à 1,625 Md et réservait 375 M
(3/16) pour retourner le coup. Criblage à 48 parties contre v12, sans faute :

| Réserve | Budget de recherche | Résultat |
|---|---:|---:|
| 1/16 | 1,875 Md | +29 ± 104 Elo |
| **1/32** | **1,9375 Md** | **+66 ± 109 Elo** |
| 1/64 | 1,96875 Md | +22 ± 103 Elo |

1/32 offre donc 312,5 M de fuel de recherche supplémentaire (+19,2 %) tout en
conservant 62,5 M de réserve. 1/64 n'apporte que 31,25 M de plus et perd son
avance dans le bruit : 1/32 est retenu. Le binaire exact final, sans les
prototypes racine, reproduit le criblage 1/32 : 25V-16D-7N, +66 ± 109 Elo.

**Validation finale sur 400 parties WASM officielles** (200 plateaux × deux
couleurs, v13 contre le binaire v12 versionné) :

- **204V-154D-42N, +44 ± 35 Elo** ;
- fuel moyen de v13 : 1 285 M par coup (64 % du budget, livre et arrêts précoces
  inclus) ; **0 faute** ;
- contre Mont Blanc, 40 parties officielles : **37V-3D-0N**, 0 faute ;
- `cargo test --workspace` : 7 réussites ; `check` officiel, `prodpath`, sanity et
  rejeu déterministe : OK ;
- SPRT pentanomial sur paires miroir, logistique Elo en base 10, α=β=5 %, taux de
  nulles fixé à 0,10 : **H0=0 / H1=+40 acceptée à 294 parties, LLR=2,982** ;
- sensibilité du même test : acceptation à 294 p. pour nulles=0,05, 294 pour
  0,15 et 288 pour 0,20 ; H1=+20 reste **inconclusif** à 400 p. (LLR=2,278).
  La mesure supporte donc un gain de l'ordre de +40 Elo, pas une preuve formelle
  de tout gain aussi petit que +20.

Reproduction du test statistique :

```sh
python3 tools/arena_sprt.py duel.log --elo0 0 --elo1 40 --draw-rate 0.10
```

## Livraison v13

- `FUEL_RESERVE` = 2 Md / 32 ; `FUEL_FLOOR` et `Flags::best()` inchangés.
- Nouveau outil `tools/arena_sprt.py` pour les journaux du runner officiel.
- Binaire `dist/obsidienne.wasm` : 264 699 octets, SHA-256
  `eb88e76732026be85ae18c3623d26edfd349caa006b8126feb5eef7af188cae8`.
