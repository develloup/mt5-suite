"""Deterministic, synthetic EURUSD tick store; no network/Python ML packages."""
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import sqlite3
import struct
from contextlib import closing

# V2 catalogue contract from Common; fixture intentionally uses raw profiles.
SCHEMA = """
CREATE TABLE meta(name TEXT PRIMARY KEY, value INTEGER NOT NULL CHECK(value>=0));
CREATE TABLE format(wire_version INTEGER NOT NULL CHECK(wire_version=1),
                    segment_layout TEXT NOT NULL CHECK(segment_layout='hex2'));
CREATE TABLE profiles(
    kind TEXT PRIMARY KEY CHECK(kind IN ('ticks','candles')),
    layout TEXT NOT NULL CHECK(layout IN ('raw','soa')),
    codec TEXT NOT NULL CHECK(codec IN ('raw','lz4','zstd:1','zstd:3','zstd:6')),
    chunk_records INTEGER NOT NULL CHECK(chunk_records BETWEEN 1 AND
        CASE kind WHEN 'ticks' THEN 131072 ELSE 65536 END),
    target_bytes INTEGER NOT NULL CHECK(target_bytes BETWEEN 1048576 AND 268435456));
CREATE TABLE containers(
    path TEXT PRIMARY KEY CHECK(length(path)=48 AND substr(path,1,9)='segments/'
        AND substr(path,12,1)='/' AND substr(path,-4)='.mds'
        AND substr(path,10,2)=substr(path,13,2)
        AND substr(path,13,32) NOT GLOB '*[^0-9a-f]*'),
    source TEXT NOT NULL, symbol TEXT NOT NULL, kind TEXT NOT NULL REFERENCES profiles(kind),
    year INTEGER NOT NULL CHECK(year BETWEEN 1970 AND 9998),
    chunks INTEGER NOT NULL CHECK(chunks>0), size INTEGER NOT NULL CHECK(size>32));
CREATE TABLE chunks(
    id INTEGER PRIMARY KEY,
    dataset TEXT NOT NULL CHECK(json_valid(dataset) AND json_array_length(dataset)=4),
    year INTEGER NOT NULL CHECK(year BETWEEN 1970 AND 9998),
    count INTEGER NOT NULL CHECK(count>0),
    first_ms INTEGER NOT NULL, last_ms INTEGER NOT NULL CHECK(last_ms>=first_ms),
    path TEXT NOT NULL REFERENCES containers(path),
    offset INTEGER NOT NULL CHECK(offset>=32), size INTEGER NOT NULL CHECK(size>=88),
    UNIQUE(path,offset));
CREATE TABLE partitions(
    dataset TEXT NOT NULL CHECK(json_valid(dataset) AND json_array_length(dataset)=4),
    day INTEGER NOT NULL CHECK(day>=0),
    begin_revision INTEGER NOT NULL CHECK(begin_revision>=0),
    end_revision INTEGER CHECK(end_revision>begin_revision),
    count INTEGER NOT NULL CHECK(count>=0),
    first_ms INTEGER, last_ms INTEGER, source_fingerprint TEXT,
    state TEXT NOT NULL CHECK(state IN ('complete','empty','deleted')),
    CHECK((state='complete' AND count>0 AND first_ms IS NOT NULL AND last_ms IS NOT NULL
           AND first_ms>=day*86400000 AND last_ms<(day+1)*86400000 AND last_ms>=first_ms)
       OR (state IN ('empty','deleted') AND count=0 AND first_ms IS NULL AND last_ms IS NULL)),
    PRIMARY KEY(dataset,day,begin_revision));
CREATE UNIQUE INDEX partition_active ON partitions(dataset,day) WHERE end_revision IS NULL;
CREATE INDEX partitions_seek ON partitions(dataset,day,begin_revision,end_revision);
CREATE TABLE partition_slices(
    dataset TEXT NOT NULL, day INTEGER NOT NULL, begin_revision INTEGER NOT NULL,
    ordinal INTEGER NOT NULL CHECK(ordinal>=0),
    chunk_id INTEGER NOT NULL REFERENCES chunks(id),
    row_offset INTEGER NOT NULL CHECK(row_offset>=0), count INTEGER NOT NULL CHECK(count>0),
    first_ms INTEGER NOT NULL, last_ms INTEGER NOT NULL CHECK(last_ms>=first_ms),
    CHECK(first_ms>=day*86400000 AND last_ms<(day+1)*86400000),
    PRIMARY KEY(dataset,day,begin_revision,ordinal),
    FOREIGN KEY(dataset,day,begin_revision) REFERENCES partitions(dataset,day,begin_revision));
CREATE INDEX slice_seek ON partition_slices(dataset,first_ms,last_ms);
CREATE INDEX slice_chunk ON partition_slices(chunk_id);
CREATE TABLE candle_sync(candle_dataset TEXT PRIMARY KEY,tick_dataset TEXT NOT NULL,
    tick_revision INTEGER NOT NULL CHECK(tick_revision>=0));
CREATE TABLE candle_sync_days(candle_dataset TEXT NOT NULL,day INTEGER NOT NULL,
    tick_dataset TEXT NOT NULL,tick_revision INTEGER NOT NULL CHECK(tick_revision>=0),
    PRIMARY KEY(candle_dataset,day));
CREATE TRIGGER chunk_group BEFORE INSERT ON chunks BEGIN
    SELECT CASE WHEN NOT EXISTS(
        SELECT 1 FROM containers f JOIN profiles p ON p.kind=f.kind
        WHERE f.path=NEW.path AND f.year=NEW.year AND NEW.offset+NEW.size<=f.size
        AND f.source=json_extract(NEW.dataset,'$[0]') AND f.symbol=json_extract(NEW.dataset,'$[1]')
        AND f.kind=json_extract(NEW.dataset,'$[2]') AND NEW.count<=p.chunk_records
        AND strftime('%Y', NEW.first_ms/1000.0,'unixepoch')=printf('%04d',NEW.year)
        AND strftime('%Y', NEW.last_ms/1000.0,'unixepoch')=printf('%04d',NEW.year)
    ) THEN RAISE(ABORT,'invalid chunk group or extent') END;
END;
CREATE TRIGGER slice_bounds BEFORE INSERT ON partition_slices BEGIN
    SELECT CASE WHEN NOT EXISTS(
        SELECT 1 FROM chunks c JOIN partitions p ON p.dataset=NEW.dataset
        AND p.day=NEW.day AND p.begin_revision=NEW.begin_revision
        WHERE c.id=NEW.chunk_id AND c.dataset=NEW.dataset
        AND NEW.row_offset+NEW.count<=c.count AND NEW.first_ms>=c.first_ms
        AND NEW.last_ms<=c.last_ms AND p.state='complete'
        AND NEW.first_ms>=p.first_ms AND NEW.last_ms<=p.last_ms
    ) THEN RAISE(ABORT,'invalid partition slice') END;
END;
-- The physical layout is immutable. New revisions may only add physical
-- files/chunks/slices; retirement updates the logical partition end_revision.
CREATE TRIGGER container_immutable BEFORE UPDATE ON containers BEGIN SELECT RAISE(ABORT,'immutable container'); END;
CREATE TRIGGER chunk_immutable BEFORE UPDATE ON chunks BEGIN SELECT RAISE(ABORT,'immutable chunk'); END;
CREATE TRIGGER slice_immutable BEFORE UPDATE ON partition_slices BEGIN SELECT RAISE(ABORT,'immutable slice'); END;
CREATE TRIGGER profile_immutable BEFORE UPDATE ON profiles BEGIN SELECT RAISE(ABORT,'immutable profile'); END;
CREATE TRIGGER profile_no_delete BEFORE DELETE ON profiles BEGIN SELECT RAISE(ABORT,'immutable profile'); END;
CREATE TRIGGER format_immutable BEFORE UPDATE ON format BEGIN SELECT RAISE(ABORT,'immutable format'); END;
CREATE TRIGGER format_no_delete BEFORE DELETE ON format BEGIN SELECT RAISE(ABORT,'immutable format'); END;
CREATE TRIGGER partition_retire BEFORE UPDATE ON partitions
WHEN OLD.dataset IS NOT NEW.dataset OR OLD.day IS NOT NEW.day
     OR OLD.begin_revision IS NOT NEW.begin_revision OR OLD.count IS NOT NEW.count
     OR OLD.first_ms IS NOT NEW.first_ms OR OLD.last_ms IS NOT NEW.last_ms
     OR OLD.source_fingerprint IS NOT NEW.source_fingerprint OR OLD.state IS NOT NEW.state
     OR OLD.end_revision IS NOT NULL OR NEW.end_revision IS NULL
BEGIN SELECT RAISE(ABORT,'only active partition retirement permitted'); END;
"""


