#!/usr/bin/env python3
"""Two-way sync between this git repo (pages/) and the MediaWiki instance.

Run periodically on the wiki host (see deploy/tc2-wiki-sync.timer):
  1. git pull
  2. wiki -> repo: pages edited on the wiki by humans since the last run are
     written to pages/ and committed with the wiki user as author
  3. repo -> wiki: pages/ files changed in git since the last synced commit are
     saved to the wiki by the bot (deleted files delete the page)
  4. git push

Conflicts (same page changed in both places within one interval): the repo
version wins and is pushed to the wiki; the wiki revision stays in page history
and is logged.

File layout: title "Foo bar/Baz: Qux" in namespace "Template" <-> pages/Template/Foo_bar%2FBaz%3A_Qux.wiki
Lua modules (namespace Module) use the .lua extension.

Config via env: WIKI_API (public https URL: session cookies are Secure), WIKI_BOT_USER, WIKI_BOT_PASS, SYNC_STATE (json path).
Stdlib only.
"""
import hashlib
import http.cookiejar
import json
import uuid
import os
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
PAGES = REPO / "pages"
FILES = REPO / "files"  # files/<Name>.png -> File:<Name>.png (repo -> wiki only)
API = os.environ.get("WIKI_API", "https://tc2.wiki.varnaparna.fun/api.php")
BOT_USER = os.environ["WIKI_BOT_USER"]  # "SyncBot@sync"
BOT_PASS = os.environ["WIKI_BOT_PASS"]
STATE = Path(os.environ.get("SYNC_STATE", "/srv/tc2-wiki/sync-state.json"))
BOT_NAME = BOT_USER.split("@")[0]
HOST = urllib.parse.urlsplit(API).hostname


def log(*a):
    print(*a, file=sys.stderr, flush=True)


class Wiki:
    def __init__(self):
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.csrf = None

    def call(self, post=False, **params):
        params = {"format": "json", "formatversion": "2", **params}
        data = urllib.parse.urlencode(params).encode()
        if post:
            req = urllib.request.Request(API, data=data)
        else:
            req = urllib.request.Request(API + "?" + data.decode())
        req.add_header("User-Agent", "tc2-wiki-sync/1")
        with self.opener.open(req, timeout=60) as r:
            res = json.load(r)
        if "error" in res:
            raise RuntimeError(f"{params.get('action')}: {res['error']}")
        return res

    def login(self):
        tok = self.call(action="query", meta="tokens", type="login")["query"]["tokens"]["logintoken"]
        res = self.call(post=True, action="login", lgname=BOT_USER, lgpassword=BOT_PASS, lgtoken=tok)
        if res["login"]["result"] != "Success":
            raise RuntimeError(f"login failed: {res['login']}")
        self.csrf = self.call(action="query", meta="tokens")["query"]["tokens"]["csrftoken"]

    def namespaces(self):
        ns = self.call(action="query", meta="siteinfo", siprop="namespaces")["query"]["namespaces"]
        return {int(k): v["name"] for k, v in ns.items()}

    def content(self, title):
        p = self.call(action="query", prop="revisions", titles=title, rvprop="content|ids",
                      rvslots="main")["query"]["pages"][0]
        if p.get("missing") or p.get("invalid") or "revisions" not in p:
            return None
        return p["revisions"][0]["slots"]["main"]["content"]

    def edit(self, title, text, summary):
        model = {"contentmodel": "Scribunto"} if title.startswith("Module:") else {}
        self.call(post=True, action="edit", title=title, text=text, summary=summary,
                  bot="1", token=self.csrf, **model)

    def file_sha1(self, name):
        p = self.call(action="query", prop="imageinfo", titles=f"File:{name}", iiprop="sha1")["query"]["pages"][0]
        return None if p.get("missing") or "imageinfo" not in p else p["imageinfo"][0]["sha1"]

    def upload(self, name, data, comment):
        boundary = uuid.uuid4().hex
        fields = {"action": "upload", "filename": name, "comment": comment, "ignorewarnings": "1",
                  "format": "json", "formatversion": "2", "token": self.csrf}
        body = b""
        for k, v in fields.items():
            body += f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
        body += (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{name}"\r\n'
                 f"Content-Type: application/octet-stream\r\n\r\n").encode() + data + f"\r\n--{boundary}--\r\n".encode()
        req = urllib.request.Request(API, data=body)
        req.add_header("Content-Type", f"multipart/form-data; boundary={boundary}")
        req.add_header("User-Agent", "tc2-wiki-sync/1")
        with self.opener.open(req, timeout=120) as r:
            res = json.load(r)
        if "error" in res:
            raise RuntimeError(f"upload {name}: {res['error']}")

    def delete(self, title, reason):
        try:
            self.call(post=True, action="delete", title=title, reason=reason, token=self.csrf)
        except RuntimeError as e:
            if "missingtitle" not in str(e):
                raise

    def human_changes(self, since):
        """{title: (user, revid, comment)} for latest non-bot change per page since `since`."""
        out, cont = {}, {}
        while True:
            res = self.call(action="query", list="recentchanges", rcstart=since, rcdir="newer",
                            rcprop="title|user|ids|comment|timestamp|loginfo", rctype="edit|new|log",
                            rcexcludeuser=BOT_NAME, rclimit="max", **cont)
            for rc in res["query"]["recentchanges"]:
                if rc["type"] == "log" and rc.get("logtype") not in ("delete", "move"):
                    continue
                out[rc["title"]] = rc
            if "continue" not in res:
                return out
            cont = res["continue"]


