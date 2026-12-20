"""Outbox for the ONE daily Bus Watch email (17 Dec 2026).

Jobs that used to send their own email (timetable checks, Monday weekly numbers, run-time reports) now drop
their message here instead. The 9am daily email (tools/daily_email.py) picks everything up, groups it by topic
and sends it in one go, then clears the outbox.

The outbox is the mail-outbox branch of this repo. Every item is encrypted (AES-256, key made from the
TFNSW_API_KEY secret, the same way as the study store), because this repo is public. If an item can't be
queued (no token or key in that job), it is emailed straight away to the Bus Watch inbox, so nothing is lost.

  python tools/mail_outbox.py add --topic run-time "Subject" body.txt [file ...]   queue an item
  python tools/mail_outbox.py list                                                 subjects waiting (needs the key)
  python tools/mail_outbox.py drop "Subject"                                       remove waiting items with that subject

To go back to separate emails: have each job call mail_outbox.send_now() instead of add() (see CLAUDE.md).
"""
import argparse
import hashlib
import io
import json
import mimetypes
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import uuid

BRANCH = "mail-outbox"
INBOX = os.environ.get("REPORT_TO") or "nbbuswatch@gmail.com"
# Order and headings of the topics in the daily email. Anything else goes under "Other".
TOPICS = {"timetable": "Timetable changes", "weekly": "Weekly numbers", "run-time": "Run-time reports"}


def _key():
    s = (os.environ.get("OUTBOX_SECRET") or os.environ.get("TFNSW_API_KEY") or "").strip()
    if not s:
        return None
    return hashlib.sha256(f"nbw-outbox-v1:{s}".encode()).hexdigest()


def _url():
    tok = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not tok:
        return None
    repo = os.environ.get("GITHUB_REPOSITORY") or "nbbuswatch/nbbuswatch.github.io"
    return f"https://x-access-token:{tok}@github.com/{repo}.git"


def _git(d, *a, check=True):
    return subprocess.run(["git", "-C", d, *a], capture_output=True, text=True, check=check)


def _open(d):
    """Clone the outbox branch into d (or start it). Returns the commit it was at ('' if new)."""
    url = _url()
    shutil.rmtree(d, ignore_errors=True)
    r = subprocess.run(["git", "clone", "-q", "--depth", "1", "--branch", BRANCH, "--single-branch", url, d],
                       capture_output=True, text=True)
    if r.returncode != 0:
        os.makedirs(d, exist_ok=True)
        _git(d, "init", "-q", "-b", BRANCH)
        _git(d, "remote", "add", "origin", url)
        with open(os.path.join(d, "README.txt"), "w") as fh:
            fh.write("Encrypted Bus Watch emails waiting for the next daily email. Not published.\n")
    _git(d, "config", "user.name", "Northern Beaches Bus Watch")
    _git(d, "config", "user.email", "nbbuswatch@users.noreply.github.com")
    r = _git(d, "rev-parse", "HEAD", check=False)
    return r.stdout.strip() if r.returncode == 0 else ""


def _crypt(data, decrypt=False):
    env = dict(os.environ, OUTBOX_SK=_key())
    cmd = ["openssl", "enc", "-aes-256-cbc", "-pbkdf2", "-iter", "200000", "-pass", "env:OUTBOX_SK"]
    cmd += ["-d"] if decrypt else ["-salt"]
    return subprocess.run(cmd, input=data, capture_output=True, env=env, check=True).stdout


def _pack(meta, files):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tf:
        def put(name, data):
            ti = tarfile.TarInfo(name)
            ti.size = len(data)
            tf.addfile(ti, io.BytesIO(data))
        put("meta.json", json.dumps(meta, ensure_ascii=False).encode())
        for i, (name, data) in enumerate(files):
            put(f"files/{i:02d}", data)
    return buf.getvalue()


def _unpack(blob):
    with tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz") as tf:
        meta = json.loads(tf.extractfile("meta.json").read())
        names = meta.get("files", [])
        files = [(names[i], tf.extractfile(f"files/{i:02d}").read()) for i in range(len(names))]
    return meta, files


def send_now(subject, text, html=None, files=()):
    """Plain email to the Bus Watch inbox, for when queueing isn't possible. True if sent."""
    import smtplib
    from email.message import EmailMessage
    user, pw = os.environ.get("GMAIL_USER"), os.environ.get("GMAIL_APP_PASSWORD")
    if not (user and pw):
        print("No GMAIL_USER / GMAIL_APP_PASSWORD: not emailed")
        return False
    m = EmailMessage()
    m["Subject"], m["From"], m["To"] = subject, f"Bus Watch <{user}>", INBOX
    m.set_content(text)
    if html:
        m.add_alternative(html, subtype="html")
    for name, data in files:
        mt = (mimetypes.guess_type(name)[0] or "application/octet-stream").split("/")
        m.add_attachment(data, maintype=mt[0], subtype=mt[1], filename=name)
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=180) as s:
        s.login(user, pw)
        s.send_message(m)
    print("Emailed straight away:", subject)
    return True