def generate(root: Path):
    store = root / "MarketData"
    store.mkdir(parents=True)
    with closing(sqlite3.connect(store / "catalog.sqlite")) as db, db:
        db.execute("PRAGMA foreign_keys=ON")
        db.executescript("PRAGMA application_id=1297364274; PRAGMA user_version=2;" + SCHEMA)
        db.executemany("INSERT INTO meta VALUES (?,?)", [("revision", 1), ("min_revision", 1)])
        db.execute("INSERT INTO format VALUES (1,'hex2')")
        db.executemany("INSERT INTO profiles VALUES (?,?,?,?,?)", [
            ("ticks", "raw", "raw", 8192, 32 * 2**20),
            ("candles", "raw", "raw", 1024, 16 * 2**20)])
        db.executescript("""
            CREATE TABLE instruments(symbol TEXT PRIMARY KEY NOT NULL, group_path TEXT NOT NULL DEFAULT 'Unclassified', description TEXT NOT NULL DEFAULT '');
            CREATE TABLE instrument_sources(provider TEXT NOT NULL, provider_symbol TEXT NOT NULL, symbol TEXT NOT NULL REFERENCES instruments(symbol), PRIMARY KEY(provider,provider_symbol));
            INSERT INTO instruments VALUES ('EURUSD','Forex','EURUSD');
            INSERT INTO instrument_sources VALUES ('dukascopy','EURUSD','EURUSD');
        """)
        _populate(store, db)
    return store


