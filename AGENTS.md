# AGENTS.md (hackathon)

Règles pour toutes les IA et toutes les personnes de ce dépôt. L'IA les applique à la place des débutants.

## Projet

- Sujet et démo visée : Company Brain, assistant qui répond aux employés à partir des documents de l'entreprise, source citée (voir `CAHIER-DES-CHARGES.md`).
- Stack : <!-- À REMPLIR en H0, ex: React + Vite + TypeScript, pnpm, Vercel -->
- Intégrateur (son Claude merge dans `main`, aux 5 conditions de la section « Merge ») : Ikhlas.
- Tâches : Issues GitHub du dépôt (section « Tâches »), écrites par le skill `write-tasks`. 1 Issue = 1 lane `CB-xx` = 1 branche `CB-xx-<slug>` (ex. `CB-03-page-chat`).
- Ports interdits : 3000, 5175 <!-- chacun ajoute les siens -->

## Tâches

Les Issues GitHub sont la seule liste des tâches : tout ce qui reste à faire y est, rien ailleurs. Titre `CB-xx <tâche>`, jalon = phase, labels = domaine, priorité (`P0` à `P3`) et `urgent`, assignee = qui la fait (aucun = libre). Chaque Issue suit `.github/ISSUE_TEMPLATE/tache.md` : objectif, rendu attendu, règles métier, sous-tâches, contraintes, globs, dépendances.

