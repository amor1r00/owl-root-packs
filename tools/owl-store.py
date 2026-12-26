#!/usr/bin/env python3
"""owl-store: takes extensions of others into the OWL ROOT store. It runs in Kali, for the
team, and in the store's repository for every request.

  owl-store check <id>                  gets the source, builds it, tests it, and reports
  owl-store build <id>                  the same, then writes extensions/<id>/<version>.owlx
  owl-store request <base> [--author X] checks what a request changes against the repository
                                        as it was in the folder <base>
  owl-store pack <id>                   checks a pack of moving backdrops
  owl-store verify <publisher>          looks for the publisher's mark on their own site

--repo PATH: the store's folder (default: this one). --report FILE: also writes the report
there, as Markdown.

An author sends where the source is and which commit, never a built file. What users install
is made here from that source, in a box without network, so it is what was read. A pack of
moving backdrops holds no code, so its file itself is sent. A problem stops the request. A note
is something a person has to look at.
"""
import argparse
import ast
import importlib.machinery
import importlib.util
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unicodedata
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))


def tool():
    """owl-ext, which holds the rules and the box: beside this file in the store's repository."""
    path = next(p for p in (HERE + "/owl-ext", HERE + "/../sdk/owl-ext.py") if os.path.exists(p))
    loader = importlib.machinery.SourceFileLoader("owl_ext", path)
    m = importlib.util.module_from_spec(importlib.util.spec_from_loader("owl_ext", loader))
    sys.dont_write_bytecode = True
    loader.exec_module(m)
    return m


