package kz.edu.planner.domain;

import java.time.LocalDate;

public record Task(long id, String title, String description, String subject,
                   LocalDate due, Priority priority, Status status) {
    public enum Priority {
        LOW("Низкий"), MEDIUM("Средний"), HIGH("Высокий");

        private final String label;
        Priority(String label) { this.label = label; }
        @Override public String toString() { return label; }
    }

    public enum Status {
        OPEN("К выполнению"), ACTIVE("В работе"), DONE("Выполнена");

        private final String label;
        Status(String label) { this.label = label; }
        @Override public String toString() { return label; }
    }

    public boolean overdue(LocalDate today) {
        return status != Status.DONE && due.isBefore(today);
    }

    public Task withStatus(Status next) {
        return new Task(id, title, description, subject, due, priority, next);
    }
}
