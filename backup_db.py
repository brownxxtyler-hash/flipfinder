"""Encrypted SQLite snapshots. Run from a private Linux host, never the web UI."""
import argparse
from contextlib import closing, contextmanager
from datetime import datetime, timezone
import fcntl
import os
from pathlib import Path
import re
import sqlite3
import stat
import tempfile
from cryptography.fernet import Fernet

MAX_BYTES=64*1024*1024
PATTERN=re.compile(r'flipfinder-\d{4}-\d{2}-\d{2}\.sqlite3\.fernet')
HOME=Path.home()
DEFAULT_DB=HOME/'flipfinder.sqlite3'
DEFAULT_DIR=HOME/'.ff_backups'
DEFAULT_KEY=HOME/'.ff_backup_key'

def private_dir(path):
    path=Path(path)
    path.mkdir(mode=0o700,parents=False,exist_ok=True)
    if path.is_symlink() or not path.is_dir() or stat.S_IMODE(path.stat().st_mode)&0o077:
        raise ValueError('Backup directory must be private (0700), not a symlink.')
    return path

@contextmanager
def lock(directory):
    fd=os.open(directory/'.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield
    finally:os.close(fd)

def snapshots(directory):
    return sorted((p for p in directory.iterdir() if PATTERN.fullmatch(p.name) and p.is_file() and not p.is_symlink()),reverse=True)

def cipher(key,directory,create=False):
    key=Path(key)
    if not key.exists():
        if not create or snapshots(directory):raise ValueError('Backup key missing; recover the original key, do not replace it.')
        fd=os.open(key,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,'wb') as f:f.write(Fernet.generate_key());f.flush();os.fsync(f.fileno())
    if key.is_symlink() or not key.is_file() or stat.S_IMODE(key.stat().st_mode)&0o077:raise ValueError('Key must be a private regular file (0600).')
    return Fernet(key.read_bytes())

def connect_readonly(path):
    return sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro',uri=True,timeout=30)

def check(path):
    with closing(connect_readonly(path)) as db:
        if db.execute('PRAGMA integrity_check').fetchall()!=[('ok',)]:raise ValueError('SQLite integrity check failed.')
        names={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not {'accounts','identities','items','daily'}.issubset(names):raise ValueError('Not a FlipFinder database.')

def atomic_write(target,data):
    fd,name=tempfile.mkstemp(prefix='.pending-',dir=target.parent)
    try:
        with os.fdopen(fd,'wb') as f:f.write(data);f.flush();os.fsync(f.fileno())
        os.replace(name,target)
        directory_fd=os.open(target.parent,os.O_DIRECTORY)
        try:os.fsync(directory_fd)
        finally:os.close(directory_fd)
    finally:
        if os.path.exists(name):os.unlink(name)

def backup(source,directory,key,keep=7,now=None):
    source=Path(source);directory=private_dir(directory)
    if not 1<=keep<=30:raise ValueError('Keep must be 1–30 snapshots.')
    if not source.is_file():raise ValueError('Source database does not exist.')
    with lock(directory):
        crypt=cipher(key,directory,create=True)
        with tempfile.TemporaryDirectory(prefix='.snapshot-',dir=directory) as work:
            temp=Path(work)/'copy.sqlite3'
            with closing(connect_readonly(source)) as src,closing(sqlite3.connect(temp)) as dst:
                if src.execute('PRAGMA page_count').fetchone()[0]*src.execute('PRAGMA page_size').fetchone()[0]>MAX_BYTES:raise ValueError('Database exceeds 64 MiB; review backup capacity.')
                src.backup(dst,pages=256,sleep=0.1)
            check(temp)
            if temp.stat().st_size>MAX_BYTES:raise ValueError('Snapshot exceeds 64 MiB.')
            raw=temp.read_bytes();encrypted=crypt.encrypt(raw)
            if crypt.decrypt(encrypted)!=raw:raise ValueError('Encryption verification failed.')
            day=(now or datetime.now(timezone.utc)).date().isoformat()
            target=directory/f'flipfinder-{day}.sqlite3.fernet'
            atomic_write(target,encrypted)
        for old in snapshots(directory)[keep:]:old.unlink()
        return target

def verify(directory,key):
    directory=private_dir(directory)
    with lock(directory):
        crypt=cipher(key,directory)
        files=snapshots(directory)
        if not files:raise ValueError('No snapshots found.')
        latest=files[0]
        if latest.stat().st_size>2*MAX_BYTES:raise ValueError('Snapshot exceeds supported size.')
        raw=crypt.decrypt(latest.read_bytes())
        if len(raw)>MAX_BYTES:raise ValueError('Snapshot exceeds supported size.')
        with tempfile.TemporaryDirectory(prefix='.verify-',dir=directory) as work:
            temp=Path(work)/'copy.sqlite3';temp.write_bytes(raw);check(temp)
        return latest

def main():
    os.umask(0o077)
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['backup','verify'])
    p.add_argument('--db',type=Path,default=DEFAULT_DB)
    p.add_argument('--directory',type=Path,default=DEFAULT_DIR)
    p.add_argument('--key',type=Path,default=DEFAULT_KEY)
    p.add_argument('--keep',type=int,default=7)
    args=p.parse_args()
    try:
        result=backup(args.db,args.directory,args.key,args.keep) if args.action=='backup' else verify(args.directory,args.key)
    except Exception as exc:
        # Avoid printing database contents, key material or provider secrets.
        print('BACKUP ERROR:',type(exc).__name__,str(exc) if isinstance(exc,ValueError) else 'Check private host configuration and disk space.')
        raise SystemExit(1)
    print(('BACKUP OK: ' if args.action=='backup' else 'VERIFY OK: ')+result.name)

if __name__=='__main__':main()
