"""Outil des lanes du protocole coordinate-sessions.

Les réservations de fichiers (lanes) vivent sur la branche git `lanes`, ouverte dans le
worktree `.lanes/` à la racine du checkout principal. Un push refusé sert de verrou, et ce
script revérifie le chevauchement des globs après chaque refus.

Usage : python lanes.py <commande> [options]   (aide : python lanes.py -h)

Commandes :
  init      crée la branche lanes et son worktree (une fois par projet)
  open      ouvre le worktree .lanes/ depuis origin/lanes (une fois par clone)
  status    liste les lanes : ticket, propriétaire, état, âge, périmée ou non, globs
  check     dit si des globs chevauchent une lane existante (code 1 si oui)
  claim     réserve une lane pour un ticket (verrou par push, contrôle après refus)
  update    met à jour une lane (état, en_cours, bloque_par, globs) : sert de heartbeat
  request   écrit une demande à une autre lane, dans SA propre lane
  done      retire une de ses demandes traitées
  inbox     liste les demandes qui visent une lane (--new : seulement les nouvelles)
  decide    enregistre une décision dans .agent/decisions/ (un fichier par décision)
  release   libère une lane : supprime le fichier, écrit le log
  owner     dit quelle lane possède un fichier
  guard     mode hook PreToolUse : bloque l'écriture d'un fichier réservé par une autre lane

Codes de sortie : 0 succès, 1 refus (chevauchement, lane absente), 2 erreur d'usage ou git,
3 attente (inbox --wait) terminée sans nouvelle demande.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import unicodedata
from pathlib import Path

LANES_BRANCH = "lanes"
SHARED_FILES = ("CONTRACTS.md", "AGENTS.md")
DEFAULT_TTL_MINUTES = 90
STATES = ("travaille", "bloque", "relecture", "attente")

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")


# ---------------------------------------------------------------- git

def git(args: list[str], cwd: Path | str, check: bool = True) -> subprocess.CompletedProcess:
    result = subprocess.run(["git", *args], cwd=str(cwd), capture_output=True, text=True, encoding="utf-8")
    if check and result.returncode != 0:
        raise GitError(f"git {' '.join(args)} : {result.stderr.strip() or result.stdout.strip()}")
    return result


class GitError(Exception):
    pass


def toplevel(start: Path | str = ".") -> Path:
    return Path(git(["rev-parse", "--show-toplevel"], start).stdout.strip())


def lanes_dir(start: Path | str = ".") -> Path:
    common = git(["rev-parse", "--path-format=absolute", "--git-common-dir"], start).stdout.strip()
    return (Path(common).parent / ".lanes").resolve()


def has_remote(cwd: Path) -> bool:
    return "origin" in git(["remote"], cwd, check=False).stdout.split()


def now() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="minutes")


def parse_time(value: str) -> dt.datetime | None:
    try:
        return dt.datetime.fromisoformat(value.strip())
    except ValueError:
        return None


# ---------------------------------------------------------------- globs

def glob_to_regex(pattern: str) -> re.Pattern:
    pattern = pattern.strip().replace("\\", "/")
    if pattern.startswith("./"):
        pattern = pattern[2:]
    out, i = "", 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out += "(?:.*/)?"
            i += 3
        elif pattern.startswith("**", i):
            out += ".*"
            i += 2
        elif pattern[i] == "*":
            out += "[^/]*"
            i += 1
        elif pattern[i] == "?":
            out += "[^/]"
            i += 1
        else:
            out += re.escape(pattern[i])
            i += 1
    if pattern.endswith("/"):
        out += ".*"
    return re.compile(f"^{out}$")


def glob_matches(pattern: str, path: str) -> bool:
    return bool(glob_to_regex(pattern).match(path.replace("\\", "/")))


def literal_prefix(pattern: str) -> str:
    pattern = pattern.replace("\\", "/")
    cut = min([i for i in (pattern.find("*"), pattern.find("?")) if i >= 0] or [len(pattern)])
    return pattern[:cut]


def globs_overlap(a: str, b: str, files: list[str]) -> str | None:
    """Renvoie la raison du chevauchement, ou None. Prudent : un doute compte comme chevauchement."""
    for path in files:
        if glob_matches(a, path) and glob_matches(b, path):
            return f"le fichier {path} correspond aux 2"
    if glob_matches(a, b) or glob_matches(b, a):
        return "un glob contient l'autre"
    pa, pb = literal_prefix(a), literal_prefix(b)
    wild_a, wild_b = pa != a.replace("\\", "/"), pb != b.replace("\\", "/")
    if not wild_a and not wild_b:
        return None  # 2 chemins exacts différents
    if pa.startswith(pb) and wild_b or pb.startswith(pa) and wild_a:
        return f"chevauchement possible ({a} et {b} partagent le dossier {min(pa, pb, key=len) or 'racine'})"
    return None


def tracked_files(repo: Path) -> list[str]:
    return [line for line in git(["ls-files"], repo, check=False).stdout.splitlines() if line]


# ---------------------------------------------------------------- lane files

FIELD_RE = re.compile(r"^- \*\*(\w+)\*\*:\s*(.*)$")


def lane_path(ldir: Path, ticket: str) -> Path:
    return ldir / ".agent" / "lanes" / f"{ticket}.md"


def read_section(text: str, name: str) -> str:
    match = re.search(rf"^## {name}\s*$(.*?)(?=^## |\Z)", text, re.S | re.M)
    if not match:
        return ""
    return re.sub(r"<!--.*?-->", "", match.group(1), flags=re.S).strip()


def parse_lane(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    fields = {}
    for line in text.splitlines():
        match = FIELD_RE.match(line.strip())
        if match:
            fields[match.group(1)] = re.sub(r"<!--.*?-->", "", match.group(2)).strip()
    def block(name: str) -> list[str]:
        body = read_section(text, name)
        body = re.sub(r"```\w*", "", body)
        return [g.strip() for g in body.splitlines() if g.strip()]
    requests = [l[2:].strip() for l in read_section(text, "demandes_aux_autres_lanes").splitlines() if l.startswith("- ")]
    return {
        "ticket": fields.get("ticket") or path.stem,
        "fields": fields,
        "globs": block("fichiers_possedes"),
        "forbidden": block("ne_touche_pas"),
        "en_cours": read_section(text, "en_cours"),
        "bloque_par": read_section(text, "bloque_par"),
        "requests": requests,
        "path": path,
    }


def all_lanes(ldir: Path) -> list[dict]:
    folder = ldir / ".agent" / "lanes"
    if not folder.exists():
        return []
    return [parse_lane(p) for p in sorted(folder.glob("*.md")) if not p.name.startswith("_")]


def render_lane(lane: dict) -> str:
    f = lane["fields"]
    order = ["ticket", "proprietaire", "demarre_a", "maj_a", "etat", "branche", "worktree", "PORT"]
    lines = [f"# Lane: {lane['ticket']}", ""]
    lines += [f"- **{key}**: {f.get(key, '')}" for key in order]
    lines += ["", "## fichiers_possedes", "", "```text", *lane["globs"], "```", ""]
    lines += ["## ne_touche_pas", "", "```text", *lane["forbidden"], "```", ""]
    lines += ["## en_cours", "", lane["en_cours"] or "-", ""]
    lines += ["## bloque_par", "", lane["bloque_par"] or "rien", ""]
    lines += ["## demandes_aux_autres_lanes", ""]
    lines += [f"- {r}" for r in lane["requests"]]
    return "\n".join(lines).rstrip() + "\n"


def ttl_minutes(repo: Path) -> int:
    agents = repo / "AGENTS.md"
    if agents.exists():
        match = re.search(r"TTL[^\n]*?(\d+)\s*-->?\s*\n?\s*minutes|TTL[^\n]*?(\d+)\s*minutes", agents.read_text(encoding="utf-8"))
        if match:
            return int(match.group(1) or match.group(2))
    return DEFAULT_TTL_MINUTES


def is_stale(lane: dict, ttl: int) -> bool:
    stamp = parse_time(lane["fields"].get("maj_a") or lane["fields"].get("demarre_a") or "")
    if not stamp:
        return False
    return (dt.datetime.now().astimezone() - stamp).total_seconds() > ttl * 60


# ---------------------------------------------------------------- sync, commit, push

def require_lanes(ldir: Path) -> None:
    if not (ldir / ".agent" / "lanes").exists():
        print(f"Pas de worktree lanes dans {ldir}. Lancer `python lanes.py open` (ou `init` pour un nouveau projet).")
        sys.exit(2)


def sync(ldir: Path) -> None:
    if has_remote(ldir):
        git(["fetch", "origin", LANES_BRANCH], ldir, check=False)
        result = git(["merge", "--ff-only", f"origin/{LANES_BRANCH}"], ldir, check=False)
        if result.returncode != 0:
            git(["rebase", f"origin/{LANES_BRANCH}"], ldir)


def commit(ldir: Path, message: str) -> None:
    for attempt in range(5):  # sessions locales concurrentes : index.lock
        git(["add", "-A", ".agent"], ldir, check=False)
        result = git(["commit", "-m", message], ldir, check=False)
        if result.returncode == 0 or "nothing to commit" in result.stdout:
            return
        if "index.lock" in result.stderr:
            time.sleep(0.5 * (attempt + 1))
            continue
        raise GitError(result.stderr.strip())
    raise GitError("index.lock toujours présent : une autre session écrit dans .lanes")


def push(ldir: Path) -> bool:
    """True si poussé (ou pas de distant). False si refusé parce que le distant a avancé."""
    if not has_remote(ldir):
        return True
    result = git(["push", "origin", LANES_BRANCH], ldir, check=False)
    if result.returncode == 0:
        return True
    if "rejected" in result.stderr or "fetch first" in result.stderr or "non-fast-forward" in result.stderr:
        return False
    raise GitError(result.stderr.strip())


def conflicts(ticket: str, globs: list[str], ldir: Path, repo: Path) -> list[str]:
    files = tracked_files(repo)
    found = []
    for lane in all_lanes(ldir):
        if lane["ticket"] == ticket:
            continue
        for mine in globs:
            for theirs in lane["globs"]:
                reason = globs_overlap(mine, theirs, files)
                if reason:
                    found.append(f"{mine} chevauche {theirs} de la lane {lane['ticket']} ({lane['fields'].get('proprietaire', '?')}) : {reason}")
    return found


def publish(ldir: Path, repo: Path, ticket: str, message: str, globs_to_check: list[str] | None) -> bool:
    """Commit puis push. Si push refusé : rebase, recontrôle du chevauchement, repush."""
    commit(ldir, message)
    for _ in range(5):
        if push(ldir):
            return True
        git(["pull", "--rebase", "origin", LANES_BRANCH], ldir)
        if globs_to_check:
            found = conflicts(ticket, globs_to_check, ldir, repo)
            if found:
                print("Réservation concurrente arrivée avant la tienne :")
                print("\n".join(f"  - {c}" for c in found))
                path = lane_path(ldir, ticket)
                if path.exists():
                    git(["rm", "-q", str(path.relative_to(ldir))], ldir)
                    commit(ldir, f"chore(lanes): annule {ticket} (chevauchement)")
                    push(ldir)
                return False
    raise GitError("push refusé 5 fois de suite")


# ---------------------------------------------------------------- commandes

def cmd_init(args) -> int:
    repo, ldir = toplevel(), lanes_dir()
    if ldir.exists():
        print(f"Déjà présent : {ldir}")
        return 0
    branches = git(["branch", "--list", LANES_BRANCH], repo).stdout.strip()
    remote = has_remote(repo) and git(["ls-remote", "--heads", "origin", LANES_BRANCH], repo, check=False).stdout.strip()
    if branches or remote:
        print("La branche lanes existe déjà : utiliser `open`.")
        return 2
    git(["worktree", "add", "--orphan", "-b", LANES_BRANCH, str(ldir)], repo)
    for sub in ("lanes", "log", "decisions"):
        (ldir / ".agent" / sub).mkdir(parents=True, exist_ok=True)
        (ldir / ".agent" / sub / ".gitkeep").touch()
    template = Path(__file__).resolve().parent.parent / "templates" / "lane.md"
    if template.exists():
        (ldir / ".agent" / "lanes" / "_TEMPLATE.md").write_text(template.read_text(encoding="utf-8"), encoding="utf-8")
    commit(ldir, "chore(lanes): init")
    print(f"Branche lanes créée dans {ldir}. Pousser avec : git -C \"{ldir}\" push -u origin lanes (accord du responsable humain).")
    return 0


def cmd_open(args) -> int:
    repo, ldir = toplevel(), lanes_dir()
    if ldir.exists():
        print(f"Déjà ouvert : {ldir}")
        return 0
    git(["fetch", "origin", LANES_BRANCH], repo)
    git(["worktree", "add", str(ldir), LANES_BRANCH], repo)
    print(f"Worktree lanes ouvert : {ldir}")
    return 0


def cmd_status(args) -> int:
    repo, ldir = toplevel(), lanes_dir()
    require_lanes(ldir)
    if args.fetch:
        sync(ldir)
    ttl = ttl_minutes(repo)
    lanes = all_lanes(ldir)
    if not lanes:
        print("Aucune lane réservée.")
        return 0
    for lane in lanes:
        f = lane["fields"]
        stale = " PÉRIMÉE (TTL dépassé : écrire une demande, ne pas prendre ses globs)" if is_stale(lane, ttl) else ""
        print(f"{lane['ticket']} · {f.get('proprietaire', '?')} · {f.get('etat', '?')} · maj {f.get('maj_a') or f.get('demarre_a', '?')}{stale}")
        print(f"   globs : {', '.join(lane['globs']) or '-'}")
        print(f"   en cours : {lane['en_cours'] or '-'}")
        if lane["bloque_par"] and lane["bloque_par"] != "rien":
            print(f"   bloqué par : {lane['bloque_par']}")
    return 0


def cmd_check(args) -> int:
    repo, ldir = toplevel(), lanes_dir()
    require_lanes(ldir)
    if args.fetch:
        sync(ldir)
    found = conflicts(args.ticket or "", args.globs, ldir, repo)
    if found:
        print("\n".join(found))
        return 1
    print("Aucun chevauchement.")
    return 0


def cmd_claim(args) -> int:
    repo, ldir = toplevel(), lanes_dir()
    require_lanes(ldir)
    sync(ldir)
    path = lane_path(ldir, args.ticket)
    if path.exists():
        print(f"La lane {args.ticket} existe déjà (propriétaire : {parse_lane(path)['fields'].get('proprietaire', '?')}).")
        return 1
    found = conflicts(args.ticket, args.globs, ldir, repo)
    if found:
        print("Réservation refusée :")
        print("\n".join(f"  - {c}" for c in found))
        print("Écrire une demande à la lane concernée (`request`) ou réduire les globs.")
        return 1
    branch = args.branch or git(["branch", "--show-current"], repo).stdout.strip()
    if not args.owner:
        args.owner = (git(["config", "user.name"], repo, check=False).stdout.strip() or "?") + " / Claude Code"
    stamp = now()
    lane = {
        "ticket": args.ticket,
        "fields": {"ticket": args.ticket, "proprietaire": args.owner, "demarre_a": stamp, "maj_a": stamp,
                   "etat": "travaille", "branche": branch, "worktree": args.worktree or str(repo), "PORT": args.port or "-"},
        "globs": args.globs, "forbidden": args.forbid or [], "en_cours": args.en_cours or "démarrage",
        "bloque_par": "rien", "requests": [],
    }
    path.write_text(render_lane(lane), encoding="utf-8")
    if not publish(ldir, repo, args.ticket, f"chore(lanes): réserve {args.ticket}", args.globs):
        return 1
    print(f"Lane {args.ticket} réservée et {'poussée' if has_remote(ldir) else 'commitée (pas de distant)'} : {', '.join(args.globs)}")
    return 0


def load_own(ldir: Path, ticket: str) -> dict:
    path = lane_path(ldir, ticket)
    if not path.exists():
        print(f"Pas de lane {ticket}. La réserver d'abord avec `claim`.")
        sys.exit(1)
    return parse_lane(path)


def save_and_publish(ldir: Path, repo: Path, lane: dict, message: str, check_globs: list[str] | None = None) -> int:
    lane["fields"]["maj_a"] = now()
    lane_path(ldir, lane["ticket"]).write_text(render_lane(lane), encoding="utf-8")
    return 0 if publish(ldir, repo, lane["ticket"], message, check_globs) else 1


def cmd_update(args) -> int:
    repo, ldir = toplevel(), lanes_dir()
    require_lanes(ldir)
    sync(ldir)
    lane = load_own(ldir, args.ticket)
    if args.etat:
        lane["fields"]["etat"] = args.etat
    if args.en_cours:
        lane["en_cours"] = args.en_cours
    if args.bloque_par is not None:
        lane["bloque_par"] = args.bloque_par or "rien"
    new_globs = [g for g in (args.add_globs or []) if g not in lane["globs"]]
    if new_globs:
        found = conflicts(args.ticket, new_globs, ldir, repo)
        if found:
            print("Ajout de globs refusé :")
            print("\n".join(f"  - {c}" for c in found))
            return 1
        lane["globs"] += new_globs
    code = save_and_publish(ldir, repo, lane, f"chore(lanes): maj {args.ticket}", new_globs or None)
    if code == 0:
        print(f"Lane {args.ticket} à jour ({lane['fields']['etat']}, maj {lane['fields']['maj_a']}).")
    return code


def cmd_request(args) -> int:
    repo, ldir = toplevel(), lanes_dir()
    require_lanes(ldir)
    sync(ldir)
    lane = load_own(ldir, args.ticket)
    target = args.to
    if target not in {l["ticket"] for l in all_lanes(ldir)} and target != "humain":
        print(f"Attention : aucune lane {target} active. La demande est écrite quand même.")
    lane["requests"].append(f"{target}: {args.text} ({now()})")
    code = save_and_publish(ldir, repo, lane, f"chore(lanes): demande {args.ticket} -> {target}")
    if code == 0:
        print(f"Demande écrite dans la lane {args.ticket}.")
        print(f"Réveil : si la session {target} tourne sur cette machine, lui envoyer UN message `@{target}` :")
        print(f"  « Nouvelle demande de {args.ticket} : python .claude/scripts/lanes.py inbox {target} »")
    return code


def cmd_done(args) -> int:
    repo, ldir = toplevel(), lanes_dir()
    require_lanes(ldir)
    sync(ldir)
    lane = load_own(ldir, args.ticket)
    if not 1 <= args.number <= len(lane["requests"]):
        print(f"Demande n° {args.number} introuvable ({len(lane['requests'])} demandes).")
        return 1
    removed = lane["requests"].pop(args.number - 1)
    print(f"Retirée : {removed}")
    return save_and_publish(ldir, repo, lane, f"chore(lanes): demande traitée ({args.ticket})")


def seen_file(ticket: str) -> Path:
    common = git(["rev-parse", "--path-format=absolute", "--git-common-dir"], ".").stdout.strip()
    return Path(common) / f"lanes-vu-{ticket}.json"


def cmd_inbox(args) -> int:
    ldir = lanes_dir()
    require_lanes(ldir)
    if args.wait:
        return wait_inbox(args, ldir)
    if args.fetch:
        sync(ldir)
    items = []
    for lane in all_lanes(ldir):
        for req in lane["requests"]:
            target, _, text = req.partition(":")
            if target.strip() == args.ticket:
                items.append((lane["ticket"], text.strip()))
    seen_path = seen_file(args.ticket)
    seen = set(json.loads(seen_path.read_text(encoding="utf-8"))) if seen_path.exists() else set()
    keys = {hashlib.sha1(f"{src}|{txt}".encode()).hexdigest(): (src, txt) for src, txt in items}
    shown = {k: v for k, v in keys.items() if not args.new or k not in seen}
    if args.new:
        seen_path.write_text(json.dumps(sorted(keys)), encoding="utf-8")  # seulement les demandes encore ouvertes
    if not shown:
        print("Aucune nouvelle demande." if args.new else "Aucune demande.")
        return 0
    for src, txt in shown.values():
        print(f"- de {src} : {txt}")
    return 0


def pending_keys(ldir: Path, ticket: str) -> set[str]:
    keys = set()
    for lane in all_lanes(ldir):
        for req in lane["requests"]:
            target, _, text = req.partition(":")
            if target.strip() == ticket:
                keys.add(hashlib.sha1(f"{lane['ticket']}|{text.strip()}".encode()).hexdigest())
    return keys


def wait_inbox(args, ldir: Path) -> int:
    """Attend une nouvelle demande sans appeler l'IA : git fetch toutes les --interval secondes.
    À lancer en tâche de fond : la session n'est réveillée (et ne consomme des tokens) qu'à la sortie."""
    seen_path = seen_file(args.ticket)
    seen = set(json.loads(seen_path.read_text(encoding="utf-8"))) if seen_path.exists() else set()
    deadline = time.time() + args.timeout * 60
    while time.time() < deadline:
        if has_remote(ldir):
            sync(ldir)
        if pending_keys(ldir, args.ticket) - seen:
            args.wait, args.new, args.fetch = False, True, False
            return cmd_inbox(args)
        time.sleep(args.interval)
    print(f"Aucune nouvelle demande en {args.timeout} minutes.")
    return 3


def cmd_decide(args) -> int:
    repo, ldir = toplevel(), lanes_dir()
    require_lanes(ldir)
    sync(ldir)
    folder = ldir / ".agent" / "decisions"
    folder.mkdir(parents=True, exist_ok=True)
    ascii_text = unicodedata.normalize("NFKD", args.text).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_text.lower())[:40].strip("-") or "decision"
    path = folder / f"{dt.date.today().isoformat()}-{args.ticket}-{slug}.md"
    path.write_text(f"# Décision ({args.ticket})\n\n- **date**: {now()}\n- **par**: {args.by}\n- **accord de**: {args.agreed or '-'}\n\n{args.text}\n", encoding="utf-8")
    commit(ldir, f"docs(lanes): décision {args.ticket}")
    if not push(ldir):
        git(["pull", "--rebase", "origin", LANES_BRANCH], ldir)
        push(ldir)
    print(f"Décision enregistrée : {path.name}")
    return 0


def cmd_release(args) -> int:
    repo, ldir = toplevel(), lanes_dir()
    require_lanes(ldir)
    sync(ldir)
    lane = load_own(ldir, args.ticket)
    log = ldir / ".agent" / "log" / f"{dt.date.today().isoformat()}-{args.ticket}.md"
    log.write_text(
        f"# {args.ticket}\n\n- **libérée le**: {now()}\n- **proprietaire**: {lane['fields'].get('proprietaire', '?')}\n"
        f"- **branche**: {lane['fields'].get('branche', '?')}\n- **globs**: {', '.join(lane['globs'])}\n\n{args.log}\n",
        encoding="utf-8")
    git(["rm", "-q", str(lane_path(ldir, args.ticket).relative_to(ldir))], ldir)
    if lane["requests"]:
        print("Demandes encore ouvertes, recopiées dans le log :")
        print("\n".join(f"  - {r}" for r in lane["requests"]))
        with log.open("a", encoding="utf-8") as handle:
            handle.write("\n## Demandes ouvertes à la libération\n\n" + "\n".join(f"- {r}" for r in lane["requests"]) + "\n")
    if not publish(ldir, repo, args.ticket, f"chore(lanes): libère {args.ticket}", None):
        return 1
    print(f"Lane {args.ticket} libérée, log : {log.name}")
    tree = lane["fields"].get("worktree", "")
    if tree and Path(tree).resolve() != repo.resolve() and Path(tree).exists():
        print(f"Libérer le disque après commit et push : git worktree remove \"{tree}\" && git worktree prune")
    return 0


def owners_of(rel: str, ldir: Path) -> list[dict]:
    return [lane for lane in all_lanes(ldir) if any(glob_matches(g, rel) for g in lane["globs"])]


def cmd_owner(args) -> int:
    repo, ldir = toplevel(), lanes_dir()
    require_lanes(ldir)
    rel = os.path.relpath(Path(args.path).resolve(), repo).replace("\\", "/")
    owners = owners_of(rel, ldir)
    print(", ".join(f"{l['ticket']} ({l['fields'].get('proprietaire', '?')})" for l in owners) or "libre")
    return 0


def current_ticket(start: Path, lanes: list[dict], branch: str | None = None) -> str | None:
    if os.environ.get("LANE_TICKET"):
        return os.environ["LANE_TICKET"]
    if branch is None:
        branch = git(["branch", "--show-current"], start, check=False).stdout.strip()
    branch = branch.removeprefix("worktree-")
    for lane in lanes:
        if re.match(rf"^{re.escape(lane['ticket'])}($|[-_/])", branch):
            return lane["ticket"]
    return None


def decision(kind: str, reason: str) -> int:
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": kind,
                                             "permissionDecisionReason": reason}}, ensure_ascii=False))
    return 0


def cmd_guard(args) -> int:
    """Hook PreToolUse. Ne plante jamais en silence : une erreur interne demande confirmation."""
    try:
        raw = sys.stdin.buffer.read().decode("utf-8")
        if not raw.strip():
            raise ValueError("entrée du hook vide")
        return guard(json.loads(raw))  # Claude Code envoie de l'UTF-8
    except Exception as error:  # un hook qui plante ne bloque rien : on demande plutôt que de laisser passer
        return decision("ask", f"lanes.py guard a échoué ({type(error).__name__}: {error}). Vérifier la lane avant d'écrire.")


def guard(payload: dict) -> int:
    tool_input = payload.get("tool_input") or {}
    target = tool_input.get("file_path") or tool_input.get("notebook_path")
    if not target:
        return 0
    path = Path(target)
    if not path.is_absolute():
        path = Path(payload.get("cwd") or ".") / path
    folder = path.parent if path.parent.exists() else Path(payload.get("cwd") or ".")
    info = git(["rev-parse", "--path-format=absolute", "--show-toplevel", "--git-common-dir", "--abbrev-ref", "HEAD"], folder, check=False)
    lines = info.stdout.splitlines()
    if info.returncode != 0 or len(lines) < 3:
        return 0  # hors d'un dépôt git
    repo, ldir, branch = Path(lines[0]), (Path(lines[1]).parent / ".lanes").resolve(), lines[2]
    if not (ldir / ".agent" / "lanes").exists():
        return 0  # protocole non installé dans ce dépôt
    try:
        rel = os.path.relpath(path.resolve(), repo).replace("\\", "/")
    except ValueError:
        return 0
    if rel.startswith(".."):
        return 0  # hors du dépôt (par exemple le worktree .lanes lui-même)
    lanes = all_lanes(ldir)
    mine = current_ticket(folder, lanes, branch)
    owners = [l for l in owners_of(rel, ldir) if l["ticket"] != mine]
    script = ".claude/scripts/lanes.py"
    if owners:
        other = owners[0]
        return decision("deny", f"{rel} est réservé par la lane {other['ticket']} ({other['fields'].get('proprietaire', '?')}). "
                                f"Ne pas le modifier : écrire une demande avec `python {script} request {mine or '<ton-ticket>'} {other['ticket']} \"...\"`.")
    if rel in SHARED_FILES:
        return decision("ask", f"{rel} est partagé : toute modification exige l'accord des lanes concernées (AGENTS.md, Contrats d'interface).")
    if mine is None:
        if lanes:
            return decision("ask", f"Aucune lane réservée pour cette session (branche sans ticket). Réserver d'abord : `python {script} claim <ticket> --owner ... --globs ...`.")
        return 0
    own = next(l for l in lanes if l["ticket"] == mine)
    if any(glob_matches(g, rel) for g in own["forbidden"]):
        return decision("deny", f"{rel} est dans ne_touche_pas de ta lane {mine}.")
    if not any(glob_matches(g, rel) for g in own["globs"]):
        return decision("ask", f"{rel} est hors des globs de ta lane {mine}. L'ajouter d'abord : `python {script} update {mine} --add-globs {rel}`.")
    return 0


# ---------------------------------------------------------------- entrée

def main() -> int:
    if sys.argv[1:] == ["guard"]:  # chemin rapide du hook : appelé à chaque écriture de fichier
        return cmd_guard(None)
    import argparse
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init").set_defaults(func=cmd_init)
    sub.add_parser("open").set_defaults(func=cmd_open)
    p = sub.add_parser("status"); p.add_argument("--fetch", action="store_true"); p.set_defaults(func=cmd_status)
    p = sub.add_parser("check"); p.add_argument("globs", nargs="+"); p.add_argument("--ticket"); p.add_argument("--fetch", action="store_true"); p.set_defaults(func=cmd_check)
    p = sub.add_parser("claim"); p.add_argument("ticket"); p.add_argument("--owner"); p.add_argument("--globs", nargs="+", required=True)
    p.add_argument("--forbid", nargs="*"); p.add_argument("--branch"); p.add_argument("--worktree"); p.add_argument("--port"); p.add_argument("--en-cours"); p.set_defaults(func=cmd_claim)
    p = sub.add_parser("update"); p.add_argument("ticket"); p.add_argument("--etat", choices=STATES); p.add_argument("--en-cours"); p.add_argument("--bloque-par")
    p.add_argument("--add-globs", nargs="+"); p.set_defaults(func=cmd_update)
    p = sub.add_parser("request"); p.add_argument("ticket"); p.add_argument("to"); p.add_argument("text"); p.set_defaults(func=cmd_request)
    p = sub.add_parser("done"); p.add_argument("ticket"); p.add_argument("number", type=int); p.set_defaults(func=cmd_done)
    p = sub.add_parser("inbox"); p.add_argument("ticket"); p.add_argument("--fetch", action="store_true"); p.add_argument("--new", action="store_true")
    p.add_argument("--wait", action="store_true", help="attendre une nouvelle demande sans IA (tâche de fond)")
    p.add_argument("--interval", type=int, default=300, help="secondes entre 2 fetch (défaut 300)")
    p.add_argument("--timeout", type=int, default=480, help="minutes avant abandon (défaut 480)"); p.set_defaults(func=cmd_inbox)
    p = sub.add_parser("decide"); p.add_argument("ticket"); p.add_argument("text"); p.add_argument("--by", required=True); p.add_argument("--agreed"); p.set_defaults(func=cmd_decide)
    p = sub.add_parser("release"); p.add_argument("ticket"); p.add_argument("--log", required=True); p.set_defaults(func=cmd_release)
    p = sub.add_parser("owner"); p.add_argument("path"); p.set_defaults(func=cmd_owner)
    sub.add_parser("guard").set_defaults(func=cmd_guard)
    args = parser.parse_args()
    try:
        return args.func(args)
    except GitError as error:
        print(f"Erreur git : {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
