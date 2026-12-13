# Veille concurrentielle multi-agents — dispositif médical

Système d'agents IA qui fait, toutes les deux semaines et sans intervention, la veille concurrentielle
d'une entreprise du dispositif médical : collecte des nouveautés produits chez les marques suivies,
normalisation des données pour un tableau de bord Power BI, et rapport PowerPoint prêt à lire.

> Reconstruction propre, pour présentation, d'un projet réalisé pour l'entreprise de mon père.
> Les marques, sources et données de la démo sont **fictives**.

**Site de présentation :** https://veille-multi-agents-yacine.netlify.app (source : [`docs/index.html`](docs/index.html))

---

## Le problème

Toutes les deux semaines, il fallait parcourir des magazines spécialisés, les sites des fabricants
et les pages des salons, recopier les nouveautés, comparer les gammes des concurrents, puis refaire
un PowerPoint à la main. Long, répétitif, et sans historique pour voir comment une gamme évolue.

## L'architecture

```
                         ┌──────────────────────────────────────────┐
   Utilisateur  ◄──────► │  ORCHESTRATEUR · Opus                    │ ◄──── Tâche planifiée (cron,
 (langage naturel)       │  planifie · délègue · vérifie · modifie  │        toutes les 2 semaines)
                         └───────┬──────────────┬─────────────┬─────┘
                                 │ délègue      │             │
                    ┌────────────▼───┐ ┌────────▼───────┐ ┌───▼────────────┐
 Sources ─────────► │ 1. SCRAPER     │ │ 2. NORMALISEUR │ │ 3. REPORTER    │
 magazines, sites,  │    Sonnet      │ │    Sonnet      │ │    Sonnet      │
 salons             └───────┬────────┘ └──▲──────┬──────┘ └──▲──────┬──────┘
                            ▼             │      ▼           │      ▼
                       Sheet brut ────────┘   Power BI ──────┘   PowerPoint ──► revue
```

| Agent | Modèle | Entrée | Sortie | Fichier |
|---|---|---|---|---|
| Orchestrateur | Opus | consignes, cron | cycle validé, compte rendu | [`CLAUDE.md`](CLAUDE.md) |
| Scraper | Sonnet | `config/sources.yaml` | lignes dans le Sheet | [`.claude/agents/scraper.md`](.claude/agents/scraper.md) |
| Normaliseur | Sonnet | Sheet brut | données propres + Power BI | [`.claude/agents/normaliseur.md`](.claude/agents/normaliseur.md) |
| Reporter | Sonnet | données propres | `synthese.json` + PowerPoint | [`.claude/agents/reporter.md`](.claude/agents/reporter.md) |

### Pourquoi Opus pour orchestrer et Sonnet pour exécuter

- **Opus** est là où il y a de l'ambiguïté : comprendre des demandes formulées librement par un
  non-technicien, planifier le cycle, arbitrer les cas que les outils ne savent pas trancher. Peu d'appels,
  donc le surcoût reste faible.
- **Sonnet** est là où il y a du volume : lire des dizaines de pages, écrire des lignes, rédiger une
  synthèse dans un cadre fixé. Plus rapide et plus économe, avec une qualité suffisante dès que la
  tâche est bien spécifiée.

### Pourquoi trois agents plutôt qu'un seul

1. **Contexte maîtrisé** : chaque agent ne voit que ce dont il a besoin.
2. **Points de contrôle** : le Sheet et le Power BI sont des étapes visibles ; on sait où ça casse.
3. **Relance ciblée** : si un site change, on ne relance que la collecte.
4. **Évolutif** : on peut ajouter un agent (veille réglementaire, par exemple) sans toucher aux autres.

### Le principe qui rend le système fiable : *les agents décident, le code exécute*

Tout ce qui doit être exact et répétable est dans du Python, pas dans un prompt :

| Module | Rôle |
|---|---|
| [`tools/schema.py`](tools/schema.py) | contrats de données entre agents ; une ligne sans URL est rejetée |
| [`tools/sheet.py`](tools/sheet.py) | écriture et lecture du Sheet (CSV en démo, Google Sheet en production) |
| [`tools/normalize.py`](tools/normalize.py) | alias de marques, catégories, dates, doublons, vraies nouveautés |
| [`tools/powerbi.py`](tools/powerbi.py) | historique cycle par cycle et taille des gammes, lus par Power BI |
| [`tools/build_report.py`](tools/build_report.py) | mise en page du PowerPoint à partir de la synthèse écrite par l'agent |

Le modèle ne traite que ce que le code ne sait pas faire : comprendre une page web, juger un cas ambigu
(`data/a_verifier_<cycle>.csv`), rédiger.

## Comment c'est branché à Claude

Le projet tourne avec **Claude Code** en mode non interactif, sur un petit serveur, avec un
**abonnement Claude** (pas de clé API) :

- `CLAUDE.md` est lu automatiquement : ce sont les instructions de l'orchestrateur.
- `.claude/agents/*.md` déclare les trois sous-agents ; le champ `model: sonnet` de leur en-tête fixe le
  modèle de chacun, l'orchestrateur étant lancé avec `--model opus`.
- `.claude/settings.json` limite ce que les agents ont le droit de faire (outils Python autorisés,
  écriture seulement dans `data/`, `output/`, `logs/`, aucune suppression).

```bash
# Une seule fois sur le serveur
npm install -g @anthropic-ai/claude-code
claude setup-token                 # relie Claude Code à l'abonnement, donne un jeton
cp .env.example .env               # y coller le jeton (CLAUDE_CODE_OAUTH_TOKEN)
pip install -r requirements.txt
crontab -e                         # coller la ligne de scripts/crontab.example

# Un cycle à la main
./scripts/run_cycle.sh

# Parler à l'orchestrateur pour demander une modification
./scripts/parler_orchestrateur.sh
```

## Lancer la démo (sans réseau, sans compte)

```bash
pip install -r requirements.txt
python scripts/demo.py
```

La démo rejoue un cycle complet avec le vrai code du projet ; seules les réponses des agents
(ce que le scraper a trouvé, la synthèse du reporter) viennent de `demo/`. Elle montre :

- une ligne rejetée par le contrôle de schéma (URL manquante) ;
- 13 lignes brutes ramenées à 9 lignes propres, 2 doublons fusionnés entre sources ;
- 5 vraies nouveautés repérées grâce à l'historique des cycles précédents ;
- 2 cas remontés à l'orchestrateur (marque inconnue, catégorie inconnue) ;
- le PowerPoint final dans `demo_run/output/`.

Un exemple de rapport généré est dans [`docs/exemple_rapport.pdf`](docs/exemple_rapport.pdf).

## Arborescence

```
CLAUDE.md                    instructions de l'orchestrateur (Opus)
.claude/agents/              les 3 sous-agents (Sonnet)
.claude/settings.json        permissions des agents
config/sources.yaml          sources surveillées
config/referentiel.yaml      marques, alias, catégories, types d'annonce
tools/                       outils Python appelés par les agents
scripts/run_cycle.sh         cycle planifié (cron)
scripts/parler_orchestrateur.sh   conversation avec l'orchestrateur
scripts/demo.py              démo hors ligne
demo/                        données fictives de démonstration
docs/index.html              page interactive de l'architecture
```
