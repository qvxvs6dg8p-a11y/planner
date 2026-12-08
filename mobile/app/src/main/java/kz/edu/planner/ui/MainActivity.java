package kz.edu.planner.ui;

import android.app.Activity;
import android.app.AlertDialog;
import android.app.DatePickerDialog;
import android.content.Context;
import android.database.sqlite.SQLiteException;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Bundle;
import android.text.Editable;
import android.text.InputType;
import android.text.TextWatcher;
import android.view.Gravity;
import android.view.View;
import android.view.WindowInsets;
import android.view.inputmethod.InputMethodManager;
import android.window.OnBackInvokedDispatcher;
import android.widget.AdapterView;
import android.widget.ArrayAdapter;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.Spinner;
import android.widget.TextView;

import java.time.LocalDate;
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

import kz.edu.planner.R;
import kz.edu.planner.data.SqliteTasks;
import kz.edu.planner.domain.Planner;
import kz.edu.planner.domain.Task;

public final class MainActivity extends Activity {
    private static final int INK = 0xff17322b;
    private static final int MUTED = 0xff4f655f;
    private static final int GREEN = 0xff355887;
    private static final int PAPER = 0xfff5f8f3;
    private static final int PANEL = 0xffffffff;
    private static final int LINE = 0xffd2e2d8;
    private static final int RED = 0xffa23930;

    private enum Screen { HOME, LIST, DETAIL, ADD, EDIT }

    private SqliteTasks store;
    private Planner planner;
    private LinearLayout content;
    private Screen screen = Screen.HOME;
    private Screen addOrigin = Screen.HOME;
    private long currentId;
    private String search = "";
    private Planner.Order order = Planner.Order.DUE;

    @Override public void onCreate(Bundle saved) {
        super.onCreate(saved);
        store = new SqliteTasks(getApplicationContext());
        planner = new Planner(store);
        if (saved != null) {
            screen = Screen.valueOf(saved.getString("screen", Screen.HOME.name()));
            addOrigin = Screen.valueOf(saved.getString("addOrigin", Screen.HOME.name()));
            currentId = saved.getLong("task");
            search = saved.getString("search", "");
            order = Planner.Order.valueOf(saved.getString("order", Planner.Order.DUE.name()));
        }
        getOnBackInvokedDispatcher().registerOnBackInvokedCallback(
                OnBackInvokedDispatcher.PRIORITY_DEFAULT, this::back);
        navigate(screen);
    }

    @Override protected void onSaveInstanceState(Bundle out) {
        super.onSaveInstanceState(out);
        out.putString("screen", screen.name());
        out.putString("addOrigin", addOrigin.name());
        out.putLong("task", currentId);
        out.putString("search", search);
        out.putString("order", order.name());
    }

    @Override protected void onDestroy() {
        store.close();
        super.onDestroy();
    }

    private int dp(int value) { return Math.round(value * getResources().getDisplayMetrics().density); }

    private LinearLayout column() {
        LinearLayout layout = new LinearLayout(this);
        layout.setOrientation(LinearLayout.VERTICAL);
        return layout;
    }

    private GradientDrawable shape(int background, int outline) {
        GradientDrawable draw = new GradientDrawable();
        draw.setColor(background);
        draw.setCornerRadius(dp(16));
        draw.setStroke(dp(1), outline);
        return draw;
    }

    private TextView text(String value, int size, int color, boolean bold) {
        TextView label = new TextView(this);
        label.setText(value);
        label.setTextSize(size);
        label.setTextColor(color);
        if (bold) label.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        return label;
    }

    private void add(LinearLayout parent, View child, int margin) {
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(-1, -2);
        params.bottomMargin = dp(margin);
        parent.addView(child, params);
    }

