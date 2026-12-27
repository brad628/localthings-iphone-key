"""Run the script in a terminal on made-up backups, typing what a person would type.

    pip install iphone_backup_decrypt==0.12.0 cbor2==5.9.0 pycryptodome==3.23.0
    python3 -m unittest discover tests
"""
import base64
import os
import pty
import select
import subprocess
import sys
import tempfile
import unittest
import uuid
from datetime import datetime
from pathlib import Path

import fake_backups as fake

SCRIPT = Path(__file__).resolve().parents[1] / "localthings_key.py"
WASHER, FRIDGE, OWNER, STRANGER = (str(uuid.uuid4()) for _ in range(4))
KEY, OLDER_KEY = os.urandom(16), os.urandom(16)
PASSWORD = "correct horse"
TODAY, LAST_YEAR = datetime(2026, 12, 25, 15, 41), datetime(2025, 3, 2, 12, 0)


def clipboard():
    return subprocess.run(["pbpaste"], stdout=subprocess.PIPE, check=True).stdout.decode()


class Terminal:
    """The script, running in a terminal window."""

    def __init__(self, *arguments, install=False, **environment):
        env = dict(os.environ, **environment)
        if not install:
            env["LOCALTHINGS_KEY_READY"] = "1"  # use the packages these tests already have
        self.output, self.read_so_far = "", 0
        self.process, self.screen = pty.fork()
        if self.process == 0:
            os.execve(sys.executable, [sys.executable, "-I", str(SCRIPT), *map(str, arguments)], env)

    def read(self):
        """The next piece of output, or an empty string when the script has ended."""
        if not select.select([self.screen], [], [], 240)[0]:
            raise TimeoutError(self.output)
        try:
            text = os.read(self.screen, 4096).decode().replace("\r\n", "\n")
        except OSError:  # how Linux says that the terminal has closed
            text = ""
        self.output += text
        return text

    def wait_for(self, text):
        while text not in self.output[self.read_so_far:]:
            if not self.read():
                raise AssertionError(f"The script ended before it said {text!r}:\n{self.output}")
        self.read_so_far = self.output.index(text, self.read_so_far) + len(text)

    def type(self, text):
        os.write(self.screen, text.encode() + b"\n")

    def press_control_c(self):
        os.write(self.screen, b"\x03")
        self.exit_status()

    def close_the_window(self):
        os.close(self.screen)
        os.waitpid(self.process, 0)

    def exit_status(self):
        while self.read():
            pass
        return os.waitstatus_to_exitcode(os.waitpid(self.process, 0)[1])


