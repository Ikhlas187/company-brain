"""Hook PreToolUse (Bash) : laisse passer seulement des commandes git sûres (liste d'autorisation).

Portée : garde-fou contre les erreurs d'un Claude de bonne foi, pas une barrière contre un
contournement volontaire (un interpréteur comme python -c peut toujours lancer git). La seule
garantie est la protection de main côté GitHub. Ne plus élargir les règles à chaque contournement
signalé : voir SKILL.md, section 6.

- push : seulement `git [-C <dossier>] push [-u|--set-upstream] <remote> <branche>`
  ou `<branche>:<branche>`, avec une branche nommée en clair, jamais main ou master.
  Tout le reste est refusé : push sans destination, HEAD, @, jokers, options.
- commit : refusé avec --no-verify (même abrégé) ou -n (même groupé).
- config : lecture libre (--get, --get-all, --list, -l), écriture de user.name et
  user.email seulement.
- option globale de git autre que -C (-c, --git-dir, --config-env…) : refusé.
- sous-commande hors de la liste connue (alias possible) : refusé.
- push « <branche> » sans « : » alors que remote.<nom>.push est configuré : refusé.
- git cité dans les arguments d'un autre programme (bash -c, xargs, eval) : refusé.
- redirection (>, >>) vers .git/ ou un fichier gitconfig : refusé.
Code de sortie 2 = refus, message sur stderr. Défense en profondeur : la protection de
main côté GitHub reste la seule garantie pour les humains.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys

PROTECTED = {"main", "master"}
RISKY = {"push", "commit", "config"}
SAFE_PUSH_FLAGS = {"-u", "--set-upstream"}
SAFE_CONFIG_WRITES = {"user.name", "user.email"}
CONFIG_READ_FLAGS = {"--get", "--get-all", "--get-regexp", "--list", "-l", "--show-origin", "--show-scope"}
TEXT_COMMANDS = {"echo", "printf", "grep", "rg", "findstr", "cat"}
SAFE_SUBCOMMANDS = {
    "push", "commit", "config", "status", "add", "diff", "log", "fetch", "pull", "merge", "checkout", "switch",
    "branch", "restore", "stash", "show", "rev-parse", "worktree", "remote", "init", "clone", "tag", "rebase",
    "reset", "rm", "mv", "ls-files", "blame", "cherry-pick", "grep", "shortlog", "describe", "ls-remote", "help",
    "ls-tree", "cat-file", "rev-list", "for-each-ref", "show-ref", "symbolic-ref", "merge-base", "name-rev",
    "check-ignore", "count-objects", "version", "revert", "range-diff", "whatchanged", "reflog",
}
# Options qui lancent un programme ou écrivent hors du dépôt, refusées pour toute sous-commande (préfixe accepté par git).
DANGEROUS_OPTS = ("--upload-pack", "--receive-pack", "--exec", "--config", "--template", "--separate-git-dir",
                  "--open-files-in-pager", "--output", "--ext-diff", "--textconv", "--extcmd", "--tool")
# Lettres d'options courtes dangereuses : refusées seules, groupées (-qu) ou avec valeur collée (-Ovim).
DANGEROUS_SHORT = {"clone": "uc", "ls-remote": "u", "grep": "O", "init": "c", "rebase": "xi"}
# Variables qui changent où git lit sa config (en plus de GIT_*).
CONFIG_ENV = {"HOME", "XDG_CONFIG_HOME", "PREFIX", "USERPROFILE", "HOMEDRIVE", "HOMEPATH"}
# Interpréteurs qui exécutent un texte : refusés avec -c (ou équivalent) ou sans fichier de script.
SHELLS = {"bash", "sh", "zsh", "dash", "ksh", "fish", "busybox", "pwsh", "powershell", "cmd"}
REDIRECT_RE = re.compile(r"^(\d*|&)>>?")
GIT_PATH_RE = re.compile(r"(^|[\\/])\.git([\\/]|$)|gitconfig|(^|[\\/])git[\\/](config|attributes|ignore)", re.IGNORECASE)
WRITE_COMMANDS = {"tee", "cp", "mv", "sed", "dd", "install", "ln", "touch", "rm"}
BRANCH_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._/-]*")
REMOTE_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
# Fin du nom seulement : le découpage retire les antislashs d'un chemin Windows non quoté.
GIT_NAME = re.compile(r"git(\.exe)?$", re.IGNORECASE)


state = {"cd": False}  # cd ou -C vu dans la commande : config du bon dossier non vérifiable


def refuse(reason: str) -> None:
    sys.stderr.write(f"Commande git refusée : {reason}. Passe par une branche de tâche et une PR.\n")
    sys.exit(2)


def safe_branch(name: str) -> bool:
    if not BRANCH_RE.fullmatch(name) or ".." in name or name.upper() == "HEAD":
        return False
    lowered = name.lower()
    if lowered.startswith(("refs/", "heads/")):
        return False
    return lowered not in PROTECTED


def push_mapping_configured(remote: str, cwd: str | None) -> bool:
    try:
        out = subprocess.run(["git", "config", "--get-all", f"remote.{remote}.push"], cwd=cwd,
                             capture_output=True, text=True, timeout=5)
    except Exception:
        return True
    return bool(out.stdout.strip())


def check_push(args: list[str], cwd: str | None) -> None:
    rest = [a for a in args if a not in SAFE_PUSH_FLAGS]
    if any(a.startswith("-") for a in rest):
        refuse("option de push non autorisée")
    if len(rest) != 2:
        refuse("push sans « <remote> <branche> » explicite")
    remote, spec = rest
    if not REMOTE_RE.fullmatch(remote):
        refuse(f"remote « {remote} »")
    src, sep, dst = spec.partition(":")
    if not safe_branch(src) or (sep and not safe_branch(dst)):
        refuse(f"destination « {spec} » (main, HEAD, @, joker ou nom inhabituel)")
    if not sep and (state["cd"] or push_mapping_configured(remote, cwd)):
        refuse(f"remote.{remote}.push est configuré : écris « {src}:{src} »")


def check_commit(args: list[str]) -> None:
    for a in args:
        name = a.split("=", 1)[0]
        if name.startswith("--") and len(name) >= 4 and "--no-verify".startswith(name):
            refuse("--no-verify interdit")
        if re.fullmatch(r"-[a-zA-Z]*n[a-zA-Z]*", a):
            refuse("-n (--no-verify) interdit")


def check_config(args: list[str]) -> None:
    if any(a in CONFIG_READ_FLAGS for a in args):
        if any(a.startswith("-") and a not in CONFIG_READ_FLAGS for a in args):
            refuse("option de config non autorisée")
        return
    positional = [a for a in args if not a.startswith("-")]
    if any(a.startswith("-") for a in args) or len(positional) != 2 or positional[0].lower() not in SAFE_CONFIG_WRITES:
        refuse("écriture de config non autorisée (seulement user.name et user.email)")


def check_segment(tokens: list[str], cwd: str | None) -> None:
    while tokens and (re.match(r"^\w+=", tokens[0]) or tokens[0] in {"env", "sudo", "command"}):
        var = tokens[0].split("=", 1)[0].upper()
        if var.startswith("GIT_") or var in CONFIG_ENV:
            refuse(f"variable {var} (change la config de git)")
        tokens = tokens[1:]
    if not tokens:
        return
    if tokens[0] in {"export", "declare", "set", "setx", "typeset", "unset"} and any("GIT_" in t.upper() or t.split("=", 1)[0].upper() in CONFIG_ENV for t in tokens[1:]):
        refuse("variable GIT_*, HOME ou XDG_CONFIG_HOME modifiée")

    for k, t in enumerate(tokens):
        m = REDIRECT_RE.match(t)
        if m:
            target = t[m.end():] or (tokens[k + 1] if k + 1 < len(tokens) else "")
            if GIT_PATH_RE.search(target):
                refuse("redirection vers .git ou un fichier gitconfig")
    if tokens[0].lower() in WRITE_COMMANDS and any(GIT_PATH_RE.search(t) for t in tokens[1:]):
        refuse(f"écriture dans .git ou un gitconfig par « {tokens[0]} »")
    if tokens[0] in {"cd", "pushd"}:
        state["cd"] = True
    # Nom de commande calculé ($G, `…`, joker) : impossible de savoir si c'est git.
    if re.search(r"[$`*?\[{]", tokens[0]):
        refuse(f"nom de commande calculé « {tokens[0]} »")
    if tokens[0].lower() in {"eval", "source", "."}:
        refuse(f"« {tokens[0]} » exécute un texte")
    shell = re.split(r"[\\/]", tokens[0])[-1].lower().removesuffix(".exe")
    if shell in SHELLS:
        # « /c » est une option seulement pour cmd et PowerShell ; ailleurs « /chemin/script.sh » est un fichier.
        prefixes = ("-", "/") if shell in {"cmd", "pwsh", "powershell"} else ("-",)
        options = [t for t in tokens[1:] if t.startswith(prefixes)]
        scripts = [t for t in tokens[1:] if not t.startswith(prefixes)]
        if any(re.match(r"^(-[A-Za-z]*c|--?command|-e(nc|ncodedcommand)?$|/c$|/k$)", t, re.IGNORECASE) for t in options) or not scripts:
            refuse(f"« {tokens[0]} » avec un code en texte ou lu sur l'entrée standard : écris un fichier de script")
    if not GIT_NAME.search(tokens[0]):
        if tokens[0].lower() in TEXT_COMMANDS:
            return
        # git caché derrière un autre programme : analyse impossible, donc refus.
        if any(re.search(r"\bgit(\.exe)?\b", t, re.IGNORECASE) for t in tokens[1:]):
            refuse(f"git lancé à l'intérieur de « {tokens[0]} »")
        return

    i = 1
    if i < len(tokens) and tokens[i] in {"--version", "--help", "--exec-path"} and len(tokens) == 2:
        return
    while i < len(tokens) and tokens[i].startswith("-"):
        if tokens[i] != "-C" or i + 1 >= len(tokens):
            refuse(f"option globale de git {tokens[i]} (seul -C est autorisé)")
        state["cd"] = True  # dossier réel incertain : le push devra être en <b>:<b>
        i += 2
    if i >= len(tokens):
        return
    sub, args = tokens[i], tokens[i + 1 :]
    # Valeur calculée ($X, $(…), `…`) : inconnue avant l'exécution, donc refusée là où elle compte.
    if any(a.startswith("-") and re.search(r"[$`]", a.split("=", 1)[0]) for a in args):
        refuse(f"option de git {sub} calculée à l'exécution")
    if sub in {"push", "config"} and any(re.search(r"[$`]", a) for a in args):
        refuse(f"argument de git {sub} calculé à l'exécution")
    if sub not in SAFE_SUBCOMMANDS:
        refuse(f"sous-commande git « {sub} » inconnue (alias possible)")
    for a in args:
        name = a.split("=", 1)[0]
        if (name.startswith("--") and len(name) >= 4 and any(o.startswith(name) for o in DANGEROUS_OPTS)) \
                or (re.match(r"^-[A-Za-z]", a) and any(ch in a[1:] for ch in DANGEROUS_SHORT.get(sub, ""))):
            refuse(f"option « {name} » de git {sub} (lance un programme ou écrit hors du dépôt)")
    if sub == "rebase" and any(a.startswith("--") and len(a.split("=")[0]) >= 4 and
                               ("--exec".startswith(a.split("=")[0]) or "--interactive".startswith(a.split("=")[0])) for a in args):
        refuse("rebase avec --exec ou en interactif")
    if sub == "push":
        check_push(args, cwd)
    elif sub == "commit":
        check_commit(args)
    elif sub == "config":
        check_config(args)


def main() -> None:
    raw = sys.stdin.read()
    if not raw.strip():
        refuse("entrée du hook vide")
    try:
        data = json.loads(raw)
        command = (data.get("tool_input") or {}).get("command", "")
        cwd = data.get("cwd")
    except Exception:
        refuse("entrée du hook illisible")
    for segment in split_segments(command):
        check_segment(segment, cwd)


def split_segments(command: str) -> list[list[str]]:
    """Découpe comme bash : guillemets simples et doubles, antislash, ; & | et retour à la ligne hors
    guillemets, $( ) ` ` <( ) analysés comme des commandes à part (même entre guillemets doubles),
    # seulement en début de mot. Commande mal équilibrée contenant git : refus."""
    segments: list[list[str]] = []
    tokens: list[str] = []
    buf: list[str] = []
    started = False
    state = "N"  # N : hors guillemets, S : guillemets simples, D : guillemets doubles
    stack: list[tuple[str, str]] = []  # (état à retrouver, type : quote, subst, tick)

    def flush_token() -> None:
        nonlocal buf, started
        if started:
            tokens.append("".join(buf))
        buf, started = [], False

    def flush_segment() -> None:
        nonlocal tokens
        flush_token()
        if tokens:
            segments.append(tokens)
        tokens = []

    def open_sub(kind: str) -> None:
        # La commande extérieure est mise de côté intacte ; l'intérieur est analysé comme un segment à part.
        nonlocal state, tokens, buf, started
        stack.append((state, kind, tokens, buf))
        tokens, buf, started, state = [], [], False, "N"

    def close_sub() -> None:
        # Retour à la commande extérieure : le mot en cours porte le marqueur « $(…) » (valeur inconnue).
        nonlocal state, tokens, buf, started
        flush_segment()
        state, _, tokens, buf = stack.pop()
        buf = buf + ["$(…)"]
        started = True

    heredocs: list[tuple[str, bool, bool]] = []  # (délimiteur, entre guillemets, <<-)

    def read_heredoc_word(j: int, dash: bool) -> int:
        if j < n and command[j] == "-" and not dash:
            dash, j = True, j + 1
        while j < n and command[j] in " \t":
            j += 1
        word, quoted = [], False
        while j < n and command[j] not in " \t\n;&|<>()":
            ch = command[j]
            if ch in "'\"":
                quoted = True
                end = command.find(ch, j + 1)
                if end == -1:
                    refuse("délimiteur de heredoc mal fermé")
                word.append(command[j + 1:end])
                j = end + 1
            elif ch == "\\":
                quoted = True
                word.append(command[j + 1:j + 2])
                j += 2
            else:
                word.append(ch)
                j += 1
        if not word:
            refuse("heredoc sans délimiteur")
        heredocs.append(("".join(word), quoted, dash))
        return j

    def skip_heredoc_bodies(j: int) -> int:
        # Le corps n'est pas du shell, sauf $( ) et ` ` quand le délimiteur n'est pas entre guillemets.
        for word, quoted, dash in heredocs:
            body = []
            while True:
                if j >= n:
                    refuse("heredoc sans ligne de fin")
                end = command.find("\n", j)
                end = n if end == -1 else end
                line = command[j:end]
                j = end + 1
                if (line.lstrip("\t") if dash else line) == word:
                    break
                body.append(line)
            text = "\n".join(body)
            if not quoted and ("$(" in text or "`" in text) and "git" in text.lower():
                refuse("commande git dans le corps d'un heredoc")
        heredocs.clear()
        return min(j, n)

    i, n = 0, len(command)
    while i < n:
        c = command[i]
        nxt = command[i + 1] if i + 1 < n else ""
        if state == "S":
            if c == "'":
                state = stack.pop()[0]
            else:
                buf.append(c)
        elif state == "D":
            if c == "\\" and nxt == "\n":
                i += 1
            elif c == "\\" and nxt in '$`"\\':
                buf.append(nxt)
                i += 1
            elif c == '"':
                state = stack.pop()[0]
            elif c == "$" and nxt == "(":
                open_sub("subst")
                i += 1
            elif c == "`":
                open_sub("tick")
            else:
                buf.append(c)
        else:
            if c == "\\" and nxt == "\n":
                i += 1
            elif c == "\\":
                buf.append(nxt)
                started = True
                i += 1
            elif c == "'":
                stack.append(("N", "quote"))
                state, started = "S", True
            elif c == '"':
                stack.append(("N", "quote"))
                state, started = "D", True
            elif c == "#" and not started:
                while i < n and command[i] != "\n":
                    i += 1
                continue
            elif c in "$<>" and nxt == "(":
                open_sub("subst")
                i += 1
            elif c == "`":
                if stack and stack[-1][1] == "tick":
                    close_sub()
                else:
                    open_sub("tick")
            elif c == ")":
                if stack and stack[-1][1] == "subst":
                    close_sub()
                else:
                    flush_segment()
            elif c in "<>" or (c == "&" and nxt == ">"):
                prefix = "".join(buf) if started and "".join(buf).isdigit() else None
                if prefix is None:
                    flush_token()
                    prefix = ""
                else:
                    buf, started = [], False
                op = prefix
                while i < n and command[i] in "<>&|":
                    op += command[i]
                    i += 1
                tokens.append(op)
                if op.lstrip("0123456789") in {"<<", "<<-"}:
                    i = read_heredoc_word(i, op.endswith("-"))
                continue
            elif c == "\n" and heredocs:
                i = skip_heredoc_bodies(i + 1)
                flush_segment()
                continue
            elif c in ";&|\n(":
                flush_segment()
            elif c in " \t\r":
                flush_token()
            else:
                buf.append(c)
                started = True
        i += 1
    if state != "N" or stack:
        if "git" in command.lower():
            refuse("commande git mal équilibrée (guillemets ou parenthèses), impossible à analyser")
    flush_segment()
    return segments


if __name__ == "__main__":
    main()