def scenes():
    """owl_backdrop, which holds the limits of backdrops: beside this file, or in sdk."""
    path = next(p for p in (HERE + "/owl_backdrop.py", HERE + "/../sdk/backdrop/owl_backdrop.py") if os.path.exists(p))
    spec = importlib.util.spec_from_file_location("owl_backdrop", path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


ext = tool()
VERSION = re.compile(r"(0|[1-9]\d{0,4})\.(0|[1-9]\d{0,4})\.(0|[1-9]\d{0,4})")
ID = re.compile(r"[a-z0-9][a-z0-9-]{0,39}\.[a-z0-9][a-z0-9-]{0,39}\Z")
PUBLISHER = re.compile(r"[a-z0-9][a-z0-9-]{0,39}\Z")
SOURCE = re.compile(r"https://(github\.com|gitlab\.com|codeberg\.org)/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+\Z")
COMMIT = re.compile(r"[0-9a-f]{40}\Z")
FOLDER = re.compile(r"([A-Za-z0-9_][A-Za-z0-9_.-]*(/[A-Za-z0-9_][A-Za-z0-9_.-]*){0,7})?\Z")
# Names people would take for somebody else. A publisher proves it is them, and the team adds it.
RESERVED = set("""owl owlroot owl-root nightroot night-root kali kalilinux kali-linux offsec offensive-security debian ubuntu linux microsoft windows google
apple github gitlab anthropic claude openai nmap wireshark metasploit rapid7 burp burpsuite portswigger hashcat john openwall sqlmap owasp zap gobuster ffuf
admin administrator official security support team store system root test example""".split())
OURS = {"nightroot"}
UNPACKED = 50 << 20
COMPILED = [(b"\x7fELF", "a Linux program"), (b"MZ", "a Windows program"), (b"\xca\xfe\xba\xbe", "a Java or macOS program"), (b"\xcf\xfa\xed\xfe", "a macOS program"), (b"\0asm", "WebAssembly"), (b"\x1bLua", "compiled Lua"), (b"!<arch>\n", "a compiled library")]
HIDDEN = re.compile("[\u00ad\u061c\u200b-\u200f\u2028-\u202e\u2060-\u2069\ufeff]")
LOOK = {
    ".py": [(r"\b(socket|ctypes|cffi|multiprocessing|pty|marshal|pickle|importlib)\b", "uses {0}")],
    ".lua": [(r"\b(loadstring|load|loadfile|dofile)\s*[({\"']", "runs text as code: {0}"), (r"\b(os\.execute|io\.popen|package\.loadlib|debug\.\w+)", "uses {0}")],
    ".c": [(r"\b(system|popen|exec[lv]p?e?|fork|dlopen|dlsym|socket|mprotect|ptrace|syscall)\s*\(", "calls {0}"), (r"\b(asm|__asm__)\b", "holds assembly")],
    "Makefile": [(r"\b(curl|wget|git|ssh|nc|base64|python3?|perl|eval)\b", "runs {0} while building")],
}
for more in (".cc", ".cpp", ".cxx", ".h", ".hpp"):
    LOOK[more] = LOOK[".c"]


class Stop(Exception):
    pass


class Report:
    def __init__(self, title):
        self.title, self.problems, self.notes, self.facts = title, [], [], []

    def text(self):
        out = [f"## {self.title}", "", "**Refused until fixed**" if self.problems else "**Passed. A person from the team looks at it next**", ""]
        for name, items in (("Problems", self.problems), ("To look at", self.notes), ("Facts", self.facts)):
            if items:
                out += [f"### {name}", ""] + [f"- {i}" for i in dict.fromkeys(items)] + [""]
        return "\n".join(out)


def quiet(s, most=200):
    """Something a stranger wrote, safe inside a report: one line, no Markdown, no mentions."""
    s = "".join(c for c in str(s) if c.isprintable() and not HIDDEN.match(c))[:most]
    return "`" + s.replace("`", "'") + "`"


def read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def submission(repo, id):
    if not ID.match(id):
        raise Stop(f"{quiet(id)} is not an id: publisher.name")
    path = os.path.join(repo, "extensions", id, "submission.json")
    try:
        x = read_json(path)
    except FileNotFoundError:
        raise Stop(f"extensions/{id}/submission.json is missing")
    except ValueError as e:
        raise Stop(f"extensions/{id}/submission.json: {quiet(e)}")
    if not isinstance(x, dict) or set(x) - {"source", "commit", "folder"} or not all(isinstance(v, str) for v in x.values()):
        raise Stop("submission.json holds source, commit and, when the extension is not at the top, folder")
    if not SOURCE.match(x.get("source", "")) or x["source"].endswith(".git"):
        raise Stop("source is https://github.com/<who>/<project> (or gitlab.com, codeberg.org), without .git")
    if not COMMIT.match(x.get("commit", "")):
        raise Stop("commit is the full 40 characters; a branch or a tag can move")
    if not FOLDER.match(x.get("folder", "")) or ".." in x.get("folder", "").split("/"):
        raise Stop("folder is a path inside the project")
    return x


def fetch(x, into, origin=None):
    """The files of one commit. Nothing is checked out: no hooks, filters or submodules run."""
    os.mkdir(into + "/files")
    os.mkdir(into + "/history")
    env = {**os.environ, "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0", "GIT_ASKPASS": "/bin/true"}
    git = lambda *a, at="files": subprocess.run(["git", "-C", f"{into}/{at}", "-c", "core.hooksPath=/dev/null", "-c", "protocol.allow=never", "-c", "protocol.https.allow=always", *(["-c", "protocol.file.allow=always"] if origin else []), *a], env=env, capture_output=True, timeout=180)
    git("init", "-q", "--bare", ".")
    got = git("fetch", "-q", "--depth", "1", "--no-tags", origin or x["source"], x["commit"])
    if got.returncode:
        raise Stop(f"the commit could not be fetched from {x['source']}: {quiet(got.stderr.decode(errors='replace').strip()[-200:])}")
    # GitHub also gives out, under a project's address, commits that are only in somebody's fork.
    git("init", "-q", "--bare", ".", at="history")
    git("fetch", "-q", "--filter=tree:0", "--no-tags", origin or x["source"], "+refs/heads/*:refs/heads/*", "+refs/tags/*:refs/tags/*", at="history")
    if not git("for-each-ref", "--count=1", "--contains", x["commit"], at="history").stdout.strip():
        raise Stop("the commit is on no branch or tag of that project")
    where = f"{x['commit']}:{x['folder']}" if x.get("folder") else x["commit"]
    kept = git("archive", "--format=tar", where)
    if kept.returncode:
        raise Stop(f"the project has no folder {quiet(x.get('folder', ''))} at that commit")
    if len(kept.stdout) > UNPACKED:
        raise Stop("the source is larger than 50 MiB")
    return kept.stdout


def unpack(data, into):
    links = []
    with tarfile.open(fileobj=io.BytesIO(data)) as t:
        for m in t.getmembers():
            if m.issym() or m.islnk():
                links.append(m.name)
            elif m.isfile() or m.isdir():
                t.extract(m, into, filter="data")
    return links


def files_of(folder):
    for top, dirs, names in os.walk(folder):
        dirs.sort()
        for n in sorted(names):
            path = os.path.join(top, n)
            yield os.path.relpath(path, folder), path


def entropy(b):
    return -sum(n / len(b) * math.log2(n / len(b)) for n in (b.count(bytes([i])) for i in range(256)) if n) if b else 0


def look(folder, r):
    """What the source holds that a person should see, and what it may not hold at all."""
    for name, path in files_of(folder):
        with open(path, "rb") as f:
            body = f.read()
        shown = quiet(name)
        what = next((w for magic, w in COMPILED if body.startswith(magic)), "compiled Python" if name.endswith((".pyc", ".pyo")) else None)
        if what:
            r.problems.append(f"{shown} is {what}. Send its source; the store builds it.")
            continue
        try:
            text = body.decode("utf-8")
            assert "\0" not in text
        except (UnicodeDecodeError, AssertionError):
            r.notes.append(f"{shown} is not text ({len(body)} bytes, entropy {entropy(body[:1 << 20]):.1f} of 8)")
            continue
        if name in ("LICENSE", "COPYING") or name.endswith((".md", ".txt", ".json")):
            continue
        if HIDDEN.search(text):
            r.problems.append(f"{shown} holds invisible characters, or ones that change the order text is read in. Write them as escapes.")
        longest = max(map(len, text.split("\n")), default=0)
        if longest > 1_000:
            r.notes.append(f"{shown} has a line of {longest} characters: is it generated or hidden code?")
        if re.search(r"[A-Za-z0-9+/=]{300,}|(\\x[0-9a-fA-F]{2}){80,}", text):
            r.notes.append(f"{shown} holds a long encoded text: what is in it?")
        kind = "Makefile" if os.path.basename(name) == "Makefile" else os.path.splitext(name)[1].lower()
        if kind == ".py":
            python(text, shown, r)
        for pattern, say in LOOK.get(kind, []):
            for found in sorted({m[0].rstrip("({\"' ") for m in re.finditer(pattern, text)}):
                r.notes.append(f"{shown} {say.format(found)}")


def python(text, shown, r):
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError, RecursionError) as e:
        r.problems.append(f"{shown} is not valid Python: {quiet(e)}")
        return
    for n in ast.walk(tree):
        if isinstance(n, ast.Call):
            f = n.func
            name = f.id if isinstance(f, ast.Name) else f"{f.value.id}.{f.attr}" if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) else ""
            if name in ("eval", "exec", "compile", "__import__") or name.startswith(("subprocess.", "os.system", "os.popen", "os.exec", "os.spawn", "os.fork")):
                r.notes.append(f"{shown} line {n.lineno} calls {name}")
            elif name == "getattr" and len(n.args) > 1 and not isinstance(n.args[1], ast.Constant):
                r.notes.append(f"{shown} line {n.lineno} chooses what to call by a computed name")