def _populate(store, db):
    dataset = json.dumps(["dukascopy", "EURUSD", "ticks", "base"], separators=(",", ":"))
    start = int(datetime(2026, 1, 5, tzinfo=timezone.utc).timestamp()) * 1000
    records = {}
    for i in range(6000):
        timestamp = start + i * 60_000
        bid = 1.1 + .002 * math.sin(i / 80) + .0002 * math.sin(i / 7) + .0000002 * i
        record = struct.pack("<qdddQdddII", timestamp, bid, bid + .0002, bid, 1, 1., 1., 1., 6, 255)
        records.setdefault(timestamp // 86_400_000, []).append(record)
    candle_dataset = json.dumps(["dukascopy", "EURUSD", "candles", "M1"], separators=(",", ":"))
    for day, ticks in records.items():
        candles = []
        for tick in ticks:
            timestamp, bid, ask = struct.unpack_from("<qdd", tick)
            values = [bid] * 4 + [ask] * 4 + [.0002] * 5 + [0., 1., 0., 0.]
            candles.append(struct.pack("<q17d5q", timestamp, *values, 0, 0, 1, 1, 0))
        for schema, record_size, kind, identity, rows in [
                (1, 72, "ticks", dataset, ticks), (2, 184, "m1", candle_dataset, candles)]:
            kind = json.loads(identity)[2]
            first = struct.unpack_from("<q", rows[0])[0]
            last = struct.unpack_from("<q", rows[-1])[0]
            token = hashlib.sha256(f"{identity}:{day}".encode()).hexdigest()[:32]
            name = f"segments/{token[:2]}/{token}.mds"
            path = store / name
            path.parent.mkdir(parents=True, exist_ok=True)
            limit = 8192 if kind == "ticks" else 1024
            chunks = []
            for row_offset in range(0, len(rows), limit):
                batch = rows[row_offset:row_offset + limit]
                payload = b"".join(batch)
                lo = struct.unpack_from("<q", batch[0])[0]
                hi = struct.unpack_from("<q", batch[-1])[0]
                header = struct.pack("<8sIIIIQQqq32s", b"MT5CHK01", schema, 0, 0,
                                     len(batch), len(payload), len(payload), lo, hi,
                                     hashlib.sha256(payload).digest())
                chunks.append((len(batch), lo, hi, header + payload))
            size = 32 + sum(len(chunk[3]) for chunk in chunks)
            path.write_bytes(struct.pack("<8sIIQQ", b"MT5CPK01", 1, 2026, len(chunks), size)
                             + b"".join(chunk[3] for chunk in chunks))
            db.execute("INSERT INTO containers VALUES (?,?,?,?,?,?,?)",
                       (name, "dukascopy", "EURUSD", kind, 2026, len(chunks), size))
            db.execute("INSERT INTO partitions VALUES (?,?,1,NULL,?,?,?,NULL,'complete')",
                       (identity, day, len(rows), first, last))
            offset = 32
            for ordinal, (count, lo, hi, data) in enumerate(chunks):
                cursor = db.execute("INSERT INTO chunks(dataset,year,count,first_ms,last_ms,path,offset,size) VALUES (?,?,?,?,?,?,?,?)",
                                    (identity, 2026, count, lo, hi, name, offset, len(data)))
                db.execute("INSERT INTO partition_slices VALUES (?,?,1,?,?,0,?,?,?)",
                           (identity, day, ordinal, cursor.lastrowid, count, lo, hi))
                offset += len(data)
