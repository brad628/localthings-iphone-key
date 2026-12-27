#!/usr/bin/env python3
"""Copy a Samsung appliance's LocalThings key from an iPhone backup on this Mac to the clipboard.

    python3 -I localthings_key.py DEVICE-ID

It reads one file from the backup, the SmartThings app's credential store, and looks for the
appliance's key: newest backup first, then older ones. The backup password stays in memory, the
key is never shown or saved, and nothing is sent anywhere. The three packages it downloads are
fixed by checksum and deleted at the end.
"""
import argparse
import base64
import getpass
import hashlib
import os
import plistlib
import shutil
import signal
import subprocess
import sys
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path

BACKUPS = "~/Library/Application Support/MobileSync/Backup"
APP = "AppDomain-com.samsung.oneconnect4ios"
STORE = "Library/Security/oic_svr_db_client.dat"
PACKAGES = """\
iphone_backup_decrypt==0.12.0 --hash=sha256:ed05e0f04050c7dea14bfdba61a3ae2bdb9279cbb7bdc9170804a48573f2bcbd
cbor2==5.9.0 --hash=sha256:27695cbd70c90b8de5c4a284642c2836449b14e2c2e07e3ffe0744cb7669a01b
pycryptodome==3.23.0 --hash=sha256:187058ab80b3281b1de11c2e6842a357a1f71b42cb1e15bce373f3d238135c27 --hash=sha256:cfb5cd445280c5b0a4e6187a7ce8de5a07b5f3f897f235caa11f1f435f182843
"""
HELP = "https://github.com/brad628/localthings-iphone-key#if-it-doesnt-work"
STOPS = (signal.SIGINT, signal.SIGHUP)  # Control-C, and closing the window


def arguments():
    parser = argparse.ArgumentParser(description="Copy an appliance's LocalThings key from an iPhone backup.")
    parser.add_argument("device", type=uuid.UUID, help="the appliance's Device ID, from my.smartthings.com/advanced")
    parser.add_argument("--owner", type=uuid.UUID, help="the Identity LocalThings filled in, to see if it matches")
    parser.add_argument("--backups", type=Path, default=Path(BACKUPS),
                        help="the folder with the backups, if not the usual one")
    return parser.parse_args()


def run_with_packages():
    """Run this script again in a temporary environment that has the packages."""
    if not shutil.which("pbcopy"):
        sys.exit("This needs a Mac. LocalThings' credential page has the steps to do it by hand.")
    if not sys.stdin.isatty():
        sys.exit("Run this yourself in a terminal window. Only you should type your backup password.")
    print("Getting ready (three small downloads into a temporary folder) ...", flush=True)
    with tempfile.TemporaryDirectory(prefix="localthings-key-") as tmp:
        python = tmp + "/env/bin/python3"
        # TMPDIR keeps every temporary file in here, such as the decrypted file list that the library writes.
        env = dict(os.environ, LOCALTHINGS_KEY_READY="1", TMPDIR=tmp)
        Path(tmp, "packages.txt").write_text(PACKAGES)
        subprocess.run([sys.executable, "-I", "-m", "venv", tmp + "/env"], check=True, env=env)
        subprocess.run([python, "-I", "-m", "pip", "install", "-q", "--disable-pip-version-check", "--no-deps",
                        "--only-binary", ":all:", "--require-hashes", "-r", tmp + "/packages.txt"], check=True, env=env)
        for stop in STOPS:
            signal.signal(stop, signal.SIG_IGN)  # the second run stops; this one waits, then cleans up
        return subprocess.call([python, "-I", os.path.abspath(__file__)] + sys.argv[1:], env=env)


def plist(path):
    return plistlib.loads(path.read_bytes()) if path.is_file() else {}


def backup_date(folder):
    date = plist(folder / "Info.plist").get("Last Backup Date")
    return date.replace(tzinfo=timezone.utc) if date else datetime.fromtimestamp(folder.stat().st_mtime, timezone.utc)


def read_store(folder):
    """The SmartThings credential store in one backup, or None if you skip it."""
    if not plist(folder / "Manifest.plist").get("IsEncrypted"):
        name = hashlib.sha1(f"{APP}-{STORE}".encode()).hexdigest()  # how iOS names the files in a backup
        return (folder / name[:2] / name).read_bytes()

    from iphone_backup_decrypt import EncryptedBackup, IncorrectPassphraseError
    while True:
        password = getpass.getpass("  Backup password (or press Return to skip this backup): ")
        if not password:
            return None
        print("  Unlocking. This can take a minute ...", flush=True)
        try:
            backup = EncryptedBackup(backup_directory=str(folder), passphrase=password)
            return backup.extract_file_as_bytes(STORE, domain_like=APP)
        except IncorrectPassphraseError:
            print("  That isn't this backup's password. Try again.")