# ---- building ----
def make(folder, r):
    """Runs the author's Makefile in a box: no network, nothing of this computer but /usr."""
    given = {}
    exec(ext.part("box.py").split("\ntry:\n    main()")[0], given)  # its functions, without starting a box
    argv = [given["find"]("bwrap") or "bwrap", "--unshare-all", "--unshare-user", "--disable-userns", "--die-with-parent", "--new-session", "--cap-drop", "ALL", "--hostname", "build",
            "--clearenv", "--setenv", "PATH", "/usr/bin", "--setenv", "HOME", "/tmp", "--setenv", "LANG", "C.UTF-8", "--setenv", "SOURCE_DATE_EPOCH", "0",
            "--ro-bind", "/usr", "/usr", "--tmpfs", "/usr/local", "--symlink", "usr/bin", "/bin", "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib64", "/lib64",
            "--ro-bind-try", "/etc/alternatives", "/etc/alternatives", "--proc", "/proc", "--dev", "/dev", "--size", str(512 << 20), "--tmpfs", "/tmp",
            "--bind", folder, "/src", "--chdir", "/src", "--seccomp", str(given["given"](given["seccomp"]())), "--",
            "/usr/bin/prlimit", "--nproc=256", "--core=0", f"--fsize={64 << 20}", "--cpu=300", "--", "/usr/bin/make", "-s"]
    try:
        p = subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600, pass_fds=[int(argv[argv.index("--seccomp") + 1])])
    except subprocess.TimeoutExpired:
        r.problems.append("make took more than ten minutes")
        return
    if p.returncode:
        r.problems.append("make failed without network, on Kali's own compiler: " + quiet(p.stdout.decode(errors="replace").strip()[-600:], 600))