    private Button action(LinearLayout parent, String label, boolean primary, Runnable run) {
        Button button = new Button(this);
        button.setAllCaps(false);
        button.setText(label);
        button.setTextColor(primary ? PANEL : GREEN);
        button.setMinHeight(dp(48));
        button.setBackground(shape(primary ? GREEN : PANEL, primary ? GREEN : LINE));
        button.setOnClickListener(view -> run.run());
        add(parent, button, 8);
        return button;
    }

    private void heading(String title, String subtitle) {
        add(content, text(title, 30, INK, true), 4);
        if (!subtitle.isEmpty()) add(content, text(subtitle, 15, MUTED, false), 16);
    }

    private void navigate(Screen next) {
        hideKeyboard();
        screen = next;
        ScrollView scroll = new ScrollView(this);
        scroll.setFillViewport(true);
        scroll.setBackgroundColor(PAPER);
        scroll.setOnApplyWindowInsetsListener((view, insets) -> {
            var bars = insets.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout());
            var keyboard = insets.getInsets(WindowInsets.Type.ime());
            view.setPadding(bars.left, bars.top, bars.right, Math.max(bars.bottom, keyboard.bottom));
            return insets;
        });
        content = column();
        content.setPadding(dp(20), dp(20), dp(20), dp(24));
        content.setFocusableInTouchMode(true);
        scroll.addView(content);
        setContentView(scroll);
        scroll.requestApplyInsets();
        try {
            switch (screen) {
                case HOME -> home();
                case LIST -> list();
                case DETAIL -> detail();
                case ADD -> form(null);
                case EDIT -> {
                    Task task = planner.get(currentId);
                    if (task == null) showMissing();
                    else form(task);
                }
            }
        } catch (SQLiteException error) {
            content.removeAllViews();
            heading("Хранилище недоступно", "Повторите загрузку, чтобы открыть план.");
            action(content, "Повторить", true, () -> navigate(screen));
        }
        content.requestFocus();
    }

    private void back() {
        switch (screen) {
            case HOME -> finish();
            case LIST -> navigate(Screen.HOME);
            case DETAIL -> navigate(Screen.LIST);
            case ADD -> navigate(addOrigin);
            case EDIT -> navigate(Screen.DETAIL);
        }
    }

    private void startAdd() {
        addOrigin = screen;
        navigate(Screen.ADD);
    }

    private void hideKeyboard() {
        View focus = getCurrentFocus();
        if (focus != null) {
            InputMethodManager keyboard = (InputMethodManager) getSystemService(Context.INPUT_METHOD_SERVICE);
            keyboard.hideSoftInputFromWindow(focus.getWindowToken(), 0);
        }
    }

    private void home() {
        heading("Учебный планировщик", "Мой учебный план");
        List<Task> tasks = planner.find("", Planner.Order.DUE);
        LocalDate today = LocalDate.now();
        long unfinished = tasks.stream().filter(t -> t.status() != Task.Status.DONE).count();
        long overdue = tasks.stream().filter(t -> t.overdue(today)).count();
        add(content, text("Открыто: " + unfinished + "    Просрочено: " + overdue, 18, GREEN, true), 16);
        action(content, "Все задачи", true, () -> navigate(Screen.LIST));
        action(content, "Добавить задачу", false, this::startAdd);
        add(content, text("Ближайшие сроки", 20, INK, true), 8);
        List<Task> upcoming = tasks.stream()
                .filter(t -> t.status() != Task.Status.DONE && !t.due().isBefore(today))
                .limit(3).collect(Collectors.toList());
        if (upcoming.isEmpty()) add(content, text("Предстоящих сроков нет.", 16, MUTED, false), 8);
        for (Task task : upcoming) taskCard(content, task);
        action(content, "Серверный аккаунт", false, () -> startActivity(
                new android.content.Intent(this, AccountActivity.class)));
    }

    private void list() {
        heading("Задачи", "Поиск и сортировка учебного плана");
        action(content, "На главную", false, () -> navigate(Screen.HOME));
        action(content, "Добавить задачу", true, this::startAdd);
        EditText searchBox = input(content, "Поиск по названию", search, R.id.search, true);
        Spinner sorter = dropdown(content, "Сортировка", Planner.Order.values(), order.ordinal());
        sorter.setId(R.id.sort_order);
        LinearLayout rows = column();
        add(content, rows, 0);
        refreshList(rows);

        searchBox.addTextChangedListener(new TextWatcher() {
            @Override public void beforeTextChanged(CharSequence text, int start, int count, int after) {}
            @Override public void onTextChanged(CharSequence value, int start, int before, int count) {
                search = value.toString();
                refreshList(rows);
            }
            @Override public void afterTextChanged(Editable value) {}
        });
        sorter.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener() {
            @Override public void onItemSelected(AdapterView<?> parent, View child, int position, long id) {
                order = Planner.Order.values()[position];
                refreshList(rows);
            }
            @Override public void onNothingSelected(AdapterView<?> parent) {}
        });
    }

    private void refreshList(LinearLayout rows) {
        rows.removeAllViews();
        try {
            List<Task> matches = planner.find(search, order);
            if (matches.isEmpty()) add(rows, text("Задачи не найдены.", 16, MUTED, false), 8);
            for (Task task : matches) taskCard(rows, task);
        } catch (SQLiteException error) {
            add(rows, text("Не удалось загрузить задачи.", 16, RED, true), 8);
            action(rows, "Повторить", false, () -> refreshList(rows));
        }
    }

    private void taskCard(LinearLayout parent, Task task) {
        LinearLayout card = column();
        card.setPadding(dp(15), dp(12), dp(15), dp(12));
        card.setBackground(shape(PANEL, LINE));
        card.setFocusable(true);
        card.setContentDescription("Задача " + task.title());
        card.setOnClickListener(view -> {
            currentId = task.id();
            navigate(Screen.DETAIL);
        });
        add(card, text(task.title(), 18, INK, true), 4);
        add(card, text(task.subject() + " · " + task.due(), 14, MUTED, false), 4);
        String status = task.overdue(LocalDate.now()) ? "Просрочена" : task.status().toString();
        add(card, text(status + " · " + task.priority(), 14, GREEN, true), 0);
        add(parent, card, 10);
    }

    private void detail() {
        Task task = planner.get(currentId);
        if (task == null) {
            showMissing();
            return;
        }
        heading("Карточка задачи", task.subject());
        add(content, text(task.title(), 24, INK, true), 10);
        add(content, text("Срок: " + task.due() + "\nПриоритет: " + task.priority()
                + "\nСтатус: " + task.status(), 16, MUTED, false), 16);
        if (!task.description().isEmpty()) add(content, text(task.description(), 17, INK, false), 14);
        action(content, "Редактировать", true, () -> navigate(Screen.EDIT));
        if (task.status() != Task.Status.DONE) {
            action(content, "Отметить выполнение", false, () -> {
                try {
                    if (planner.update(task.withStatus(Task.Status.DONE))) navigate(Screen.DETAIL);
                    else showMissing();
                } catch (SQLiteException error) {
                    showStorageError();
                }
            });
        }
        action(content, "Удалить задачу", false, () -> new AlertDialog.Builder(this)
                .setTitle("Удалить задачу?")
                .setMessage(task.title())
                .setNegativeButton("Отмена", null)
                .setPositiveButton("Удалить", (dialog, choice) -> {
                    try {
                        if (planner.delete(currentId)) navigate(Screen.LIST);
                        else showMissing();
                    } catch (SQLiteException error) {
                        showStorageError();
                    }
                }).show());
        action(content, "К списку", false, () -> navigate(Screen.LIST));
    }

    private void showStorageError() {
        new AlertDialog.Builder(this)
                .setMessage("Не удалось сохранить изменение. Повторите попытку.")
                .setPositiveButton("Понятно", null).show();
    }

    private void showMissing() {
        content.removeAllViews();
        heading("Задача не найдена", "Откройте список задач заново.");
        action(content, "К списку", false, () -> navigate(Screen.LIST));
    }

    private EditText input(LinearLayout parent, String label, String value, int id, boolean single) {
        add(parent, text(label, 14, MUTED, true), 3);
        EditText field = new EditText(this);
        field.setId(id);
        field.setHint(label);
        field.setSingleLine(single);
        field.setInputType(single ? InputType.TYPE_CLASS_TEXT
                : InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_MULTI_LINE);
        if (!single) {
            field.setMinLines(3);
            field.setMaxLines(5);
            field.setGravity(Gravity.TOP | Gravity.START);
        }
        field.setText(value);
        field.setTextColor(INK);
        field.setPadding(dp(12), dp(10), dp(12), dp(10));
        field.setMinHeight(dp(48));
        field.setBackground(shape(PANEL, LINE));
        add(parent, field, 10);
        return field;
    }

    private <T> Spinner dropdown(LinearLayout parent, String label, T[] options, int index) {
        add(parent, text(label, 14, MUTED, true), 3);
        Spinner spinner = new Spinner(this);
        spinner.setContentDescription(label);
        ArrayAdapter<T> adapter = new ArrayAdapter<>(this, android.R.layout.simple_spinner_item, options);
        adapter.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);
        spinner.setAdapter(adapter);
        spinner.setSelection(index);
        spinner.setMinimumHeight(dp(48));
        add(parent, spinner, 10);
        return spinner;
    }

    private void form(Task existing) {
        boolean editing = existing != null;
        heading(editing ? "Редактирование" : "Новая задача", "Укажите название, дисциплину и срок");
        EditText title = input(content, "Название", editing ? existing.title() : "", R.id.title_input, true);
        EditText description = input(content, "Описание", editing ? existing.description() : "", R.id.description_input, false);
        int subjectIndex = editing ? Arrays.asList(Planner.SUBJECTS).indexOf(existing.subject()) : 0;
        Spinner subject = dropdown(content, "Дисциплина", Planner.SUBJECTS, Math.max(0, subjectIndex));
        LocalDate defaultDate = editing ? existing.due() : LocalDate.now().plusDays(1);
        EditText due = input(content, "Срок (ГГГГ-ММ-ДД)", defaultDate.toString(), R.id.due_input, true);
        action(content, "Выбрать дату", false, () -> new DatePickerDialog(this, (picker, y, m, d) ->
                due.setText(LocalDate.of(y, m + 1, d).toString()),
                defaultDate.getYear(), defaultDate.getMonthValue() - 1, defaultDate.getDayOfMonth()).show());
        Spinner priority = dropdown(content, "Приоритет", Task.Priority.values(),
                editing ? existing.priority().ordinal() : Task.Priority.MEDIUM.ordinal());
        Spinner status = dropdown(content, "Статус", Task.Status.values(), editing ? existing.status().ordinal() : 0);
        TextView error = text("", 15, RED, true);
        error.setId(R.id.form_message);
        error.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
        add(content, error, 6);
        action(content, "Сохранить", true, () -> {
            try {
                Task task = Planner.validate(editing ? existing.id() : 0,
                        title.getText().toString(), description.getText().toString(),
                        (String) subject.getSelectedItem(), due.getText().toString(),
                        (Task.Priority) priority.getSelectedItem(), (Task.Status) status.getSelectedItem());
                if (editing && !planner.update(task)) {
                    showMissing();
                    return;
                }
                if (!editing) currentId = planner.create(task);
                navigate(Screen.DETAIL);
            } catch (IllegalArgumentException invalid) {
                error.setText(invalid.getMessage());
            } catch (SQLiteException failure) {
                error.setText("Не удалось сохранить задачу. Повторите попытку.");
            }
        });
        action(content, "Отмена", false, this::back);
    }
}