def as_id(value):
    """An id from the store, which can hold it as text or as 16 bytes."""
    try:
        return uuid.UUID(bytes=value) if isinstance(value, bytes) else uuid.UUID(value)
    except (ValueError, TypeError, AttributeError):
        return None


def as_key(data):
    """A key as 16 or 32 bytes, or None. The store can hold it as bytes or as base64 text."""
    try:
        data = data if isinstance(data, bytes) and len(data) in (16, 32) else base64.b64decode(data)
        return data if len(data) in (16, 32) else None
    except (ValueError, TypeError):
        return None


def find_keys(store, options):
    """The appliance's keys, newest first, and the owner's id. Prints counts, never a key or an id."""
    import cbor2

    cred = cbor2.loads(store).get("cred") or {}
    cred = cbor2.loads(cred) if isinstance(cred, bytes) else cred
    owner = as_id(cred.get("rowneruuid"))
    records = [r for r in cred.get("creds") or [] if r.get("credtype") == 1]  # 1 is a key, 8 is a certificate
    mine = [r for r in records if as_id(r.get("subjectuuid")) == options.device]
    found = [as_key((r.get("privatedata") or {}).get("data")) for r in mine]
    print(f"  Device keys in this backup: {len(records)}. For this appliance: {len(found)}.")
    if None in found:
        print("  A key for this appliance is in a form this script can't read.")
    if found and options.owner:
        print("  Same owner as the Identity LocalThings filled in: "
              + ("yes" if owner == options.owner else "NO, so this key is probably out of date"))
    return [key for key in reversed(found) if key], owner


def copy(text):
    subprocess.run(["pbcopy"], input=text.encode(), check=True)


def hand_over(keys, owner):
    """Copy the key, then anything else you pick, and clear the clipboard at the end."""
    choices = [("the key", keys[0].hex())] + ([("the identity", str(owner))] if owner else [])
    choices += [("an older key", key.hex()) for key in keys[1:]]
    copy(choices[0][1])
    print('\nThe key is on the clipboard. Paste it into "Key" in Home Assistant before you copy anything else.\n')
    for number, (what, _) in enumerate(choices, 1):
        print(f"  {number}  copy {what}" + (", if LocalThings left it empty" if what == "the identity" else ""))
    try:
        while True:
            answer = input("\nA number, or Return to clear the clipboard and finish: ").strip()
            if not answer:
                break
            if answer in [str(n) for n in range(1, len(choices) + 1)]:
                what, text = choices[int(answer) - 1]
                copy(text)
                print(f"Copied {what}.")
    except EOFError:
        pass
    finally:
        copy("")
        print("Clipboard cleared.")


def main(options):
    try:
        folders = [f for f in options.backups.expanduser().iterdir() if f.is_dir()]
        folders.sort(key=backup_date, reverse=True)
    except FileNotFoundError:
        folders = []
    except PermissionError:
        subprocess.run(["open", "x-apple.systempreferences:com.apple.preference.security?Privacy_AllFiles"])
        sys.exit("\nmacOS doesn't let this app read iPhone backups yet. In the window that just opened (Full Disk\n"
                 "Access), switch on the app you ran this in, let it quit and reopen, then run this again.")
    if not folders:
        sys.exit("\nThere are no iPhone backups on this Mac yet. Make one in Finder first.")
    for folder in folders:
        phone = plist(folder / "Info.plist").get("Product Name", "Unknown model")
        print(f"\n{phone}, backed up {backup_date(folder).astimezone():%b %d %Y, %H:%M}")
        if not (folder / "Manifest.db").exists():
            print("  Finder hasn't finished this backup. Run this again when it has.")
            continue
        if plist(folder / "Status.plist").get("SnapshotState") != "finished":
            print("  Finder hasn't marked this backup finished. If it's still running, stop here and try later.")
        try:
            store = read_store(folder)
        except FileNotFoundError:
            print("  The SmartThings app has no credential store in this backup.")
            continue
        if store:
            keys, owner = find_keys(store, options)
            if keys:
                return hand_over(keys, owner)
    sys.exit(f"\nNo key found for this appliance. What to try next: {HELP}")


if __name__ == "__main__":
    options = arguments()
    for stop in STOPS:
        signal.signal(stop, lambda *_: sys.exit(130))  # leave in the normal way, so everything is cleaned up
    try:
        sys.exit(main(options) if os.environ.get("LOCALTHINGS_KEY_READY") else run_with_packages())
    except subprocess.CalledProcessError:
        sys.exit("\nThat didn't work. The message above says why.")