def version(v):
    return tuple(map(int, v.split(".")))


def reviews(repo, id):
    path = os.path.join(repo, "extensions", id, "review.json")
    return read_json(path)["versions"] if os.path.exists(path) else {}


def like(a, b):
    """Whether one name could be read as the other."""
    def plain(s):
        s = "".join(c for c in unicodedata.normalize("NFKD", s.lower()) if c.isalnum())
        for x, y in (("0", "o"), ("1", "l"), ("i", "l"), ("5", "s"), ("rn", "m"), ("vv", "w")):
            s = s.replace(x, y)
        return s
    a, b = plain(a), plain(b)
    if a == b:
        return True
    if min(len(a), len(b)) < 5 or abs(len(a) - len(b)) > 1:
        return False
    short, long = sorted((a, b), key=len)
    if len(short) == len(long):
        return sum(x != y for x, y in zip(a, b)) == 1
    return any(long[:i] + long[i + 1:] == short for i in range(len(long)))


def who(repo, name, r, claimed=None, where="owl.json"):
    """The publisher's own file; the rules of names."""
    try:
        p = read_json(os.path.join(repo, "publishers", name + ".json"))
    except (OSError, ValueError):
        r.problems.append(f"publishers/{name}.json is missing or is not JSON")
        return None
    good = isinstance(p, dict) and set(p) <= {"name", "github", "url"} and isinstance(p.get("name"), str) and isinstance(p.get("github"), list) and p["github"] and all(isinstance(g, str) for g in p["github"])
    if not good or ("url" in p and not re.match(r"https://[a-z0-9.-]+(/[\w./-]*)?\Z", str(p["url"]))):
        r.problems.append(f'publishers/{name}.json holds "name", "github" (a list of accounts) and, if there is one, "url" (https)')
        return None
    if name in RESERVED - OURS or any(like(name, x) for x in RESERVED if len(x) > 4 and name != x and name not in OURS):
        r.problems.append(f"the name {quiet(name)} is reserved, or reads like one that is. If it is yours, open an issue first.")
    for other in sorted(os.listdir(os.path.join(repo, "publishers"))):
        o = other[:-5]
        if other.endswith(".json") and o != name and (like(o, name) or like(read_json(os.path.join(repo, "publishers", other)).get("name", ""), p["name"])):
            r.problems.append(f"{quiet(name)} reads like the publisher {quiet(o)}, who is already here")
    if claimed is not None and claimed != p["name"]:
        r.problems.append(f"{where} says the publisher is {quiet(claimed)}, and publishers/{name}.json says {quiet(p['name'])}")
    return p


