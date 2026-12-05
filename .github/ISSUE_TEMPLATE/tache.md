---
name: Tâche
about: 1 tâche = 1 lane = 1 branche, complète et faisable sans attendre une autre tâche
title: "<PREFIXE>-xx "
labels: []
---

## Objectif

En tant que <qui>, quand <action>, alors <résultat visible>.

## Rendu attendu en fin de tâche

<Ce qu'on voit ou qu'on appelle pour vérifier : écran, route et sa réponse, commande et sa sortie.>

## Règles métier

Chaque règle : « Quand <situation>, alors <résultat exact> », avec le code d'erreur, le statut HTTP ou le texte affiché. Groupes dans cet ordre : cas nominaux, valeurs refusées, limites et unicité, erreurs et pannes.

| # | Règle |
|---|---|
| RM1 | **<titre court>** : quand …, alors … |
| RM2 | **<titre court>** : quand …, alors … |

## Sous-tâches

- [ ] <étape vérifiable>
- [ ] <étape vérifiable>
- [ ] Au moins 1 test par règle métier

## Contraintes techniques

- Contrat suivi : <section de `CONTRACTS.md` (types, routes, codes d'erreur), recopiée ici si elle est courte>.
- Choix imposés : <bibliothèque, réglage, piège connu, avec la raison en 1 phrase>.
- Hors périmètre pour le moment : <ce que cette tâche ne fait pas>.

## Indépendance

- Fichiers (globs de la lane) : `<globs>`, sans chevauchement avec une autre tâche de la même phase.
- Besoin des données ou de l'API d'une autre tâche : bouchon (mock) conforme à `CONTRACTS.md`, remplacé plus tard. Ne jamais attendre l'autre tâche.
- Dépend de : aucune (sinon `#<n>`, avec la raison pour laquelle un bouchon ne suffit pas).

## Fin de tâche

- Commandes vertes : `<build>`, `<tests>`.
- Estimation : <n> h (4 h au plus, sinon découper).
- Assets : <maquette, fichiers, liens>.
