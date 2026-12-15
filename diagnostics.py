"""Read-only local diagnostics; no provider calls, secrets or database contents."""
from contextlib import closing
from datetime import datetime,timezone
from pathlib import Path
import re,sqlite3,stat,time,shutil

def backup_status(directory,key,now=None):
    now=time.time() if now is None else now
    directory=Path(directory);key=Path(key)
    try:
        if not directory.exists():return dict(status='not_found',count=0,latest=None,age_hours=None)
        if directory.is_symlink() or not directory.is_dir() or stat.S_IMODE(directory.stat().st_mode)&0o077:
            return dict(status='permissions_warning',count=None,latest=None,age_hours=None)
        files=[p for p in directory.iterdir() if re.fullmatch(r'flipfinder-\d{4}-\d{2}-\d{2}\.sqlite3\.fernet',p.name) and not p.is_symlink() and p.is_file()]
        if not files:return dict(status='not_found',count=0,latest=None,age_hours=None)
        latest=max(files,key=lambda p:p.stat().st_mtime)
        info=latest.stat()
        age=round(max(0,now-info.st_mtime)/3600,1)
        valid_key=key.is_file() and not key.is_symlink() and not stat.S_IMODE(key.stat().st_mode)&0o077
        status='key_or_permissions_warning' if not valid_key or stat.S_IMODE(info.st_mode)&0o077 else 'empty_file' if info.st_size==0 else 'stale' if age>36 else 'recent_file'
        return dict(status=status,count=len(files),latest=datetime.fromtimestamp(info.st_mtime,timezone.utc).isoformat(),age_hours=age)
    except OSError:return dict(status='unavailable',count=None,latest=None,age_hours=None)

def local_health(database):
    path=Path(database)
    result=dict(database='unavailable',database_bytes=None,filesystem_free_bytes=None)
    try:
        with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True,timeout=2)) as db:
            db.execute('PRAGMA query_only=ON')
            count=db.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name IN ('accounts','identities','items','daily')").fetchone()[0]
            result['database']='readable' if count==4 else 'schema_warning'
            result['database_bytes']=db.execute('PRAGMA page_count').fetchone()[0]*db.execute('PRAGMA page_size').fetchone()[0]
    except (sqlite3.Error,OSError,ValueError):pass
    try:result['filesystem_free_bytes']=shutil.disk_usage(path.resolve().parent).free
    except OSError:pass
    return result