def check(repo, id, r, origin=None):
    """Everything a machine can say about a submission. Returns the packed extension, or None."""
    x = submission(repo, id)
    r.facts += [f"Source: {x['source']} at {x['commit']}" + (f", folder {quiet(x['folder'])}" if x.get("folder") else "")]
    top = tempfile.mkdtemp(prefix="owl-store-")
    try:
        os.mkdir(top + "/git")
        os.mkdir(top + "/src")
        for name in unpack(fetch(x, top + "/git", origin), top + "/src"):
            r.problems.append(f"{quiet(name)} is a link. Put the file itself there.")
        src = top + "/src"
        look(src, r)
        names = {n for n, _ in files_of(src)}
        if not any(n.split(".")[0].upper() in ("LICENSE", "LICENCE", "COPYING") for n in names if "/" not in n):
            r.problems.append("there is no LICENSE file: say how others may use the source")
        if not any(n.startswith("tests/") and n.endswith(".json") for n in names):
            r.problems.append("there are no tests (tests/*.json)")
        try:
            m = read_json(src + "/owl.json")
            compiled = m["runtime"]["type"] == "binary"
        except (OSError, ValueError, KeyError, TypeError):
            r.problems.append("owl.json is missing or cannot be read")
            return None
        if compiled and not r.problems:
            if "Makefile" in names:
                before = {n: open(p, "rb").read() for n, p in files_of(src)}
                make(src, r)
                now = {n: b"" if os.path.islink(p) else open(p, "rb").read() for n, p in files_of(src)}
                if any(now.get(n) != b for n, b in before.items()):
                    r.problems.append("make changed or removed a file of the source")
                more = [n for n in now.keys() - before.keys() if n != m["runtime"].get("main") and not n.endswith((".o", ".d"))]
                if more:
                    r.problems.append(f"make wrote more than runtime.main: {', '.join(map(quiet, sorted(more)[:5]))}")
            else:
                r.problems.append("a compiled extension needs a Makefile that builds it")
        if r.problems:
            return None
        try:
            text = ext.packed(src)
            r.problems += [quiet(p, 400) for p in ext.problems(text)]
        except ext.Stop as e:
            r.problems.append(quiet(e, 400))
        if r.problems:
            return None
        m = json.loads(text)["manifest"]
        judge(repo, id, m, x, r)
        if not r.problems:
            try_out(src, text, m, r)
        r.facts += [f"{quiet(m['name']['en'])} {m['version']}, {m['runtime']['type']}, {len(text) // 1024 + 1} KB", "Permissions: " + (", ".join(m["permissions"]) or "none"),
                    "Commands: " + (", ".join(quiet(c["title"]["en"]) for c in m["contributes"].get("commands", [])) or "none"),
                    "Reads the output of: " + (", ".join(p["program"] for p in m["contributes"].get("parsers", [])) or "nothing"),
                    "Files: " + ", ".join(f"{quiet(n)} {os.path.getsize(p)} B" for n, p in list(files_of(src))[:60])]
        return None if r.problems else (text, m, x)
    finally:
        shutil.rmtree(top, ignore_errors=True)


def pack(repo, id, r, new=None):
    """What a machine can say about a pack of backdrops. `new`: the version that is sent."""
    if not ID.match(id):
        raise Stop(f"{quiet(id)} is not an id: publisher.name")
    top = os.path.join(repo, "packs", id)
    there = [n for n in (os.listdir(top) if os.path.isdir(top) else []) if n.endswith(".owlpack")]
    if not there or any(not VERSION.fullmatch(n[:-8]) for n in there):
        raise Stop(f"packs/{id} holds files named by their version: 1.0.0.owlpack")
    newest = new or max((n[:-8] for n in there), key=version)
    path = os.path.join(top, newest + ".owlpack")
    if os.path.getsize(path) > 2 << 20:
        raise Stop("the pack is larger than 2 MiB")
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except UnicodeDecodeError:
        raise Stop("the pack is not text")
    r.problems += [quiet(p, 300) for p in scenes().problems(text)]
    if r.problems:
        return
    p = json.loads(text)
    if (p["id"], p["packVersion"]) != (id, newest):
        r.problems.append(f"the file says it is {quiet(p['id'])} {quiet(p['packVersion'])}, and its place says {id} {newest}")
    who(repo, id.split(".")[0], r, p["publisher"], "the pack")
    older = [n[:-8] for n in there if n[:-8] != newest]
    if older and version(newest) <= max(map(version, older)):
        r.problems.append(f"{newest} is not higher than {max(older, key=version)}")
    for k in ("name_en", "description_ar", "description_en"):
        if k not in p:
            r.notes.append(f"it has no {k}")
    words = [w for b in p["backdrops"] for w in b.get("words", {}).get("list", [])]
    if words:
        r.notes.append("its words, to read: " + ", ".join(map(quiet, words)))
    r.notes.append("open it in the application: is it the author's own, is it what it says, and is it pleasant to look at?")
    r.facts += [f"{quiet(p['name'])} {newest}, {len(text) // 1024 + 1} KB, no code", "Scenes: " + ", ".join(f"{quiet(b['name'])} ({len(b['points']) * 3 // 4 // 16} points)" for b in p["backdrops"])]


