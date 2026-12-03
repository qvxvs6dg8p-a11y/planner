package kz.edu.planner.data;

import android.content.ContentValues;
import android.content.Context;
import android.database.Cursor;
import android.database.sqlite.SQLiteDatabase;
import android.database.sqlite.SQLiteOpenHelper;

import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;

import kz.edu.planner.domain.Task;
import kz.edu.planner.domain.TaskRepository;

public final class SqliteTasks extends SQLiteOpenHelper implements TaskRepository {
    public SqliteTasks(Context context) { super(context, "planner.db", null, 1); }

    @Override public void onCreate(SQLiteDatabase db) {
        db.execSQL("CREATE TABLE task (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, "
                + "description TEXT NOT NULL, subject TEXT NOT NULL, due TEXT NOT NULL, "
                + "priority TEXT NOT NULL, status TEXT NOT NULL)");
        LocalDate today = LocalDate.now();
        List<Task> examples = List.of(
                new Task(0, "Сдать ER-диаграмму", "Проверить связи сущностей.", "Базы данных",
                        today.plusDays(1), Task.Priority.HIGH, Task.Status.ACTIVE),
                new Task(0, "Разобрать циклы", "Решить три задачи.", "Программирование",
                        today.minusDays(2), Task.Priority.MEDIUM, Task.Status.OPEN),
                new Task(0, "Решить интегралы", "Вариант 4.", "Математический анализ",
                        today.minusDays(3), Task.Priority.LOW, Task.Status.DONE));
        for (Task task : examples) db.insertOrThrow("task", null, values(task));
    }

    @Override public void onUpgrade(SQLiteDatabase db, int from, int to) {
        throw new IllegalStateException("Не описан переход базы с версии " + from + " на " + to);
    }

    @Override public List<Task> all() {
        List<Task> tasks = new ArrayList<>();
        try (Cursor rows = getReadableDatabase().query("task", null, null, null, null, null, "id")) {
            while (rows.moveToNext()) tasks.add(read(rows));
        }
        return tasks;
    }

    @Override public Task get(long id) {
        try (Cursor rows = getReadableDatabase().query("task", null, "id=?", key(id), null, null, null)) {
            return rows.moveToFirst() ? read(rows) : null;
        }
    }

    @Override public long create(Task task) { return getWritableDatabase().insertOrThrow("task", null, values(task)); }
    @Override public boolean update(Task task) {
        return getWritableDatabase().update("task", values(task), "id=?", key(task.id())) == 1;
    }
    @Override public boolean delete(long id) { return getWritableDatabase().delete("task", "id=?", key(id)) == 1; }

    private static String[] key(long id) { return new String[]{Long.toString(id)}; }

    private static ContentValues values(Task task) {
        ContentValues out = new ContentValues();
        out.put("title", task.title());
        out.put("description", task.description());
        out.put("subject", task.subject());
        out.put("due", task.due().toString());
        out.put("priority", task.priority().name());
        out.put("status", task.status().name());
        return out;
    }

    private static String text(Cursor row, String key) { return row.getString(row.getColumnIndexOrThrow(key)); }

    private static Task read(Cursor row) {
        return new Task(row.getLong(row.getColumnIndexOrThrow("id")), text(row, "title"),
                text(row, "description"), text(row, "subject"), LocalDate.parse(text(row, "due")),
                Task.Priority.valueOf(text(row, "priority")), Task.Status.valueOf(text(row, "status")));
    }
}
