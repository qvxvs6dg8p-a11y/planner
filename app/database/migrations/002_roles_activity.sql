-- SQLite. Safe to reapply to the corresponding earlier planner schema.

PRAGMA foreign_keys=ON;

BEGIN;

CREATE TABLE IF NOT EXISTS activity (
	id INTEGER NOT NULL, 
	student_id INTEGER, 
	at DATETIME NOT NULL, 
	operation VARCHAR NOT NULL, 
	status INTEGER NOT NULL, 
	total_delta INTEGER NOT NULL, 
	done_delta INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(student_id) REFERENCES student (id)
);

CREATE INDEX IF NOT EXISTS ix_activity_at ON activity (at);

CREATE INDEX IF NOT EXISTS ix_activity_student_id ON activity (student_id);

CREATE TABLE IF NOT EXISTS administrator (
	student_id INTEGER NOT NULL, 
	PRIMARY KEY (student_id), 
	FOREIGN KEY(student_id) REFERENCES student_account (student_id)
);

COMMIT;
