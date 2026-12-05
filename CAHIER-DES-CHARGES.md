
# Cahier des charges : Company Brain

> Vibe Coding Arena II, EuraTechnologies, Lille. Les lignes `<!-- À REMPLIR -->` sont à compléter. Ce fichier sert de source au skill `write-tasks` pour créer les Issues.

## 1. Contexte

- Événement : Vibe Coding Arena II, du samedi 2026-12-05 (lancement 09h30) au dimanche 2026-12-06.
- Dépôt : dimanche 15h00 sur la page d'équipe, **viser 14h00**.
- Thème : **Company Brain** : synchroniser l'intelligence d'une organisation, pour que chacun trouve, comprenne et agisse plus vite.
- Barème : 5 critères à poids égal : idée, MVP, démo, pitch, design.
- Règle : tout peut être préparé avant, sauf le code du MVP.
- Format du pitch annoncé au lancement : <!-- À REMPLIR : durée, slides imposées, questions -->

## 2. Problème

- Problème en 1 phrase : un employé, surtout nouveau, ne trouve pas seul les réponses dont il a besoin ; l'information est éparpillée ou dans la tête des anciens, alors il dérange un collègue ou reste bloqué.
- Pour qui : <!-- À REMPLIR : ex. employés d'une PME de 20 à 200 personnes, sans RH dédiée à l'accueil -->
- Chiffre sourcé : <!-- À REMPLIR : chiffre + lien de la source -->
- Comment on le sait (preuve, témoignage, expérience vécue) : <!-- À REMPLIR -->

## 3. Solution

- En 1 phrase : le collègue qui connaît tous les documents de l'entreprise, répond à toute heure et montre toujours d'où vient sa réponse.
- Effet « waouh » de la démo (1 seul) : <!-- À REMPLIR : ex. le passage exact du document source s'allume à côté de la réponse -->
- Ce qui existe déjà : Notion AI, Microsoft Copilot, Glean, ChatGPT avec fichiers. <!-- À COMPLÉTER -->
- Notre différence en 1 phrase : <!-- À REMPLIR -->

## 4. Utilisateurs

| Utilisateur | Ce qu'il veut faire | Ce qu'il voit |
|---|---|---|
| Nouvel employé | <!-- --> | <!-- --> |
| Employé en poste | <!-- --> | <!-- --> |
| RH ou manager | <!-- --> | <!-- --> |

## 5. Parcours de démo (3 à 5 étapes, 2 minutes au plus)

Tout ce qui n'est pas ici est hors périmètre jusqu'à H24.

1. <!-- À REMPLIR : ex. Léa, nouvelle, demande « comment je pose un congé ? » : réponse + source surlignée + lien -->
2. <!-- À REMPLIR : ex. un développeur demande quelle techno sert aux paiements : réponse + nom de l'expert -->
3. <!-- À REMPLIR : ex. question sans réponse : l'outil le dit et oriente vers la bonne personne -->
4. <!-- À REMPLIR : ex. côté RH, liste des questions restées sans réponse = trous de la doc -->

## 6. Fonctionnalités

### MVP (dans le parcours de démo)

- [ ] Chat : question en langage naturel, réponse en français.
- [ ] RAG sur les documents de démo, réponse avec la source citée et le lien.
- [ ] « Je ne sais pas » quand aucun document ne répond, avec la personne à contacter.
- [ ] <!-- À REMPLIR -->

### Si le temps le permet (après H12)

- [ ] <!-- À REMPLIR -->

### Hors périmètre (ne pas coder)

- Conseils selon la situation économique (pas de données réelles en 24 h).
- Connexion à de vrais outils de l'entreprise (Drive, Slack, Notion).
- Comptes et authentification réels.
- <!-- À COMPLÉTER -->

## 7. Règles métier

Chaque règle : « Quand <situation>, alors <résultat exact> ».

| # | Règle |
|---|---|
| RM1 | **Source obligatoire** : quand l'assistant répond, alors il cite au moins 1 document source avec son lien. |
| RM2 | **Pas d'invention** : quand aucun document ne contient la réponse, alors il répond « Je ne trouve pas cette information » et propose la personne à contacter. |
| RM3 | **Question enregistrée** : quand une question reste sans réponse, alors elle apparaît dans la liste RH des trous de la doc. |
| RM4 | <!-- À REMPLIR --> |

## 8. Données de démo