def add(topic, subject, text, html=None, files=()):
    """Queue an item for the next daily email. files = [(filename, bytes)] or paths. True if queued or sent."""
    files = [(os.path.basename(f), open(f, "rb").read()) if isinstance(f, str) else f for f in files]
    if _key() and _url():
        meta = {"topic": topic, "subject": subject, "text": text, "html": html, "at": time.time(),
                "files": [name for name, _ in files]}
        blob = _crypt(_pack(meta, files))
        name = time.strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:8] + ".enc"
        d = tempfile.mkdtemp(prefix="outbox-")
        try:
            for t in range(6):
                _open(d)
                with open(os.path.join(d, name), "wb") as fh:
                    fh.write(blob)
                _git(d, "add", "-A")
                _git(d, "commit", "-q", "-m", "queue email", check=False)
                if _git(d, "push", "-q", "origin", f"HEAD:{BRANCH}", check=False).returncode == 0:
                    print("Queued for the daily email:", subject)
                    return True
                time.sleep(5 * (t + 1))
        except Exception as exc:
            print("Couldn't queue:", type(exc).__name__)
        finally:
            shutil.rmtree(d, ignore_errors=True)
    print("Outbox not reachable from this job, so sending it now instead")
    return send_now(subject, text, html, files)


class Outbox:
    """Read what's waiting. take() returns items; clear(items) removes them after the email went."""

    def __init__(self):
        self.d = tempfile.mkdtemp(prefix="outbox-")
        self.head = ""

    def take(self):
        if not (_key() and _url()):
            return []
        self.head = _open(self.d)
        out = []
        for fn in sorted(os.listdir(self.d)):
            if not fn.endswith(".enc"):
                continue
            try:
                with open(os.path.join(self.d, fn), "rb") as fh:
                    meta, files = _unpack(_crypt(fh.read(), decrypt=True))
                meta["id"], meta["file_data"] = fn, files
                out.append(meta)
            except Exception as exc:
                print("Outbox item unreadable:", fn, type(exc).__name__)
        return out

    def clear(self, items):
        """Remove the sent items. The branch is rewritten as one fresh commit, so old attachments don't pile up."""
        gone = {x["id"] for x in items}
        for t in range(6):
            if t:
                self.head = _open(self.d)
            keep = [f for f in os.listdir(self.d) if f.endswith(".enc") and f not in gone]
            tmp = tempfile.mkdtemp(prefix="outbox-new-")
            try:
                for f in keep + ["README.txt"]:
                    if os.path.exists(os.path.join(self.d, f)):
                        shutil.copy(os.path.join(self.d, f), tmp)
                _git(tmp, "init", "-q", "-b", BRANCH)
                _git(tmp, "config", "user.name", "Northern Beaches Bus Watch")
                _git(tmp, "config", "user.email", "nbbuswatch@users.noreply.github.com")
                _git(tmp, "add", "-A")
                _git(tmp, "commit", "-q", "--allow-empty", "-m", "outbox after daily email")
                lease = f"--force-with-lease={BRANCH}:{self.head}" if self.head else "--force"
                r = _git(tmp, "push", "-q", lease, _url(), f"HEAD:{BRANCH}", check=False)
                if r.returncode == 0:
                    return True
            finally:
                shutil.rmtree(tmp, ignore_errors=True)
            time.sleep(5 * (t + 1))
        print("Couldn't clear the outbox; items may show again tomorrow")
        return False

    def close(self):
        shutil.rmtree(self.d, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add")
    a.add_argument("--topic", required=True)
    a.add_argument("subject")
    a.add_argument("body")
    a.add_argument("files", nargs="*")
    sub.add_parser("list")
    d = sub.add_parser("drop")
    d.add_argument("subject")
    args = ap.parse_args()
    if args.cmd == "add":
        text = open(args.body, encoding="utf-8").read()
        sys.exit(0 if add(args.topic, args.subject, text, files=args.files) else 1)
    ob = Outbox()
    if args.cmd == "drop":
        try:
            gone = [x for x in ob.take() if x["subject"] == args.subject]
            if gone:
                ob.clear(gone)
            print("Dropped", len(gone), "waiting item(s)")
        finally:
            ob.close()
        return
    try:
        for x in ob.take():
            print(x["topic"], "|", x["subject"], "|", len(x["file_data"]), "files")
    finally:
        ob.close()


if __name__ == "__main__":
    main()
