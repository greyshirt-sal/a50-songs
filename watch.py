"""Watch the A50 Music folder and publish new songs automatically.

Flow: new .mp3 lands -> wait for the copy to finish -> stage it at the top of
the page -> rebuild -> commit -> push -> wait for GitHub Pages to serve it.

Run at logon by Task Scheduler (A50SongsWatch). One instance only, via lock file.
Nothing is committed twice: a manifest of file name + size + mtime gates the work.
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import traceback

SRC = r"C:\Users\salma\Desktop\Overflow desktop stuff\A50 Music"
OUT = r"C:\Users\salma\FreeAgent\agent-sandbox\output\a50-songs"
TITLE = "Songs for You"
LOG = os.path.join(OUT, "watch.log")
STATE = os.path.join(OUT, ".watching.json")
LOCK = os.path.join(OUT, ".watch.lock")
LIVE = "https://greyshirt-sal.github.io/a50-songs/"
POLL = 5
SETTLE = 3


def log(msg):
    line = "%s %s" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")
    print(line, flush=True)


def alive(pid):
    """True if the pid is still running. os.kill(pid, 0) terminates on Windows."""
    try:
        out = subprocess.run(["tasklist", "/FI", "PID eq %d" % pid, "/NH"],
                             capture_output=True, text=True, timeout=30).stdout
        return str(pid) in out
    except Exception:
        return False


def mp3s(folder):
    try:
        return sorted(f for f in os.listdir(folder) if f.lower().endswith(".mp3"))
    except FileNotFoundError:
        return []


def fingerprint(name):
    p = os.path.join(SRC, name)
    st = os.stat(p)
    return "%d:%d" % (st.st_size, int(st.st_mtime))


def load_state():
    try:
        with open(STATE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_state(state):
    tmp = STATE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=1)
    os.replace(tmp, STATE)


def stable(path, need=SETTLE):
    """Size must hold still for `need` scans: the copy-in has finished."""
    last, held = -1, 0
    while held < need:
        try:
            size = os.path.getsize(path)
        except OSError:
            return False
        if size == last and size > 0:
            held += 1
        else:
            held, last = 0, size
        time.sleep(1.5)
    return True


def stage_name(name):
    """New songs get a 00 prefix so they land at the top; labels hide the number."""
    base = re.sub(r"^\d{1,3}\s*-\s*", "", name)
    return "00 - " + base


def run(cmd, cwd=None):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=900)
    if r.returncode != 0:
        raise RuntimeError("%s -> %s\n%s%s" % (" ".join(cmd[:3]), r.returncode,
                                               r.stdout[-800:], r.stderr[-800:]))
    return r.stdout


def live_serves(title, tries=20):
    for _ in range(tries):
        try:
            got = subprocess.run(
                ["curl", "-s", LIVE + "?w=" + hashlib.md5(str(time.time()).encode()).hexdigest()[:6]],
                capture_output=True, text=True, timeout=60).stdout
            if title in got:
                return True
        except Exception:
            pass
        time.sleep(10)
    return False


def publish():
    run([sys.executable, "build.py", ".", ".", TITLE], cwd=OUT)
    run(["git", "-C", OUT, "add", "-A"])
    stamp = time.strftime("%Y-%m-%d %H:%M")
    run(["git", "-C", OUT, "-c", "user.name=watcher", "-c", "user.email=watch@local",
         "commit", "-m", "Auto-add songs (%s)" % stamp])
    for attempt in range(3):
        try:
            run(["git", "-C", OUT, "push", "origin", "master"])
            return
        except RuntimeError as exc:
            if attempt == 2:
                raise
            log("push failed, retry %d: %s" % (attempt + 1, str(exc)[:200]))
            time.sleep(15 * (attempt + 1))


def handle(name, state):
    src = os.path.join(SRC, name)
    if not stable(src):
        log("SKIP  %s (still growing or gone)" % name)
        return False
    dst = os.path.join(OUT, stage_name(name))
    size = os.path.getsize(src)
    log("ADD   %s (%d bytes) -> %s" % (name, size, os.path.basename(dst)))
    with open(src, "rb") as a, open(dst, "wb") as b:
        while True:
            chunk = a.read(1 << 20)
            if not chunk:
                break
            b.write(chunk)
    state[name] = fingerprint(name)
    save_state(state)
    publish()
    shown = os.path.splitext(os.path.basename(dst))[0]
    shown = re.sub(r"^\d{1,3}\s*-\s*", "", shown)
    log("LIVE  %s" % ("yes" if live_serves(shown) else "not yet, Pages is slow"))
    return True


def drop_missing(state):
    """Source file deleted -> pull it off the page too."""
    names = {re.sub(r"^\d{1,3}\s*-\s*", "", n) for n in mp3s(SRC)}
    removed = False
    for out in mp3s(OUT):
        bare = re.sub(r"^\d{1,3}\s*-\s*", "", out)
        if bare not in names:
            os.remove(os.path.join(OUT, out))
            log("DROP  %s (gone from the folder)" % out)
            state.pop(bare, None)
            state.pop(out, None)
            removed = True
    if removed:
        save_state(state)
        publish()


def main():
    if os.path.exists(LOCK):
        try:
            pid = int(open(LOCK).read().strip())
            if alive(pid):
                log("already running as pid %d, exit" % pid)
                return
            log("stale lock, taking over")
        except Exception:
            log("bad lock, taking over")
    open(LOCK, "w").write(str(os.getpid()))
    log("watch start pid %d" % os.getpid())

    state = load_state()
    fresh = {n: fingerprint(n) for n in mp3s(SRC)}
    if not state:
        state = fresh
        save_state(state)
        log("baseline %d files recorded" % len(state))

    while True:
        try:
            if not os.path.isdir(SRC):
                time.sleep(POLL)
                continue
            changed = False
            for name in mp3s(SRC):
                if state.get(name) != fingerprint(name):
                    changed = handle(name, state) or changed
            drop_missing(state)
            if changed:
                time.sleep(POLL)
        except Exception:
            log("ERROR\n" + traceback.format_exc()[-1200:])
            time.sleep(30)
        time.sleep(POLL)


if __name__ == "__main__":
    main()
