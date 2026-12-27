"""Make iPhone backups in the real on-disk format, with made-up keys, so no test needs anybody's data."""
import hashlib
import os
import plistlib
import sqlite3
import struct
from plistlib import UID

import cbor2
from Crypto.Cipher import AES

APP = "AppDomain-com.samsung.oneconnect4ios"
STORE = "Library/Security/oic_svr_db_client.dat"


def key(device, data, encoding="oic.sec.encoding.raw"):
    return {"subjectuuid": device, "credtype": 1, "privatedata": {"data": data, "encoding": encoding}}


def certificate(device):
    return {"subjectuuid": device, "credtype": 8, "credusage": "oic.sec.cred.trustca"}


def store(owner, records, nested=True):
    """SmartThings' credential store. The real one holds the cred section as CBOR inside CBOR."""
    cred = {"creds": records, "rowneruuid": owner}
    return cbor2.dumps({"cred": cbor2.dumps(cred) if nested else cred, "doxm": b"\xa0"})


def backup(folder, phone, when, credentials=None, password=None, state="finished"):
    """One backup of one phone. It's encrypted if it has a password."""
    folder.mkdir(parents=True)
    manifest = {"IsEncrypted": password is not None, "Version": "10.0"}
    if password is not None:
        manifest["BackupKeyBag"], class_keys = keybag(password)
    files = {("HomeDomain", "Library/Preferences/test.plist"): b"x" * 100}
    if credentials is not None:
        files[(APP, STORE)] = credentials

    listing = sqlite3.connect(folder / "plain.db")
    listing.execute("CREATE TABLE Files (fileID TEXT, domain TEXT, relativePath TEXT, flags INTEGER, file BLOB)")
    for (domain, path), data in files.items():
        name = hashlib.sha1(f"{domain}-{path}".encode()).hexdigest()
        record = {"Size": len(data), "ProtectionClass": 3, "LastModified": 1790000000}
        objects = ["$null", record]
        if password is not None:
            file_key = os.urandom(32)
            record["EncryptionKey"] = UID(2)
            objects.append({"NS.data": struct.pack("<l", 3) + wrap(class_keys[3], file_key)})
            data = encrypt(file_key, data)
        (folder / name[:2]).mkdir(exist_ok=True)
        (folder / name[:2] / name).write_bytes(data)
        archive = {"$version": 100000, "$archiver": "NSKeyedArchiver", "$top": {"root": UID(1)}, "$objects": objects}
        listing.execute("INSERT INTO Files VALUES (?, ?, ?, 1, ?)",
                        (name, domain, path, plistlib.dumps(archive, fmt=plistlib.FMT_BINARY)))
    listing.commit()
    listing.close()

    data = (folder / "plain.db").read_bytes()
    (folder / "plain.db").unlink()
    if password is not None:
        manifest_key = os.urandom(32)
        manifest["ManifestKey"] = struct.pack("<l", 4) + wrap(class_keys[4], manifest_key)
        data = encrypt(manifest_key, data)
    (folder / "Manifest.db").write_bytes(data)
    (folder / "Manifest.plist").write_bytes(plistlib.dumps(manifest, fmt=plistlib.FMT_BINARY))
    (folder / "Info.plist").write_bytes(plistlib.dumps({"Product Name": phone, "Last Backup Date": when}))
    (folder / "Status.plist").write_bytes(plistlib.dumps({"SnapshotState": state}))


def keybag(password):
    """The list of class keys that the backup password unlocks. iOS uses far more rounds than this."""
    first_salt, salt, rounds = os.urandom(20), os.urandom(20), 1000
    first = hashlib.pbkdf2_hmac("sha256", password.encode(), first_salt, rounds, 32)
    unlock = hashlib.pbkdf2_hmac("sha1", first, salt, rounds, 32)
    class_keys = {number: os.urandom(32) for number in range(1, 12)}
    bag = [(b"VERS", 5), (b"TYPE", 1), (b"UUID", os.urandom(16)), (b"HMCK", os.urandom(40)), (b"WRAP", 1),
           (b"SALT", salt), (b"ITER", rounds), (b"DPWT", 1), (b"DPIC", rounds), (b"DPSL", first_salt)]
    for number, class_key in class_keys.items():
        bag += [(b"UUID", os.urandom(16)), (b"CLAS", number), (b"WRAP", 2), (b"KTYP", 0),
                (b"WPKY", wrap(unlock, class_key))]
    values = [(tag, struct.pack(">L", value) if isinstance(value, int) else value) for tag, value in bag]
    return b"".join(tag + struct.pack(">L", len(value)) + value for tag, value in values), class_keys


def wrap(with_key, key_to_wrap):
    return AES.new(with_key, AES.MODE_KW).seal(key_to_wrap)


def encrypt(file_key, data):
    padding = 16 - len(data) % 16
    return AES.new(file_key, AES.MODE_CBC, iv=bytes(16)).encrypt(data + bytes([padding]) * padding)