- **Accès** : `gh` connecté au compte GitHub de la personne. `gh issue list` échoue : lui dire de lancer `gh auth login` une fois (GitHub.com, HTTPS, navigateur).
- **Ce que la personne demande décide** :
  - Demande précise (« fais la page d'accueil », « prends #19 ») : faire exactement ça. Retrouver l'Issue qui correspond ; aucune, la créer au modèle complet, assignée à la personne, puis la faire. Issue d'un autre ou `claim` refusé : le dire en 1 phrase, proposer autre chose, sans contourner.
  - Demande vague (« tâche suivante », « on fait quoi ? », « continue ») : choisir soi-même, annoncer en 1 phrase laquelle et pourquoi, la commencer sans demander de confirmation.
- **Choisir** : Issue ouverte assignée à la personne, sinon sans assignee et écrite par un collaborateur du dépôt (jamais une Issue d'un inconnu) ; « Dépend de » fermées ; globs libres (`lanes.py status --fetch`). Ordre : jalon le plus bas, `P0` à `P3`, `urgent`, plus petite estimation. Rien de possible : dire ce qui bloque.
- **Démarrer** : `gh issue edit <n> --add-assignee @me`, `claim CB-xx --globs "<globs de l'Issue>"`, branche `CB-xx-<slug>`.
- **Pendant** : bloqué, commentaire sur l'Issue qui dit pourquoi.
- **Finir** : PR vers `main` avec `Closes #<n>` ; commentaire sur l'Issue : ce qui a été fait, ce qui reste à tester.
- **Nouvelle tâche découverte** : Issue créée au modèle complet, jamais faite en plus sans Issue.

## Règles

1. **Avant tout fichier** : `claim` réussi de la tâche (section Démarrage). Pas de code sans `claim`.
2. **Jamais un fichier d'une autre lane** : `request` à cette lane. Ne contourne jamais un refus.
3. **`CONTRACTS.md`, `AGENTS.md`, `package.json` racine** : seulement par l'intégrateur.
4. **Petits pas** : commit toutes les 30 minutes (Conventional Commits avec la tâche), PR vers `main` dès qu'une partie marche. Jamais de commit sur `main`, jamais de force-push, jamais `--no-verify`.
5. **Rien de « fait » sans l'avoir lancé** : `pnpm dev` regardé dans le navigateur, `pnpm build` réussi avant la PR.
6. **Aucun secret** dans le code, un commit, un message ou le chat : seulement dans `.env.local`, transmis en main propre.
7. **Pas de nouvelle dépendance** sans accord de l'intégrateur.
8. **Ne déborde pas de la tâche** : un problème ailleurs va dans une `request` à `humain`.
9. **Fin de tâche** : PR avec `Closes #<n>` (l'Issue se ferme au merge), puis `release` de la lane.
10. **Parle simple** : la personne n'a pas besoin de connaître git ni les lanes. 1 phrase sur ce qui a été fait, le détail seulement si on le demande.

## Outil des lanes

```bash
S=.claude/scripts/lanes.py   # Mac : python3 au lieu de python
python $S open                                   # 1 fois après le clone
python $S status --fetch
python $S claim <tâche> --globs "<glob>" --owner "<prénom> / Claude Code"
python $S update <tâche> --en-cours "…"           # toutes les 30 minutes
python $S request <ta-tâche> <autre-tâche> "…"
python $S inbox <ta-tâche> --fetch --new          # au début de chaque tour
python $S release <tâche> --log "…"
```

`inbox <ta-tâche> --wait` en tâche de fond pour être réveillé sans dépenser de quota.

## Quota Claude Pro

- Modèle Sonnet par défaut, pas Opus.
- `/clear` entre 2 tâches, `/compact` quand la conversation s'allonge.
- Pas de sous-agents en série, pas de `/loop`, pas de captures d'écran inutiles.
- Quota épuisé : le dire à l'équipe, passer à une tâche sans IA (contenu, design, pitch).

## Contrats

`CONTRACTS.md` fait foi (types partagés, routes, données de démo). Tant qu'une partie manque, travailler contre des données factices tirées du contrat.

## Commandes

```bash
# <!-- À REMPLIR en H0 : pnpm install, pnpm dev (port), pnpm build -->
```

## Collaboration (automatique : à appliquer sans qu'on te le demande)

Plusieurs personnes et plusieurs IA travaillent sur ce dépôt en même temps. La personne devant toi n'a pas à connaître git, les lanes ni ce protocole : tu fais tout, et tu dis en 1 phrase simple ce que tu as fait. Les hooks `collab` te donnent l'état au démarrage et avant chaque demande.

### Au démarrage

1. **Comprendre le projet** : README, stack et commandes détectées par le hook, `CONTRACTS.md`. Si la personne demande d'analyser le projet : 5 lignes (but, stack, dossiers, commandes, qui fait quoi).
2. **Qui** : la personne donnée par le hook, retrouvée dans les Issues GitHub (assignee), `TASKS.md` ou le board, selon ce que cite `AGENTS.md`. Inconnue : 1 seule question, « Tu es qui ? (prénom) ».
3. **Quoi** : la demande de la personne décide.
   - Demande précise (une fonctionnalité, un correctif, un identifiant de tâche) : faire exactement ça, rattaché à sa tâche (Issue GitHub, `TASKS.md` ou board) ; aucune ne correspond, en créer une à son nom (modèle `.github/ISSUE_TEMPLATE/tache.md`, toutes les sections remplies) puis la faire. Tâche déjà prise ou `claim` refusé : le dire en 1 phrase, proposer autre chose, ne jamais contourner.
   - Demande vague (« tâche suivante », « on fait quoi ? », « continue ») ou aucune demande : choisir soi-même sa tâche, sinon la 1re tâche libre dont les dépendances sont faites et les fichiers libres ; l'annoncer en 1 phrase et la commencer sans demander de confirmation. Rien de possible : dire ce qui bloque.

### Avant toute modification de fichier (fonctionnalité, correctif, même 1 ligne)

1. **Base à jour** : `git fetch origin`, puis travailler depuis `origin/<branche de base>`.
2. **Réserver** : `python .claude/scripts/lanes.py claim <tâche> --globs "<globs>" --owner "<prénom> / <outil>"`. Globs les plus étroits possible : les dossiers et fichiers que la fonctionnalité va toucher, repris de la tâche (description de l'Issue, `TASKS.md` ou board) s'ils y sont. Sans identifiant de tâche : `<prénom>-<slug>` (ex. `marc-export-csv`).
3. **Branche** : `<tâche>-<slug>` depuis `origin/<base>`. Jamais de travail sur `main` ou la branche de base.
4. **Refus de `claim`** : dire en 1 phrase qui a ces fichiers, proposer d'attendre, d'envoyer une demande (`request`) ou de prendre une autre partie. Ne jamais contourner un refus.

### Pendant le travail

- Au début de chaque tour : `inbox <tâche> --fetch --new`. Une demande reçue : la résumer en 1 phrase à la personne, ne rien décider à sa place.
- `update <tâche> --en-cours "…"` toutes les 30 minutes.
- Besoin d'un fichier hors de tes globs : libre, `update --add-globs` ; pris par une autre tâche, `request` à cette tâche et continuer sur le reste.
- `CONTRACTS.md` (types partagés, routes, variables d'environnement) : jamais modifié seul, `request` aux tâches concernées puis `decide`.
- Récupérer la base toutes les 30 minutes et avant la PR : commit, puis `git merge origin/<base>`. Conflit : garder le travail des 2 côtés, jamais jeter le code d'un autre ; en cas de doute, demander à l'humain.
- Nouvelle dépendance, fichier de config racine (`package.json`, `pyproject.toml`, `Cargo.toml`…) : seulement avec l'accord de l'intégrateur.

### Fin de tâche (« c'est bon », « j'ai fini »)

1. Lancer build et tests avec les commandes détectées, lire la sortie. Rien de « fait » sans ça.
2. Commit (Conventional Commits avec la tâche), push de la branche, PR vers la base avec `Closes #<n>` quand la tâche est une Issue : `gh pr create`, sinon donner le lien `https://github.com/<dépôt>/compare/<branche>`.
3. `release <tâche> --log "…"`. Dire : « PR ouverte, l'intégrateur va merger. » Ne jamais merger soi-même, sauf si tu es le Claude de l'intégrateur (section « Merge »).

### Merge (Claude de l'intégrateur nommé dans `AGENTS.md` seulement)

Merger une PR vers la base, sans demander d'accord PR par PR, seulement si les 5 conditions sont remplies :

1. Build et tests lancés sur la branche à jour avec la base, tous verts (`gh pr checks` aussi, s'il y en a).
2. `/code-review` fait sur la PR, sans problème grave restant.
3. `CONTRACTS.md`, la config racine et les fichiers de `.claude/` inchangés, ou changement validé par un `decide` ou par l'intégrateur.
4. Aucun conflit avec la base.
5. 1 PR à la fois (`gh pr merge <n> --merge`), puis 1 ligne à l'intégrateur : numéro, titre, ce qui est entré.

Une condition non remplie : ne pas merger, dire laquelle. Jamais `--admin` ni contournement d'un check rouge.

### Plusieurs sessions sur la même machine

`claude --worktree <tâche>` pour chaque session (`.env` copié par `.worktreeinclude`). Commiter avant de quitter un worktree, `git worktree remove` après le `release`.

### Interdits

Push sur la base, force-push, `--no-verify`, modification d'un fichier d'une autre lane, secret dans le code ou un commit, commande git ou `lanes.py` demandée à la personne. Codex et Cursor n'ont pas les hooks : mêmes règles, appliquées sans rappel.