def git(*args, check=True):
    return subprocess.run(["git", "-C", str(REPO), *args], check=check,
                          capture_output=True, text=True).stdout


def title_to_path(title, nsnames):
    ns, _, rest = title.partition(":")
    if ns in nsnames.values() and ns and rest:
        base, name = PAGES / ns, rest
    else:
        base, name = PAGES, title
    ext = ".lua" if ns == "Module" and rest and not rest.endswith("/doc") else ".wiki"
    return base / (name.replace(" ", "_").replace("/", "%2F").replace(":", "%3A") + ext)


def path_to_title(path):
    rel = path.relative_to(PAGES)
    name = rel.stem.replace("%2F", "/").replace("%3A", ":").replace("_", " ")
    return f"{rel.parent.as_posix()}:{name}" if rel.parent != Path(".") else name


def read_state():
    try:
        return json.loads(STATE.read_text())
    except FileNotFoundError:
        return {}


def main():
    state = read_state()
    git("pull", "--ff-only", "--quiet")
    head = git("rev-parse", "HEAD").strip()
    w = Wiki()
    w.login()
    nsnames = w.namespaces()
    now = w.call(action="query", meta="siteinfo", siprop="general", curtimestamp="1")["curtimestamp"]

    # Files changed in git since last sync (repo -> wiki candidates).
    last = state.get("commit")
    if last:
        diff = git("diff", "--name-status", "--no-renames", f"{last}..{head}", "--", "pages")
        changed = [l.split("\t", 1) for l in diff.splitlines()]
    else:  # first run: push everything
        changed = [("A", p.relative_to(REPO).as_posix()) for p in PAGES.rglob("*") if p.is_file()]
    repo_titles = {path_to_title(REPO / f): st for st, f in changed}

    # wiki -> repo
    if "since" in state:
        for title, rc in w.human_changes(state["since"]).items():
            if title in repo_titles:
                log(f"conflict on {title!r}: repo version wins (wiki rev {rc.get('revid')} kept in history)")
                continue
            path = title_to_path(title, nsnames)
            text = w.content(title)
            if text is None:
                if not path.exists():
                    continue
                path.unlink()
                msg = f"Wiki: delete {title}"
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                if path.exists() and path.read_text() == text.rstrip("\n") + "\n":
                    continue
                path.write_text(text.rstrip("\n") + "\n")
                msg = f"Wiki: {title}" + (f" ({rc['comment']})" if rc.get("comment") else "")
            git("add", "-A", "--", str(path))
            author = f"{rc['user']} <{rc['user'].replace(' ', '_')}@{HOST}>"
            git("-c", f"user.name={BOT_NAME}", "-c", f"user.email=sync@{HOST}",
                "commit", "--quiet", f"--author={author}", "-m", msg)
            log("wiki->repo:", title)

    # repo -> wiki: files first, so pages that use them render with the images. The state remembers the sha1 of each uploaded file, so this does not
    # depend on git history (and recovers from interrupted runs).
    uploaded = state.get("files", {})
    if FILES.is_dir():
        for f in sorted(FILES.rglob("*")):
            if not f.is_file():
                continue
            data = f.read_bytes()
            sha = hashlib.sha1(data).hexdigest()
            if uploaded.get(f.name) == sha:
                continue
            if w.file_sha1(f.name) != sha:
                w.upload(f.name, data, f"git {head[:8]}")
                log("repo->wiki: file", f.name)
            uploaded[f.name] = sha

    # repo -> wiki
    subject = git("log", "-1", "--format=%s", head).strip() if last != head else ""
    # templates, modules and site pages first, so content pages render with the new versions
    order = sorted(repo_titles, key=lambda t: (not t.startswith(("Template:", "Module:", "MediaWiki:")), t))
    for title in order:
        st = repo_titles[title]
        path = title_to_path(title, nsnames)
        if st == "D" or not path.exists():
            w.delete(title, f"Removed in git ({head[:8]})")
            log("repo->wiki: delete", title)
            continue
        text = path.read_text()
        if (w.content(title) or "").rstrip("\n") == text.rstrip("\n"):
            continue
        w.edit(title, text, f"git {head[:8]}: {subject}"[:250])
        log("repo->wiki:", title)

    if git("rev-parse", "HEAD").strip() != head or git("status", "--porcelain", "-b").count("ahead"):
        git("push", "--quiet")
    state = {"commit": git("rev-parse", "HEAD").strip(), "since": now, "files": uploaded}
    STATE.write_text(json.dumps(state))


if __name__ == "__main__":
    main()
