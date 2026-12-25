"""New API R1.1: only journal policy change. R1 and production remain untouched."""
from cognitive_api import Adapter
class WalFullAdapter(Adapter):
 def __init__(self,dbpath):
  super().__init__(dbpath)
  try:
   assert self.db.execute('PRAGMA journal_mode=WAL').fetchone()[0]=='wal'
   self.db.execute('PRAGMA synchronous=FULL')
   assert self.db.execute('PRAGMA synchronous').fetchone()[0]==2
  except Exception:
   self.close()
   raise
