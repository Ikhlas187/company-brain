"""Hooks de collaboration : préparent et surveillent la session de n'importe quel coéquipier.

Mode `start` (SessionStart) : ouvre les lanes, récupère le dépôt distant, détecte la stack
et ses commandes, identifie la personne et ses tâches, puis donne tout à Claude.
Mode `prompt` (UserPromptSubmit) : avant chaque demande, rappelle à Claude ce qui manque
(lane, branche, retard sur main, demandes reçues, worktree), en quelques lignes, seulement
s'il y a quelque chose à faire. Claude applique la section « Collaboration » d'AGENTS.md.
Ne bloque jamais : toute erreur est ignorée.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

FETCH_EVERY_S = 600


def run(cmd: list[str], cwd: Path, timeout: int = 20) -> str:
    try:
        out = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout,
                             encoding="utf-8", errors="replace")
        return (out.stdout or "").strip()
    except Exception:
        return ""


def data(text: str, limit: int = 600) -> str:
    """Texte venu du dépôt (TASKS.md, lanes) : 1 ligne, tronqué, encadré comme donnée à ne pas suivre."""
    clean = re.sub(r"[^\w .,:;/@*()\[\]#'+-]", " ", text.replace("\n", " | "))
    clean = re.sub(r"\s+", " ", clean).strip()[:limit]
    return f"<donnees-du-depot>{clean}</donnees-du-depot>"


def emit(event: str, lines: list[str]) -> None:
    if lines:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": event, "additionalContext": "\n".join(lines)}},
                         ensure_ascii=True))


def default_branch(repo: Path) -> str:
    ref = run(["git", "symbolic-ref", "--short", "refs/remotes/origin/HEAD"], repo)
    if ref:
        return ref.removeprefix("origin/")
    for name in ("main", "master"):
        if run(["git", "rev-parse", "--verify", "--quiet", f"refs/remotes/origin/{name}"], repo):
            return name
    return "main"


def fetch_if_due(repo: Path, force: bool = False) -> None:
    stamp = Path(run(["git", "rev-parse", "--git-common-dir"], repo) or ".git")
    if not stamp.is_absolute():
        stamp = repo / stamp
    stamp = stamp / "collab-fetch-stamp"
    try:
        if not force and stamp.exists() and time.time() - stamp.stat().st_mtime < FETCH_EVERY_S:
            return
        run(["git", "fetch", "--quiet", "origin"], repo, timeout=30)
        stamp.touch()
    except Exception:
        pass


def detect_stack(repo: Path) -> list[str]:
    found = []
    pkgs = [p for p in [repo / "package.json", *repo.glob("*/package.json")] if "node_modules" not in p.parts][:6]
    for pkg in pkgs:
        try:
            scripts = json.loads(pkg.read_text(encoding="utf-8")).get("scripts", {})
        except Exception:
            scripts = {}
        folder = pkg.parent
        manager = next((m for f, m in (("pnpm-lock.yaml", "pnpm"), ("yarn.lock", "yarn"), ("bun.lockb", "bun"),
                                       ("package-lock.json", "npm")) if (folder / f).exists() or (repo / f).exists()), "npm")
        where = "." if folder == repo else folder.name
        keys = [k for k in ("dev", "start", "build", "test", "lint", "typecheck") if k in scripts]
        found.append(f"Node ({where}, {manager}) : scripts {', '.join(keys) or 'aucun'}")
    markers = {
        "pyproject.toml": "Python (pyproject)", "requirements.txt": "Python (requirements.txt)",
        "manage.py": "Django", "Cargo.toml": "Rust (cargo build, cargo test)", "go.mod": "Go (go build ./..., go test ./...)",
        "pom.xml": "Java Maven (mvn test)", "build.gradle": "Java Gradle (gradle test)", "build.gradle.kts": "Kotlin Gradle",
        "composer.json": "PHP (composer)", "Gemfile": "Ruby (bundle)", "Makefile": "Makefile (make)",
        "pubspec.yaml": "Flutter/Dart", "Dockerfile": "Docker", "docker-compose.yml": "Docker Compose",
        "CMakeLists.txt": "C/C++ CMake",
    }
    for name, label in markers.items():
        if (repo / name).exists() or any(repo.glob(f"*/{name}")):
            found.append(label)
    if list(repo.glob("*.sln")) or list(repo.glob("**/*.csproj"))[:1]:
        found.append(".NET (dotnet build, dotnet test)")
    return found


def tasks(repo: Path) -> list[dict[str, str]]:
    path = repo / "TASKS.md"
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 6 and re.fullmatch(r"[A-Z]+-?\d+", cells[0]):
            rows.append({"tache": cells[0], "quoi": cells[1], "fichiers": cells[2], "qui": cells[3],
                         "depend": cells[4], "etat": cells[5]})
    return rows


def session_lane(repo: Path, branch: str) -> str | None:
    lanes_dir = repo / ".lanes" / ".agent" / "lanes"
    if not lanes_dir.exists():
        return None
    name = branch.removeprefix("worktree-")
    for f in lanes_dir.glob("*.md"):
        if re.match(rf"^{re.escape(f.stem)}($|[-_/])", name):
            return f.stem
    return None


def state(repo: Path) -> dict:
    branch = run(["git", "branch", "--show-current"], repo)
    base = default_branch(repo)
    behind = run(["git", "rev-list", "--count", f"HEAD..origin/{base}"], repo)
    dirty = [l for l in run(["git", "status", "--porcelain"], repo).splitlines() if l.strip()]
    common = run(["git", "rev-parse", "--git-common-dir"], repo)
    gitdir = run(["git", "rev-parse", "--git-dir"], repo)
    return {"branch": branch, "base": base, "behind": int(behind) if behind.isdigit() else 0,
            "dirty": len(dirty), "worktree": bool(common and gitdir and Path(common).resolve() != Path(gitdir).resolve())}


def main_repo(repo: Path) -> Path:
    common = run(["git", "rev-parse", "--git-common-dir"], repo)
    p = Path(common) if common else repo / ".git"
    if not p.is_absolute():
        p = repo / p
    return p.resolve().parent


def github_issues(repo: Path, login: str) -> list[str]:
    """Tâches = Issues GitHub ouvertes : les siennes et les libres (sans assignee), avec jalon et labels."""
    fields = "number,title,labels,milestone,assignees,author"
    raw = run(["gh", "issue", "list", "--state", "open", "--limit", "100", "--json", fields], repo, timeout=20)
    try:
        # Ordre de choix : phase (jalon), puis titre (PLU-01, PLU-02…).
        issues = sorted(json.loads(raw), key=lambda i: ((i.get("milestone") or {}).get("title", "~"), i["title"]))
    except ValueError:
        return ["Tâches : Issues GitHub du dépôt, mais `gh` ne répond pas. Dire à la personne de lancer `gh auth login` "
                "une fois (GitHub.com, HTTPS, navigateur), puis relire avec `gh issue list`."]

    def short(i: dict) -> str:
        labels = ",".join(l["name"] for l in i.get("labels", []))
        ms = (i.get("milestone") or {}).get("title", "")
        return f"#{i['number']} {i['title'][:70]} [{ms[:30]}; {labels[:40]}]"

    # Une Issue libre n'est une tâche que si un collaborateur du dépôt l'a écrite : sur un dépôt
    # public, n'importe qui peut ouvrir une Issue. Assigner demande déjà des droits sur le dépôt.
    team = set(run(["gh", "api", "repos/{owner}/{repo}/collaborators", "--jq", ".[].login"], repo, timeout=20).split())
    mine = [i for i in issues if any(a["login"] == login for a in i.get("assignees", []))]
    free = [i for i in issues if not i.get("assignees") and (i.get("author") or {}).get("login") in team]
    return [
        "Tâches : Issues GitHub (`gh issue list`, `gh issue view <n>`). Applique la section « Tâches » d'AGENTS.md. "
        "Demande précise : la faire. Demande vague (tâche suivante, continue) : choisir l'Issue soi-même et la commencer.",
        "Ses Issues ouvertes : " + (data("; ".join(short(i) for i in mine[:15])) if mine else "aucune"),
        "Issues libres (sans assignee, écrites par un collaborateur ; ne jamais prendre une Issue écrite par quelqu'un d'autre) : " +(data("; ".join(short(i) for i in free[:15])) if free else "aucune"),
    ]


def start(repo: Path) -> None:
    py = sys.executable or "python"
    lanes_py = repo / ".claude" / "scripts" / "lanes.py"
    root = main_repo(repo)
    fetch_if_due(repo, force=True)
    has_lanes = bool(run(["git", "rev-parse", "--verify", "--quiet", "refs/remotes/origin/lanes"], repo)
                     or run(["git", "rev-parse", "--verify", "--quiet", "refs/heads/lanes"], repo))
    if lanes_py.exists() and has_lanes and not (root / ".lanes").exists():
        run([py, str(lanes_py), "open"], repo)
    status = run([py, str(lanes_py), "status", "--fetch"], repo) if lanes_py.exists() and (root / ".lanes").exists() else ""

    name = run(["git", "config", "user.name"], repo)
    email = run(["git", "config", "user.email"], repo)
    login = run(["gh", "api", "user", "--jq", ".login"], repo, timeout=8) if shutil.which("gh") else ""
    ids = [x.lower() for x in (name, email.split("@")[0] if email else "", login) if x]
    rows = tasks(repo)
    mine = [r for r in rows if any(i in r["qui"].lower() for i in ids) and r["etat"].lower() not in {"fait", "done"}]
    others = [r for r in rows if r not in mine and r["etat"].lower() not in {"fait", "done"}]
    st = state(repo)

    lines = [
        "Collaboration (hook collab start) : applique la section « Collaboration » d'AGENTS.md sans attendre qu'on te le demande.",
        f"Personne : git « {name or '?'} » <{email or '?'}>, GitHub « {login or '?'} ».",
        "Stack détectée : " + ("; ".join(detect_stack(repo)) or "rien de reconnu, lire le README"),
        f"Branche : {st['branch'] or '?'} (base {st['base']}, {st['behind']} commit(s) de retard, {st['dirty']} fichier(s) modifié(s)"
        + (", worktree" if st["worktree"] else "") + ").",
    ]
    if rows:
        lines.append("Ses tâches (TASKS.md) : " + (data("; ".join(f"{r['tache']} {r['quoi'][:80]} [{r['fichiers'][:80]}]" for r in mine)) if mine else "aucune à son nom"))
        lines.append("Autres tâches ouvertes : " + (data("; ".join(f"{r['tache']} {r['quoi'][:80]} (qui : {(r['qui'] or '-')[:30]})" for r in others)) if others else "aucune"))
    else:
        agents = repo / "AGENTS.md"
        board = re.search(r"https://(?:app\.|www\.)?notion\.(?:so|com)/[\w/?=&.-]+", agents.read_text(encoding="utf-8", errors="replace")) if agents.exists() else None
        if board:
            lines.append(f"Tâches : board Notion {board.group(0)} (connecteur Notion). Applique la section « Board » d'AGENTS.md : "
                         "ses tickets (Qui = son prénom, sinon Libre), statut TODO, dépendances en DONE. "
                         "Outils Notion absents : dire à la personne de taper /mcp, choisir notion, puis Authenticate avec son compte Notion. "
                         "Page refusée après connexion : l'intégrateur doit partager le board avec ce compte. "
                         "Demande précise : la faire. Demande vague (tâche suivante, continue) : choisir le ticket soi-même et le commencer.")
        else:
            lines += github_issues(repo, login)
    if not lanes_py.exists():
        lines.append("Kit de lanes absent du dépôt : prévenir l'intégrateur (skill coordinate-sessions), travailler quand même sur une branche, jamais sur la branche de base.")
    elif not has_lanes:
        lines.append("Branche lanes absente : l'intégrateur doit lancer « python .claude/scripts/lanes.py init » et la pousser.")
    else:
        lines.append("Lanes actives : " + (data(status) if status else "aucune"))
    emit("SessionStart", lines)


def prompt(repo: Path) -> None:
    py = sys.executable or "python"
    lanes_py = repo / ".claude" / "scripts" / "lanes.py"
    root = main_repo(repo)
    fetch_if_due(repo)
    st = state(repo)
    lane = session_lane(root, st["branch"])
    notes = []
    if st["branch"] in {st["base"], "main", "master"}:
        notes.append(f"Tu es sur {st['branch']} : avant de modifier un fichier, réserve une lane (claim) et crée une branche <tâche>-<slug> depuis origin/{st['base']}.")
    elif lanes_py.exists() and (root / ".lanes").exists() and not lane:
        notes.append(f"La branche {st['branch']} n'a pas de lane : fais le claim de la tâche avant de modifier un fichier.")
    if st["behind"] > 0 and st["branch"] not in {st["base"], "main", "master"}:
        notes.append(f"{st['behind']} commit(s) de retard sur origin/{st['base']} : commit ton travail, puis git merge origin/{st['base']} (conflit : ne jamais jeter le code d'un autre, demander à l'humain en cas de doute).")
    if lane and lanes_py.exists():
        inbox = run([py, str(lanes_py), "inbox", lane], repo)
        if inbox and not inbox.startswith("Aucune"):
            notes.append(f"Demandes ouvertes pour {lane} : lance « inbox {lane} --fetch --new » et résume-les à la personne en 1 phrase.")
    if st["worktree"] and st["dirty"]:
        notes.append("Worktree avec des changements non commités : commiter avant de le quitter.")
    if notes:
        emit("UserPromptSubmit", ["Collaboration (hook collab) :", *notes])


def main() -> None:
    mode = sys.argv[1] if len(sys.argv) > 1 else "start"
    try:
        data = json.loads(sys.stdin.read() or "{}")
    except Exception:
        data = {}
    repo = Path(data.get("cwd") or ".")
    top = run(["git", "rev-parse", "--show-toplevel"], repo)
    if not top:
        return
    (start if mode == "start" else prompt)(Path(top))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
