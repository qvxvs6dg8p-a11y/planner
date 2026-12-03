package kz.edu.planner.domain;

import org.junit.Test;

import java.time.LocalDate;
import java.util.List;

import static org.junit.Assert.*;

public class PlannerTest {
    private static final LocalDate TODAY = LocalDate.of(2026, 12, 3);

    private Task task(long id, String title, LocalDate date, Task.Priority priority, Task.Status status) {
        return new Task(id, title, "", "Базы данных", date, priority, status);
    }

    private Task validate(String title, String description, String subject, String due) {
        return Planner.validate(0, title, description, subject, due, Task.Priority.MEDIUM, Task.Status.OPEN);
    }

    @Test public void correctInputIsTrimmed() {
        Task task = validate("  Отчёт  ", "  Пример  ", "Базы данных", "2026-12-04");
        assertEquals("Отчёт", task.title());
        assertEquals("Пример", task.description());
        assertEquals(TODAY.plusDays(1), task.due());
    }

    @Test public void blankTitle() {
        assertThrows(IllegalArgumentException.class, () -> validate("   ", "", "Базы данных", "2026-12-04"));
    }

    @Test public void tooLongTitle() {
        assertThrows(IllegalArgumentException.class, () -> validate("a".repeat(161), "", "Базы данных", "2026-12-04"));
    }

    @Test public void tooLongDescription() {
        assertThrows(IllegalArgumentException.class, () -> validate("Отчёт", "a".repeat(3001), "Базы данных", "2026-12-04"));
    }

    @Test public void unknownSubject() {
        assertThrows(IllegalArgumentException.class, () -> validate("Отчёт", "", "Нет", "2026-12-04"));
    }

    @Test public void invalidDateAndYear() {
        for (String invalid : List.of("03.12.2026", "2026-02-30", "0000-10-01", "+10000-12-01")) {
            assertThrows(IllegalArgumentException.class, () -> validate("Отчёт", "", "Базы данных", invalid));
        }
    }

    @Test public void overdueExcludesTodayAndCompleted() {
        assertTrue(task(1, "А", TODAY.minusDays(1), Task.Priority.HIGH, Task.Status.OPEN).overdue(TODAY));
        assertFalse(task(1, "А", TODAY, Task.Priority.HIGH, Task.Status.ACTIVE).overdue(TODAY));
        assertFalse(task(1, "А", TODAY.minusDays(1), Task.Priority.HIGH, Task.Status.DONE).overdue(TODAY));
    }

    @Test public void cyrillicSearchAndSorting() {
        Task first = task(1, "Алгебра", TODAY.plusDays(2), Task.Priority.HIGH, Task.Status.OPEN);
        Task second = task(2, "Циклы", TODAY.plusDays(1), Task.Priority.LOW, Task.Status.OPEN);
        Task third = task(3, "Экзамен", TODAY, Task.Priority.HIGH, Task.Status.OPEN);
        Planner planner = new Planner(new TaskRepository() {
            @Override public List<Task> all() { return List.of(first, second, third); }
            @Override public Task get(long id) { throw new UnsupportedOperationException(); }
            @Override public long create(Task task) { throw new UnsupportedOperationException(); }
            @Override public boolean update(Task task) { throw new UnsupportedOperationException(); }
            @Override public boolean delete(long id) { throw new UnsupportedOperationException(); }
        });
        assertEquals(List.of(second), planner.find("  ЦИКЛЫ ", Planner.Order.DUE));
        assertEquals(List.of(third, second, first), planner.find("", Planner.Order.DUE));
        assertEquals(List.of(third, first, second), planner.find("", Planner.Order.PRIORITY));
        assertEquals(List.of(first, second, third), planner.find("", Planner.Order.TITLE));
    }
}
