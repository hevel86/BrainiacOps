"""Prepare the exclusive Hermes PVC before either /opt/data subPath mount."""
import hashlib
import os
from pathlib import Path
import stat
import sys

if len(sys.argv) != 2:
    raise SystemExit('Expected a dedicated volume mount path')
ROOT = Path(sys.argv[1]).resolve(strict=True)
HOME = ROOT / 'hermes-home'
STAGE = ROOT / '.hermes-migrating'
MARKER = ROOT / '.hermes-migration-v1'
PREFIX = b'hermes-flat-to-home-v1:'


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def check_directory(directory):
    info = directory.lstat()
    require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.geteuid(),
            'Refusing non-directory or foreign home')


def migration_id(paths):
    # Same-filesystem renames preserve these identities across restarts.
    items = sorted((p.name, p.lstat().st_ino) for p in paths)
    digest = hashlib.sha256()
    for name, inode in items:
        digest.update(os.fsencode(name) + b'\0' + str(inode).encode() + b'\0')
    return PREFIX + digest.digest()


def prepare():
    root = ROOT.stat()
    require(root.st_gid == os.getegid() and root.st_mode & 0o2770 == 0o2770,
            'Expected fsGroup and setgid on the volume root')
    entries = set(ROOT.iterdir()) - {ROOT / 'lost+found'}
    marker = None
    if MARKER in entries:
        entries.remove(MARKER)
        info = MARKER.lstat()
        require(entries and stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid()
                and info.st_nlink == 1 and info.st_size == len(PREFIX) + hashlib.sha256().digest_size,
                'Invalid migration marker')
        marker = MARKER.read_bytes()
        require(marker.startswith(PREFIX), 'Unrecognized migration marker')
    if entries and HOME not in entries:
        # The Recreate strategy ensures exclusive access. A crash leaves each
        # name in exactly one directory, even between the last move and publish.
        staged = STAGE in entries
        moved = set()
        if staged:
            require(marker is not None, 'Refusing unmarked staging directory')
            entries.remove(STAGE)
            check_directory(STAGE)
            moved = set(STAGE.iterdir())
        paths = entries | moved
        by_name = {p.name: p for p in paths}
        require(len(by_name) == len(paths), 'Ambiguous partial migration; will not overwrite')
        for name in ('.env', 'config.yaml', 'state.db'):
            require(name in by_name and stat.S_ISREG(by_name[name].lstat().st_mode),
                    'Unrecognized legacy volume; refusing to migrate')
        expected = migration_id(paths)
        if marker is None:
            with MARKER.open('xb') as stream:
                stream.write(expected)
        else:
            require(marker == expected, 'Migration contents changed')
        if not staged:
            STAGE.mkdir(mode=0o700)
        STAGE.chmod(0o700)
        for path in entries:
            path.rename(STAGE / path.name)
        STAGE.rename(HOME)
        MARKER.unlink()
    elif not entries:
        HOME.mkdir(mode=0o700)
    else:
        require(entries == {HOME}, 'Unexpected volume layout')
    check_directory(HOME)
    if HOME in entries and marker is not None:
        require(marker == migration_id(HOME.iterdir()), 'Published migration contents changed')
        MARKER.unlink()
    HOME.chmod(0o700)


if __name__ == '__main__':
    prepare()