- Entreprise fictive : <!-- À REMPLIR : nom, secteur, taille -->
- Documents (10 à 20, réalistes, **aucune donnée personnelle réelle**) : règlement intérieur, congés, notes de frais, matériel et informatique, organigramme, stack technique, procédures, FAQ. <!-- À COMPLÉTER -->
- Personnes fictives et leur domaine (pour « qui contacter ») : <!-- À REMPLIR -->
- Format : <!-- À REMPLIR : Markdown ou PDF dans un dossier `data/` -->

## 9. Stack et architecture

- Front : <!-- À REMPLIR : ex. React, Vite, TypeScript, Tailwind v4, shadcn -->
- Back : <!-- À REMPLIR : ex. Next.js ou Express, si l'appel à l'IA doit rester côté serveur -->
- IA : <!-- À REMPLIR : fournisseur, modèle, modèle d'embeddings -->
- Recherche dans les documents (RAG) : <!-- À REMPLIR : ex. embeddings en mémoire ou base vectorielle -->
- Hébergement : <!-- À REMPLIR : ex. Vercel -->
- Clé d'API : plafond de dépense <!-- À REMPLIR --> €, transmise en main propre dans `.env.local`, jamais dans le dépôt ni le chat.

## 10. Contrat (à recopier dans `CONTRACTS.md`)

- Types partagés : <!-- À REMPLIR : ex. Question, Answer { text, sources[] }, Source { title, url, excerpt } -->
- Routes d'API : <!-- À REMPLIR : ex. POST /api/ask -->
- Codes d'erreur : <!-- À REMPLIR -->
- Variables d'environnement (noms seulement) : <!-- À REMPLIR -->

## 11. Design

- Ambiance et références : <!-- À REMPLIR : 2 ou 3 sites, ex. via find-awwwards-references -->
- Couleurs et polices : <!-- À REMPLIR -->
- États à soigner : chargement, réponse, source surlignée, « je ne sais pas », erreur.
- Mobile : <!-- À REMPLIR : oui ou non, selon si le jury regarde sur téléphone -->

## 12. Équipe

| Personne | Rôle | Tâches du parcours |
|---|---|---|
| Ikhlas | Intégrateur, cœur (RAG, API, intégration) | <!-- --> |
| <!-- --> | <!-- --> | <!-- --> |
| <!-- --> | <!-- --> | <!-- --> |
| <!-- --> | <!-- --> | <!-- --> |

Orateur du pitch : <!-- À REMPLIR -->

## 13. Planning (repères en % de la durée)

| Repère | Heure | Attendu |
|---|---|---|
| Idée et parcours figés | <!-- --> | ce document rempli |
| Parcours complet de bout en bout | <!-- --> | démo qui marche, même moche |
| Plus rien hors parcours | <!-- --> | |
| Gel des fonctionnalités | <!-- --> | seulement corrections et polish |
| Vidéo, slides, pitch | <!-- --> | |
| Dépôt | dimanche 14h00 | |

## 14. Livrables

- [ ] Dépôt GitHub avec `README.md` pour le jury
- [ ] Démo en ligne (URL)
- [ ] Vidéo de secours (2 minutes au plus)
- [ ] Slides
- [ ] Autre livrable du règlement : <!-- À REMPLIR -->

## 15. Pitch

- Chute (la phrase que le jury doit répéter) : <!-- À REMPLIR -->
- Réponses aux questions probables :
  - « Ça existe déjà (Copilot, Glean) ? » <!-- À REMPLIR -->
  - « Et la confidentialité des documents ? » <!-- À REMPLIR -->
  - « Et si la doc est fausse ou périmée ? » <!-- À REMPLIR -->
  - « Qui paie, combien ? » <!-- À REMPLIR -->
  - « Qu'est-ce qui est vraiment fait, et qu'est-ce qui est simulé ? » <!-- À REMPLIR -->

## 16. Risques

| Risque | Ce qu'on fait |
|---|---|
| L'IA invente une réponse pendant la démo | RM2 + questions de démo testées à l'avance + vidéo de secours |
| Réseau ou API en panne pendant la démo | réponses enregistrées en secours |
| Quota de la clé d'API dépassé | plafond de dépense + clé de secours |
| <!-- --> | <!-- --> |

## 17. Questions ouvertes

- Que veut dire « un site Hermès » dans l'idée de départ ? <!-- À REMPLIR -->
- <!-- À REMPLIR -->
