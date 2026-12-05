# CONTRACTS.md

> Modifié seulement avec l'accord des lanes concernées (`request` à chacune, puis `decide`). Si le code et ce fichier divergent, on corrige le code. À écrire AVANT d'ouvrir des lanes en parallèle.

- Version : <!-- À REMPLIR, ex: v1 -->
- Dernière modification : <!-- À REMPLIR, date et lanes d'accord -->

## 1. Types partagés

Emplacement : <!-- À REMPLIR, ex: src/types/ -->

```ts
// <!-- À REMPLIR, ex: -->
export type ApiError = { code: string; message: string }
```

Les listes de valeurs s'écrivent avec `satisfies Record<Type, …>` pour que `tsc` signale une valeur oubliée.

Conventions :
- Dates : <!-- ex: ISO 8601 UTC, en string -->
- Montants : <!-- ex: entiers en centimes -->
- Pagination : <!-- ex: ?page=1&limit=20, réponse { items, total, page } -->
- Nommage : <!-- ex: camelCase, y compris en JSON -->
- Erreurs : <!-- ex: toujours { code, message } -->

## 2. Routes d'API

Base URL : <!-- À REMPLIR --> · Authentification : <!-- À REMPLIR -->

| Méthode | Chemin | Corps | Réponse | Erreurs | Lane |
|---|---|---|---|---|---|
| <!-- POST --> | <!-- /auth/login --> | <!-- { email, password } --> | <!-- 200 { token, user } --> | <!-- 401 ApiError --> | <!-- CAN-14 --> |

## 3. Variables d'environnement

Noms seulement, jamais de valeur secrète.

| Variable | Lue par | Exemple | Secret |
|---|---|---|---|
| `PORT` | front | <!-- 3011 --> | non |
| `DATABASE_URL` | api | <!-- 1 base par lane --> | oui |

## 4. Mock

Le front travaille contre un mock tiré de ce contrat tant que le back n'existe pas, puis bascule sur le vrai back à l'intégration.
- Outil : <!-- À REMPLIR : MSW (handlers TypeScript dans le dépôt), Prism ou Specmatic (depuis une spec OpenAPI) -->
- Commande : <!-- À REMPLIR, sur le port mock de la lane -->

## 5. Contrôle automatique

Un contrat sans contrôle n'est qu'un commentaire. Au moins 1 des 3 : tests de contrat contre l'API, `tsc` sur les types partagés, diff de compatibilité. Commande : <!-- À REMPLIR -->
