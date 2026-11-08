"""Durable, paper-only cycle lifecycle with append-only transition events."""
from __future__ import annotations
import json
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Mapping

class CycleState(str, Enum):
    CREATED="CREATED"; RESERVED="RESERVED"; RUNNING="RUNNING"
    PARTIALLY_FILLED="PARTIALLY_FILLED"; FILLED="FILLED"; COMPLETED="COMPLETED"
    REJECTED="REJECTED"; CANCELLED="CANCELLED"
    NEEDS_RECONCILIATION="NEEDS_RECONCILIATION"; RELEASED="RELEASED"

class CycleStateError(RuntimeError): pass
class CycleVersionConflict(CycleStateError): pass
class CycleEventConflict(CycleStateError): pass

_ALLOWED={
 CycleState.CREATED:{CycleState.RESERVED,CycleState.REJECTED},
 CycleState.RESERVED:{CycleState.RUNNING,CycleState.RELEASED,CycleState.NEEDS_RECONCILIATION},
 CycleState.RUNNING:{CycleState.PARTIALLY_FILLED,CycleState.FILLED,CycleState.REJECTED,CycleState.CANCELLED,CycleState.NEEDS_RECONCILIATION},
 CycleState.PARTIALLY_FILLED:{CycleState.RUNNING,CycleState.FILLED,CycleState.CANCELLED,CycleState.NEEDS_RECONCILIATION},
 CycleState.FILLED:{CycleState.COMPLETED,CycleState.NEEDS_RECONCILIATION},
 CycleState.NEEDS_RECONCILIATION:{CycleState.COMPLETED,CycleState.RELEASED},
 CycleState.COMPLETED:set(),CycleState.REJECTED:set(),CycleState.CANCELLED:set(),CycleState.RELEASED:set()
}

@dataclass(frozen=True,slots=True)
class CycleSnapshot:
 cycle_id:str
 opportunity_id:str
 route_id:str
 state:CycleState
 version:int
 details:Mapping[str,str]

class PaperCycleStore:
 """SQLite state machine. It records simulation state only; it sends no orders."""
 def __init__(self,database_path:str|Path):
  self.database_path=str(database_path)
  with self._connect() as db:
   db.execute("""CREATE TABLE IF NOT EXISTS paper_cycles(
    cycle_id TEXT PRIMARY KEY,opportunity_id TEXT NOT NULL,route_id TEXT NOT NULL,
    state TEXT NOT NULL,version INTEGER NOT NULL,details_json TEXT NOT NULL)""")
   db.execute("""CREATE TABLE IF NOT EXISTS paper_cycle_events(
    cycle_id TEXT NOT NULL REFERENCES paper_cycles(cycle_id),event_id TEXT NOT NULL,
    from_state TEXT,to_state TEXT NOT NULL,version INTEGER NOT NULL,details_json TEXT NOT NULL,
    PRIMARY KEY(cycle_id,event_id),UNIQUE(cycle_id,version))""")
 @contextmanager
 def _connect(self):
  db=sqlite3.connect(self.database_path,timeout=10,isolation_level=None)
  try:
   db.execute("PRAGMA foreign_keys=ON"); yield db
  finally: db.close()
 @staticmethod
 def _details(details):
  values=dict(details or {})
  if any(not isinstance(k,str) or not isinstance(v,str) for k,v in values.items()):
   raise ValueError("cycle event details must be string-to-string")
  return json.dumps(values,sort_keys=True,separators=(",",":"))
 @staticmethod
 def _snapshot(row):
  return CycleSnapshot(row[0],row[1],row[2],CycleState(row[3]),row[4],json.loads(row[5]))
 def create(self,cycle_id,opportunity_id,route_id):
  if not cycle_id or not opportunity_id or not route_id: raise ValueError("cycle_id, opportunity_id and route_id are required")
  with self._connect() as db:
   db.execute("BEGIN IMMEDIATE")
   row=db.execute("SELECT cycle_id,opportunity_id,route_id,state,version,details_json FROM paper_cycles WHERE cycle_id=?",(cycle_id,)).fetchone()
   if row:
    db.rollback()
    if row[1:3]==(opportunity_id,route_id): return self._snapshot(row)
    raise CycleEventConflict("cycle_id already belongs to another opportunity or route")
   db.execute("INSERT INTO paper_cycles VALUES(?,?,?,'CREATED',0,'{}')",(cycle_id,opportunity_id,route_id)); db.commit()
  return CycleSnapshot(cycle_id,opportunity_id,route_id,CycleState.CREATED,0,{})
 def get(self,cycle_id):
  with self._connect() as db:
   row=db.execute("SELECT cycle_id,opportunity_id,route_id,state,version,details_json FROM paper_cycles WHERE cycle_id=?",(cycle_id,)).fetchone()
  if row is None: raise KeyError(cycle_id)
  return self._snapshot(row)
 def transition(self,cycle_id,event_id,target,*,expected_version,details=None):
  if not event_id: raise ValueError("event_id is required")
  if not isinstance(target,CycleState): raise ValueError("target must be a CycleState")
  payload=self._details(details)
  with self._connect() as db:
   db.execute("BEGIN IMMEDIATE")
   row=db.execute("SELECT cycle_id,opportunity_id,route_id,state,version,details_json FROM paper_cycles WHERE cycle_id=?",(cycle_id,)).fetchone()
   if row is None: db.rollback(); raise KeyError(cycle_id)
   prior=db.execute("SELECT to_state,version,details_json FROM paper_cycle_events WHERE cycle_id=? AND event_id=?",(cycle_id,event_id)).fetchone()
   if prior:
    db.rollback()
    if prior==(target.value,expected_version+1,payload): return self._snapshot(row)
    raise CycleEventConflict("event_id was already used with a different payload")
   current=CycleState(row[3])
   if row[4]!=expected_version:
    db.rollback(); raise CycleVersionConflict(f"expected version {expected_version}, current version is {row[4]}")
   if target not in _ALLOWED[current]:
    db.rollback(); raise CycleStateError(f"transition not allowed: {current.value} -> {target.value}")
   version=row[4]+1
   db.execute("INSERT INTO paper_cycle_events VALUES(?,?,?,?,?,?)",(cycle_id,event_id,current.value,target.value,version,payload))
   db.execute("UPDATE paper_cycles SET state=?,version=?,details_json=? WHERE cycle_id=?",(target.value,version,payload,cycle_id))
   db.commit()
  return CycleSnapshot(row[0],row[1],row[2],target,version,json.loads(payload))
 def events(self,cycle_id):
  with self._connect() as db:
   if db.execute("SELECT 1 FROM paper_cycles WHERE cycle_id=?",(cycle_id,)).fetchone() is None: raise KeyError(cycle_id)
   rows=db.execute("SELECT event_id,from_state,to_state,version,details_json FROM paper_cycle_events WHERE cycle_id=? ORDER BY version",(cycle_id,)).fetchall()
  return tuple((r[0],r[1],r[2],r[3],json.loads(r[4])) for r in rows)
