-- Keep the canonical JSON line verbatim. Checks use IS/COALESCE so missing
-- fields cannot pass through SQLite's treatment of NULL CHECK results.
CREATE TABLE proposal_log (
  seq INTEGER PRIMARY KEY AUTOINCREMENT,
  written_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
  line TEXT NOT NULL CHECK (json_valid(line) AND instr(line, char(10)) = 0 AND instr(line, char(13)) = 0),
  CHECK (COALESCE(length(trim(json_extract(line, '$.author'))), 0) > 0),
  CHECK (COALESCE(length(trim(json_extract(line, '$.parent'))), 0) > 0),
  CHECK (COALESCE(json_extract(line, '$.surface') IN ('Meridian', 'Chat', 'Ingest', 'Agent'), 0)),
  CHECK (json_type(line, '$.canonical') IS 'text'),
  CHECK (
    (json_extract(line, '$.address') IS NULL AND json_extract(line, '$.verdict') IS NULL)
    OR COALESCE(
      length(json_extract(line, '$.address')) = 71
      AND substr(json_extract(line, '$.address'), 1, 7) = 'sha256:'
      AND substr(json_extract(line, '$.address'), 8) NOT GLOB '*[^0-9a-f]*'
      AND json_extract(line, '$.verdict') IN ('Admitted', 'Queued'), 0
    )
  )
) STRICT;

CREATE TABLE evaluation_log (
  seq INTEGER PRIMARY KEY AUTOINCREMENT,
  written_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
  line TEXT NOT NULL CHECK (json_valid(line) AND instr(line, char(10)) = 0 AND instr(line, char(13)) = 0),
  CHECK (COALESCE(length(trim(json_extract(line, '$.claim'))), 0) > 0),
  CHECK (COALESCE(length(trim(json_extract(line, '$.implementation'))), 0) > 0),
  CHECK (COALESCE(length(trim(json_extract(line, '$.author'))), 0) > 0),
  CHECK (COALESCE(json_extract(line, '$.outcome') IN ('Passes', 'Fails', 'Examined', 'Vacuous', 'CannotBeGrounded'), 0)),
  CHECK (COALESCE(json_type(line, '$.population') = 'null'
    OR (json_type(line, '$.population') = 'integer' AND json_extract(line, '$.population') >= 0), 0)),
  CHECK (json_extract(line, '$.outcome') NOT IN ('Passes', 'Fails', 'Examined')
    OR COALESCE(json_extract(line, '$.population') > 0, 0)),
  CHECK (json_extract(line, '$.author') NOT LIKE 'machine:%'
    OR json_extract(line, '$.outcome') NOT IN ('Passes', 'Fails'))
) STRICT;

CREATE TRIGGER proposal_no_update BEFORE UPDATE ON proposal_log
BEGIN SELECT RAISE(ABORT, 'proposal_log is append-only'); END;
CREATE TRIGGER proposal_no_delete BEFORE DELETE ON proposal_log
BEGIN SELECT RAISE(ABORT, 'proposal_log is append-only'); END;
CREATE TRIGGER proposal_no_replace BEFORE INSERT ON proposal_log
WHEN EXISTS (SELECT 1 FROM proposal_log WHERE seq = NEW.seq)
BEGIN SELECT RAISE(ABORT, 'proposal_log sequence already exists'); END;

CREATE TRIGGER evaluation_no_update BEFORE UPDATE ON evaluation_log
BEGIN SELECT RAISE(ABORT, 'evaluation_log is append-only'); END;
CREATE TRIGGER evaluation_no_delete BEFORE DELETE ON evaluation_log
BEGIN SELECT RAISE(ABORT, 'evaluation_log is append-only'); END;
CREATE TRIGGER evaluation_no_replace BEFORE INSERT ON evaluation_log
WHEN EXISTS (SELECT 1 FROM evaluation_log WHERE seq = NEW.seq)
BEGIN SELECT RAISE(ABORT, 'evaluation_log sequence already exists'); END;