def judge(repo, id, m, x, r):
    if m["id"] != id:
        r.problems.append(f"owl.json says the id is {quiet(m['id'])}, and the folder is {id}")
    who(repo, id.split(".")[0], r, m["publisher"])
    if os.path.isdir(os.path.join(repo, "packs", id)):
        r.problems.append(f"{id} is already a content pack; choose another id")
    old = reviews(repo, id)
    if old:
        last = max(old, key=version)
        if version(m["version"]) <= version(last):
            r.problems.append(f"version {m['version']} is not above {last}, which is published")
        try:
            before = read_json(os.path.join(repo, "extensions", id, last + ".owlx"))["manifest"]
            new = [p for p in m["permissions"] if p not in before["permissions"]]
            if new:
                r.notes.append(f"asks for more than {last} did: {', '.join(new)}")
        except (OSError, ValueError, KeyError):
            pass
        if old[last].get("source") != x["source"]:
            r.notes.append(f"the source moved from {quiet(old[last].get('source', ''))}")
        r.facts.append(f"Since {last}: {x['source']}/compare/{old[last].get('commit', '')}...{x['commit']}")
    for other in sorted(os.listdir(os.path.join(repo, "extensions"))):
        files = [f for f in os.listdir(os.path.join(repo, "extensions", other)) if f.endswith(".owlx")] if other != id and ID.match(other) else []
        if files:
            name = read_json(os.path.join(repo, "extensions", other, max(files, key=lambda f: version(f[:-5]))))["manifest"]["name"]
            if any(like(name[l], m["name"][l]) for l in ("ar", "en")):
                r.notes.append(f"its name reads like that of {other}")


def try_out(src, text, m, r):
    """The author's own cases, in the box the app uses."""
    folder, ran, tried = os.path.join(src, "tests"), 0, set()
    for n in sorted(os.listdir(folder)):
        if not n.endswith(".json"):
            continue
        try:
            cases = read_json(os.path.join(folder, n))
            assert isinstance(cases, list) and all(isinstance(c, dict) for c in cases)
        except (ValueError, AssertionError):
            r.problems.append(f"tests/{quiet(n)} is not a list of cases")
            continue
        for i, c in enumerate(cases[:200]):
            for key in ("file", "output_file"):
                inside = os.path.realpath(os.path.join(folder, str(c.get(key, "")))).startswith(os.path.realpath(src) + "/")
                if key in c and not inside:
                    r.problems.append(f"tests/{quiet(n)}: a path leaves the project")
                    return
            why = ext.one(text, c, folder, False)
            ran += 1
            tried.add(c.get("command") or c.get("parser"))
            if why:
                r.problems.append(f"tests/{quiet(n)}, case {quiet(c.get('name', i + 1))}: {quiet(why, 400)}")
    if not ran:
        r.problems.append("the tests hold no cases")
    without = [x["id"] for k in ("commands", "parsers") for x in m["contributes"].get(k, []) if x["id"] not in tried]
    if without:
        r.notes.append(f"no case tries: {', '.join(without)}")
    r.facts.append(f"{ran} cases ran in the box")


# ---- what the user types ----
def request(a):
    """A request changes one submission, and the publisher's file when they are new. It is
    judged by the repository it goes into, so it cannot give itself a right."""
    r = Report("Request")
    changed = sorted(differs(a.base, a.repo))
    if any(os.path.islink(os.path.join(a.repo, c)) for c in changed):
        r.problems.append("a request holds no links")
        return r
    ids = {m[1] for c in changed if (m := re.fullmatch(r"extensions/([^/]+)/submission\.json", c))}
    names = {m[1] for c in changed if (m := re.fullmatch(r"publishers/([^/]+)\.json", c))}
    sent = [m.groups() for c in changed if (m := re.fullmatch(r"packs/([^/]+)/([^/]+)\.owlpack", c))]
    rest = [c for c in changed if not re.fullmatch(r"extensions/[^/]+/submission\.json|packs/[^/]+/[^/]+\.owlpack|publishers/[^/]+\.json", c)]
    if rest:
        r.problems.append("a request changes only extensions/<id>/submission.json or packs/<id>/<version>.owlpack, and publishers/<name>.json. Also changed: " + ", ".join(map(quiet, rest[:10])))
    if len(ids) + len(sent) != 1 or not all(ID.match(i) for i in [*ids, *(i for i, _ in sent)]):
        r.problems.append("send one thing in each request: extensions/<publisher>.<name>/submission.json, or one new file packs/<publisher>.<name>/<version>.owlpack")
        return r
    id, new = sent[0] if sent else (ids.pop(), None)
    if new and os.path.exists(os.path.join(a.base, "packs", id, new + ".owlpack")):
        r.problems.append(f"{id} {new} is already published, and a published version never changes. Send a higher one.")
    if new and not os.path.exists(os.path.join(a.repo, "packs", id, new + ".owlpack")):
        r.problems.append("a request does not remove a published version. Ask for that in an issue.")
    if os.path.isdir(os.path.join(a.base, "extensions" if new else "packs", id)):
        r.problems.append(f"{id} is already the name of another kind of extension")
    r.title = id
    name = id.split(".")[0]
    if names - {name}:
        r.problems.append("it changes the file of another publisher")
    here = os.path.join(a.base, "publishers", name + ".json")
    known = read_json(here) if os.path.exists(here) else None
    mine = who(a.repo, name, r)
    owners = (known or mine or {}).get("github", [])
    if a.author and a.author.lower() not in [g.lower() for g in owners]:
        r.problems.append(f"{quiet(a.author)} is not among the accounts of {name}: {', '.join(map(quiet, owners)) or 'none'}")
    if known and mine != known:
        r.notes.append("changes the publisher's name, accounts or site: is it still them?")
    if not known:
        r.notes.append("a new publisher: read who they are")
    if not r.problems and new:
        pack(a.repo, id, r, new)
    elif not r.problems:
        check(a.repo, id, r)
    return r


