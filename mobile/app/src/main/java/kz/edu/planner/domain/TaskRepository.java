package kz.edu.planner.domain;

import java.util.List;

public interface TaskRepository {
    List<Task> all();
    Task get(long id);
    long create(Task task);
    boolean update(Task task);
    boolean delete(long id);
}
