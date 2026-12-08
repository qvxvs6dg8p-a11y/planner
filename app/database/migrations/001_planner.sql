-- SQLite. Safe to reapply to the corresponding earlier planner schema.

PRAGMA foreign_keys=ON;

BEGIN;

CREATE TABLE IF NOT EXISTS student (
	id INTEGER NOT NULL, 
	name VARCHAR NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS subject (
	id INTEGER NOT NULL, 
	name VARCHAR NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS student_account (
	student_id INTEGER NOT NULL, 
	username VARCHAR NOT NULL, 
	password_salt VARCHAR NOT NULL, 
	password_hash VARCHAR NOT NULL, 
	PRIMARY KEY (student_id), 
	FOREIGN KEY(student_id) REFERENCES student (id), 
	UNIQUE (username)
);

CREATE TABLE IF NOT EXISTS task (
	id INTEGER NOT NULL, 
	title VARCHAR NOT NULL, 
	description VARCHAR NOT NULL, 
	student_id INTEGER NOT NULL, 
	subject_id INTEGER NOT NULL, 
	due_date DATE NOT NULL, 
	priority VARCHAR(6) NOT NULL, 
	status VARCHAR(6) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(student_id) REFERENCES student (id), 
	FOREIGN KEY(subject_id) REFERENCES subject (id)
);

CREATE INDEX IF NOT EXISTS ix_task_due_date ON task (due_date);

CREATE INDEX IF NOT EXISTS ix_task_student_id ON task (student_id);

CREATE INDEX IF NOT EXISTS ix_task_subject_id ON task (subject_id);

COMMIT;
