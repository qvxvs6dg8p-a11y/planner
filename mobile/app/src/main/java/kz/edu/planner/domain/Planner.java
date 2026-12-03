package kz.edu.planner.domain;

import java.time.LocalDate;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;

public final class Planner {
    public static final String[] SUBJECTS = {"Базы данных", "Программирование", "Математический анализ"};

    public enum Order {
        DUE("По сроку"), PRIORITY("По приоритету"), TITLE("По названию");

        private final String label;
        Order(String label) { this.label = label; }
        @Override public String toString() { return label; }
    }

    private final TaskRepository repository;

    public Planner(TaskRepository repository) { this.repository = repository; }

    public static Task validate(long id, String title, String description, String subject,
                                String due, Task.Priority priority, Task.Status status) {
        title = title.strip();
        description = description.strip();
        if (title.isEmpty() || title.length() > 160) {
            throw new IllegalArgumentException("Название должно содержать от 1 до 160 символов.");
        }
        if (description.length() > 3000) {
            throw new IllegalArgumentException("Описание должно содержать не более 3000 символов.");
        }
        if (!List.of(SUBJECTS).contains(subject)) {
            throw new IllegalArgumentException("Выберите дисциплину.");
        }
        LocalDate date;
        try {
            date = LocalDate.parse(due.strip());
        } catch (DateTimeParseException error) {
            throw new IllegalArgumentException("Введите существующую дату в формате ГГГГ-ММ-ДД.");
        }
        if (date.getYear() < 1 || date.getYear() > 9999) {
            throw new IllegalArgumentException("Год должен быть в диапазоне 1–9999.");
        }
        return new Task(id, title, description, subject, date, priority, status);
    }

    public List<Task> find(String query, Order order) {
        String needle = query.strip().toLowerCase(Locale.ROOT);
        Comparator<Task> compare = switch (order) {
            case DUE -> Comparator.comparing(Task::due);
            case PRIORITY -> Comparator.comparing(Task::priority).reversed().thenComparing(Task::due);
            case TITLE -> Comparator.comparing(Task::title, String.CASE_INSENSITIVE_ORDER);
        };
        List<Task> rows = new ArrayList<>();
        for (Task task : repository.all()) {
            if (task.title().toLowerCase(Locale.ROOT).contains(needle)) rows.add(task);
        }
        Collections.sort(rows, compare.thenComparingLong(Task::id));
        return rows;
    }

    public Task get(long id) { return repository.get(id); }
    public long create(Task task) { return repository.create(task); }
    public boolean update(Task task) { return repository.update(task); }
    public boolean delete(long id) { return repository.delete(id); }
}
