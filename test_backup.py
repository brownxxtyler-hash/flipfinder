import sqlite3,tempfile,unittest
from pathlib import Path
from datetime import datetime,timezone
from contextlib import closing
from backup_db import backup,verify,snapshots
from cryptography.fernet import Fernet,InvalidToken

class BackupTests(unittest.TestCase):
    def setUp(self):
        self.work=tempfile.TemporaryDirectory()
        self.root=Path(self.work.name);self.db=self.root/'source.sqlite3';self.directory=self.root/'backups';self.key=self.root/'key'
        with closing(sqlite3.connect(self.db)) as db:
            for name in ('accounts','identities','items','daily'):db.execute('CREATE TABLE '+name+' (value TEXT)')
            db.execute("INSERT INTO items VALUES('private example')");db.commit()
    def tearDown(self):self.work.cleanup()
    def test_encrypted_snapshot_and_rotation(self):
        for d in range(1,5):
            path=backup(self.db,self.directory,self.key,keep=2,now=datetime(2026,1,d,tzinfo=timezone.utc))
        self.assertEqual(len(snapshots(self.directory)),2)
        self.assertEqual(verify(self.directory,self.key),path)
        self.assertNotIn(b'private example',path.read_bytes())
        self.assertEqual(self.key.stat().st_mode&0o777,0o600)
        self.assertEqual(path.stat().st_mode&0o777,0o600)
        self.assertTrue(Fernet(self.key.read_bytes()).decrypt(path.read_bytes()).startswith(b'SQLite format 3'))
    def test_missing_key_and_corruption(self):
        path=backup(self.db,self.directory,self.key);self.key.unlink()
        with self.assertRaises(ValueError):backup(self.db,self.directory,self.key)
        self.assertTrue(path.exists())
    def test_tamper_detected(self):
        path=backup(self.db,self.directory,self.key);path.write_bytes(b'invalid')
        with self.assertRaises(InvalidToken):verify(self.directory,self.key)
    def test_missing_db_no_creation(self):
        missing=self.root/'missing.sqlite3'
        with self.assertRaises(ValueError):backup(missing,self.directory,self.key)
        self.assertFalse(missing.exists())
if __name__=='__main__':unittest.main()
