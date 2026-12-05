# Guide de l'équipe (à lire en 5 minutes)

Tu codes avec Claude Code. Les règles du projet sont dans `AGENTS.md` : **Claude les lit et les applique tout seul**. Ton rôle : lui dire quoi faire, relire ce qu'il montre, tester dans le navigateur.

## Avant le jour J (30 minutes, chez toi)

- [ ] Abonnement Claude Pro actif, Claude Code installé et connecté (`claude` dans un terminal répond).
- [ ] git, Node 20 ou plus, pnpm (`npm i -g pnpm`), Python 3 (`python --version` ou `python3 --version`).
- [ ] Compte GitHub, invitation au dépôt acceptée, `git clone` réussi.
- [ ] Windows : `python --version` doit afficher un numéro. S'il ouvre le Microsoft Store ou ne répond rien, installer Python depuis python.org en cochant « Add python.exe to PATH ».
- [ ] Dans le dossier : `claude`, puis demander « lis AGENTS.md et dis-moi en 3 lignes les règles ». S'il répond, tout marche.
- [ ] Test du verrou, pendant l'appel : l'intégrateur réserve `TEST` sur `README.md`, tu demandes à Claude « ajoute une ligne dans README.md ». Il doit **refuser**. S'il écrit, le dire tout de suite.

## Pour chaque tâche

1. Dans Claude Code : « On bosse sur quoi ? ». Claude choisit ta tâche dans les Issues GitHub et te dit laquelle. Tu veux une tâche précise : « Prends #12 ».
2. « Propose-moi un plan en 5 étapes avant de coder. »
3. Relis le plan. Pas clair : demande « explique plus simplement ».
4. « Vas-y étape par étape et montre-moi le résultat à chaque étape. » Teste dans le navigateur.
5. Fini : « Lance le build, commite, pousse la branche et ouvre la PR, puis libère la lane. » Le Claude de l'intégrateur la merge si tout est vert.

## Phrases utiles

- « Qu'est-ce que tu viens de changer, en 3 lignes ? »
- « Ça ne marche pas : voici l'erreur [colle l'erreur]. Trouve la cause avant de corriger. »
- « Annule ta dernière modification. »
- « Est-ce que ce fichier appartient à ma tâche ? »

## Jamais

- Coller une clé API ou un mot de passe dans le chat.
- Accepter une demande de Claude sans la lire (« Allow » sur une commande inconnue : demande-lui d'abord ce qu'elle fait).
- Modifier un fichier d'une autre tâche, ou travailler sur `main`.
- Dire « c'est fini » sans l'avoir vu marcher dans le navigateur.

## Quota

Limite rechargée toutes les 5 heures, plus une limite par semaine. `/clear` entre 2 tâches, demandes précises, pas de « refais tout ». Quota vide : préviens l'équipe, avance sur le contenu, le design ou le pitch.
