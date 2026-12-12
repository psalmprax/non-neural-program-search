"""Persistent authenticated evidence inbox; deliberately separate from posterior updates."""
import math
import sqlite3
import hashlib
from .axiom_execution import canonical, verify

class EvidenceInbox:
    def __init__(self,path,*,key,approved_digest):
        if not isinstance(key,bytes) or len(key)<32:
            raise ValueError("invalid key")
        self.key=key
        self.approved_digest=approved_digest
        self.db=sqlite3.connect(path)
        self.db.execute("CREATE TABLE IF NOT EXISTS evidence (nonce TEXT PRIMARY KEY, digest TEXT UNIQUE NOT NULL, record BLOB NOT NULL)")
        self.db.commit()

    def accept(self,record,*,expected_x,expected_nonce):
        if not isinstance(record,dict) or not verify(record,self.key):
            raise ValueError("authentication failed")
        if (record.get("schema")!="axiom-execution-v1" or record.get("executable_sha256")!=self.approved_digest
                or type(record.get("x")) is not int or record["x"]!=expected_x
                or record.get("nonce")!=expected_nonce or not isinstance(expected_nonce,str) or not 1<=len(expected_nonce)<=128):
            raise ValueError("request binding failed")
        value=record.get("measurement")
        if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value):
            raise ValueError("invalid measurement")
        payload=canonical(record)
        digest=hashlib.sha256(payload).hexdigest()
        try:
            with self.db:
                self.db.execute("INSERT INTO evidence VALUES (?,?,?)",(expected_nonce,digest,payload))
        except sqlite3.IntegrityError as exc:
            raise ValueError("replayed evidence") from exc
        return digest

    def close(self):
        self.db.close()
