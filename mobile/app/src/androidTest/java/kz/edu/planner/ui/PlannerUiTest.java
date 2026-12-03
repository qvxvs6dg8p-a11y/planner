package kz.edu.planner.ui;

import android.content.Context;

import androidx.test.core.app.ActivityScenario;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;

import org.junit.After;
import org.junit.Before;
import org.junit.Test;
import org.junit.runner.RunWith;

import kz.edu.planner.R;
import kz.edu.planner.data.SqliteTasks;
import kz.edu.planner.domain.Planner;

import static androidx.test.espresso.Espresso.onData;
import static androidx.test.espresso.Espresso.onView;
import static androidx.test.espresso.action.ViewActions.*;
import static androidx.test.espresso.assertion.ViewAssertions.matches;
import static androidx.test.espresso.matcher.ViewMatchers.*;
import static org.hamcrest.CoreMatchers.is;

@RunWith(AndroidJUnit4.class)
public class PlannerUiTest {
    private Context context;
    private ActivityScenario<MainActivity> activity;

    @Before public void launch() {
        context = InstrumentationRegistry.getInstrumentation().getTargetContext();
        context.deleteDatabase("planner.db");
        activity = ActivityScenario.launch(MainActivity.class);
    }

    @After public void close() {
        activity.close();
    }

    private void tap(String label) {
        onView(withText(label)).perform(scrollTo(), click());
    }

    private void read(String label) {
        onView(withText(label)).check(matches(isDisplayed()));
    }

    private void write(int id, String value) {
        onView(withId(id)).perform(scrollTo(), replaceText(value), closeSoftKeyboard());
    }

    private void error(String message) {
        onView(withId(R.id.form_message)).perform(scrollTo()).check(matches(withText(message)));
    }

    private void openNew() { tap("Добавить задачу"); }

    private void create(String name) {
        openNew();
        write(R.id.title_input, name);
        tap("Сохранить");
        read("Карточка задачи");
        read(name);
    }

    @Test public void opensDashboardAndTaskList() {
        read("Учебный планировщик");
        read("Ближайшие сроки");
        tap("Все задачи");
        read("Задачи");
    }

    @Test public void createsEditsAndCompletes() {
        create("Мой отчёт");
        tap("Редактировать");
        write(R.id.title_input, "Уточнённый отчёт");
        tap("Сохранить");
        read("Уточнённый отчёт");
        tap("Отметить выполнение");
        onView(withText(org.hamcrest.CoreMatchers.containsString("Статус: Выполнена"))).check(matches(isDisplayed()));
    }

    @Test public void searchAndPrioritySorting() {
        tap("Все задачи");
        write(R.id.search, "ЦИКЛЫ");
        onView(withContentDescription("Задача Разобрать циклы")).check(matches(isDisplayed()));
        onView(withId(R.id.sort_order)).perform(scrollTo(), click());
        onData(is(Planner.Order.PRIORITY)).perform(click());
        read("По приоритету");
    }

    @Test public void deletionCanBeCancelledThenConfirmed() {
        create("Временная задача");
        tap("Удалить задачу");
        onView(withText("Отмена")).perform(click());
        read("Временная задача");
        tap("Удалить задачу");
        onView(withText("Удалить")).perform(click());
        read("Задачи");
        write(R.id.search, "Временная задача");
        read("Задачи не найдены.");
    }

    @Test public void databaseSurvivesRelaunch() {
        create("Задача после перезапуска");
        activity.close();
        activity = ActivityScenario.launch(MainActivity.class);
        tap("Все задачи");
        write(R.id.search, "после перезапуска");
        onView(withContentDescription("Задача Задача после перезапуска")).check(matches(isDisplayed()));
    }

    @Test public void blankTitleRejected() {
        openNew();
        write(R.id.title_input, "   ");
        tap("Сохранить");
        error("Название должно содержать от 1 до 160 символов.");
    }

    @Test public void longTitleRejected() {
        openNew();
        write(R.id.title_input, "a".repeat(161));
        tap("Сохранить");
        error("Название должно содержать от 1 до 160 символов.");
    }

    @Test public void longDescriptionRejected() {
        openNew();
        write(R.id.title_input, "Отчёт");
        write(R.id.description_input, "a".repeat(3001));
        tap("Сохранить");
        error("Описание должно содержать не более 3000 символов.");
    }

    @Test public void invalidDateRejected() {
        openNew();
        write(R.id.title_input, "Отчёт");
        write(R.id.due_input, "2026-02-30");
        tap("Сохранить");
        error("Введите существующую дату в формате ГГГГ-ММ-ДД.");
    }

    @Test public void missingTaskGivesRecoveryPath() {
        create("Будет удалена");
        try (SqliteTasks store = new SqliteTasks(context)) {
            long id = store.all().stream().filter(t -> t.title().equals("Будет удалена")).findFirst().orElseThrow().id();
            store.delete(id);
        }
        tap("Редактировать");
        read("Задача не найдена");
        tap("К списку");
        read("Задачи");
    }

    @Test public void cancelReturnsToOpeningScreen() {
        openNew();
        write(R.id.title_input, "Несохранённый черновик");
        tap("Отмена");
        read("Учебный планировщик");
        tap("Все задачи");
        openNew();
        tap("Отмена");
        read("Задачи");
        write(R.id.search, "Несохранённый черновик");
        read("Задачи не найдены.");
    }
}