class LocalThingsKey(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.backups, self.scratch = Path(temporary.name) / "Backup", Path(temporary.name) / "Temporary"
        self.backups.mkdir()
        self.scratch.mkdir()
        subprocess.run(["pbcopy"], input=b"something else", check=True)

    def backup(self, name, when=TODAY, **details):
        fake.backup(self.backups / name, name, when, **details)

    def find(self, *arguments, **options):
        return Terminal(WASHER, "--backups", self.backups, *arguments, TMPDIR=str(self.scratch), **options)

    def finish(self, terminal):
        """Press Return at the menu. Nothing may be left behind, and the key must never have been shown."""
        terminal.type("")
        self.assertEqual(terminal.exit_status(), 0)
        self.check_nothing_left()
        self.check_nothing_private(terminal)

    def check_nothing_left(self):
        self.assertEqual(clipboard(), "")
        self.assertEqual(list(self.scratch.iterdir()), [])

    def check_nothing_private(self, terminal):
        for private in (KEY.hex(), base64.b64encode(KEY).decode(), WASHER, FRIDGE, OWNER, PASSWORD):
            self.assertNotIn(private, terminal.output)

    def test_copies_the_key_from_an_encrypted_backup(self):
        records = [fake.certificate(OWNER), fake.key(FRIDGE, os.urandom(16)), fake.key(WASHER, KEY)]
        self.backup("iPhone", credentials=fake.store(OWNER, records), password=PASSWORD)
        terminal = self.find(install=True)  # downloads the packages, as it does for everybody
        terminal.wait_for("Backup password")
        terminal.type("wrong")
        terminal.wait_for("isn't this backup's password")
        terminal.wait_for("Backup password")
        terminal.type(PASSWORD)
        terminal.wait_for("Device keys in this backup: 2. For this appliance: 1.")
        terminal.wait_for("finish: ")
        self.assertEqual(clipboard(), KEY.hex())
        terminal.type("2")
        terminal.wait_for("Copied the identity.")
        self.assertEqual(clipboard(), OWNER)
        terminal.type("1")
        terminal.wait_for("Copied the key.")
        self.assertEqual(clipboard(), KEY.hex())
        self.finish(terminal)

    def test_looks_in_older_backups_too(self):
        self.backup("New iPhone", credentials=fake.store(OWNER, [fake.key(FRIDGE, os.urandom(16))]), password=PASSWORD)
        text_key = fake.key(WASHER, base64.b64encode(KEY).decode(), "oic.sec.encoding.base64")
        self.backup("Old iPhone", LAST_YEAR, credentials=fake.store(OWNER, [text_key], nested=False))
        terminal = self.find()
        terminal.wait_for("New iPhone, backed up Dec 25 2026")
        terminal.wait_for("Backup password")
        terminal.type(PASSWORD)
        terminal.wait_for("For this appliance: 0.")
        terminal.wait_for("Old iPhone, backed up Mar 02 2025")
        terminal.wait_for("finish: ")
        self.assertEqual(clipboard(), KEY.hex())
        self.finish(terminal)

    def test_says_whether_the_owner_matches(self):
        self.backup("iPhone", credentials=fake.store(OWNER, [fake.key(WASHER, KEY)]))
        for filled_in, answer in ((OWNER, "filled in: yes"), (STRANGER, "filled in: NO")):
            terminal = self.find("--owner", filled_in)
            terminal.wait_for(answer)
            terminal.wait_for("finish: ")
            self.finish(terminal)

    def test_offers_every_key_the_appliance_has(self):
        records = [fake.key(uuid.UUID(WASHER).bytes, OLDER_KEY), fake.key(WASHER, KEY), fake.key(WASHER, b"unusable")]
        self.backup("iPhone", credentials=fake.store(OWNER, records))
        terminal = self.find()
        terminal.wait_for("in a form this script can't read")
        terminal.wait_for("finish: ")
        self.assertEqual(clipboard(), KEY.hex())
        terminal.type("3")
        terminal.wait_for("Copied an older key.")
        self.assertEqual(clipboard(), OLDER_KEY.hex())
        self.finish(terminal)

    def test_leaves_out_the_identity_when_the_backup_has_none(self):
        self.backup("iPhone", credentials=fake.store(None, [fake.key(WASHER, KEY)]))
        terminal = self.find()
        terminal.wait_for("finish: ")
        self.assertNotIn("copy the identity", terminal.output)
        self.finish(terminal)

    def test_says_when_there_is_no_key(self):
        self.backup("Empty iPad", password=PASSWORD)
        self.backup("Skipped iPhone", credentials=fake.store(OWNER, [fake.key(WASHER, KEY)]), password="another one")
        self.backup("Other iPhone", LAST_YEAR, credentials=fake.store(OWNER, [fake.key(FRIDGE, KEY)]))
        (self.backups / "Unfinished").mkdir()
        terminal = self.find()
        for _ in range(2):  # the two encrypted ones have the same date, so either can come first
            terminal.wait_for("Backup password")
            terminal.type(PASSWORD if "Empty iPad" in terminal.output.splitlines()[-2] else "")
        self.assertEqual(terminal.exit_status(), 1)
        self.assertIn("no credential store in this backup", terminal.output)
        self.assertIn("Finder hasn't finished this backup", terminal.output)
        self.assertIn("No key found for this appliance.", terminal.output)
        self.assertEqual(clipboard(), "something else")
        self.check_nothing_private(terminal)

    def test_cleans_up_when_stopped_early(self):
        self.backup("iPhone", credentials=fake.store(OWNER, [fake.key(WASHER, KEY)]))
        for stop in (Terminal.press_control_c, Terminal.close_the_window):
            with self.subTest(stop.__name__):
                terminal = self.find(install=True)
                terminal.wait_for("finish: ")
                self.assertEqual(clipboard(), KEY.hex())
                stop(terminal)
                self.check_nothing_left()

    def test_stops_without_backups(self):
        terminal = self.find()
        self.assertEqual(terminal.exit_status(), 1)
        self.assertIn("no iPhone backups", terminal.output)

    @unittest.skipIf(os.geteuid() == 0, "root can read everything")
    def test_opens_settings_when_macos_blocks_the_backups(self):
        with tempfile.TemporaryDirectory() as folder:
            stand_in = Path(folder, "open")
            stand_in.write_text('#!/bin/sh\necho "opened $1"\n')
            stand_in.chmod(0o755)
            self.backups.chmod(0)
            self.addCleanup(self.backups.chmod, 0o700)
            terminal = self.find(PATH=folder + ":" + os.environ["PATH"])
            self.assertEqual(terminal.exit_status(), 1)
        self.assertIn("opened x-apple.systempreferences", terminal.output)
        self.assertIn("Full Disk", terminal.output)

    def test_refuses_to_run_without_a_terminal(self):
        run = subprocess.run([sys.executable, "-I", str(SCRIPT), WASHER], stdin=subprocess.DEVNULL,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        self.assertEqual(run.returncode, 1)
        self.assertIn(b"Run this yourself in a terminal window", run.stdout)

    def test_asks_for_a_real_device_id(self):
        run = subprocess.run([sys.executable, "-I", str(SCRIPT), "DEVICE-ID"], stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT)
        self.assertEqual(run.returncode, 2)
        self.assertIn(b"invalid UUID value", run.stdout)


if __name__ == "__main__":
    unittest.main()