def differs(one, two):
    def all_of(top):
        out = {}
        for path, dirs, names in os.walk(top):
            dirs[:] = [d for d in dirs if d != ".git"]
            for n in names + [d for d in dirs if os.path.islink(os.path.join(path, d))]:
                p = os.path.join(path, n)
                out[os.path.relpath(p, top)] = "link " + os.readlink(p) if os.path.islink(p) else open(p, "rb").read()
        return out
    a, b = all_of(one), all_of(two)
    return {n for n in a.keys() | b.keys() if a.get(n) != b.get(n)}


def build(a):
    r = Report(a.what)
    got = check(a.repo, a.what, r, a.origin)
    if got:
        text, m, x = got
        out = os.path.join(a.repo, "extensions", a.what, m["version"] + ".owlx")
        with open(out, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        r.facts.append(f"Wrote {out}")
        print("After reading the source, add to extensions/" + a.what + "/review.json, under versions:\n  " + json.dumps({m["version"]: {"reviewed": "YYYY-MM-DD", "by": "YOU", "source": x["source"], "commit": x["commit"]}}) + "\n")
    return r


def verify(a):
    """A publisher shows a site is theirs: https://<site>/.well-known/owl-root.json"""
    if not PUBLISHER.match(a.what):
        raise Stop("not a publisher's name")
    r = Report("Publisher " + a.what)
    p = who(a.repo, a.what, r)
    if p and "url" in p:
        site = p["url"].split("/")[2]

        class Stay(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *_):
                return None
        try:
            with urllib.request.build_opener(Stay).open(f"https://{site}/.well-known/owl-root.json", timeout=15) as f:
                ok = json.loads(f.read(10_000)).get("publisher") == a.what
        except (OSError, ValueError, AttributeError) as e:
            ok = False
            r.facts.append(quiet(e))
        (r.facts if ok else r.problems).append(f"{site} {'names' if ok else 'does not name'} this publisher in /.well-known/owl-root.json")
    elif p:
        r.problems.append("the publisher gives no site")
    return r


def main():
    p = argparse.ArgumentParser(usage=__doc__)
    p.add_argument("do", choices=["check", "build", "request", "verify", "pack"])
    p.add_argument("what")
    p.add_argument("--repo", default=".")
    p.add_argument("--report")
    p.add_argument("--author", default="")
    p.add_argument("--origin", help=argparse.SUPPRESS)  # tests: a repository on this computer
    a = p.parse_args()
    try:
        if a.do == "request":
            a.base = a.what
            r = request(a)
        elif a.do == "check":
            r = Report(a.what)
            check(a.repo, a.what, r, a.origin)
        elif a.do == "pack":
            r = Report(a.what)
            pack(a.repo, a.what, r)
        else:
            r = {"build": build, "verify": verify}[a.do](a)
    except Stop as e:
        r = Report(quiet(a.what))
        r.problems.append(str(e))
    except subprocess.TimeoutExpired as e:
        r = Report(quiet(a.what))
        r.problems.append(f"{os.path.basename(e.cmd[0])} did not finish in {e.timeout:.0f} seconds. Try again; a smaller project history helps")
    print(r.text())
    if a.report:
        with open(a.report, "a", encoding="utf-8") as f:
            f.write(r.text())
    sys.exit(1 if r.problems else 0)


if __name__ == "__main__":
    main()
