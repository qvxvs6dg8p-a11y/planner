package kz.edu.planner.ui;

import android.app.Activity;
import android.app.AlertDialog;
import android.os.Bundle;
import android.text.InputType;
import android.widget.*;
import android.view.View;
import org.json.*;
import java.time.LocalDate;
import java.util.*;
import java.util.concurrent.*;
import kz.edu.planner.data.PlannerApi;

public final class AccountActivity extends Activity {
    private final PlannerApi api=new PlannerApi();
    private final ExecutorService worker=Executors.newSingleThreadExecutor();
    private final Map<String,Integer> subjects=new LinkedHashMap<>();
    private final List<JSONObject> tasks=new ArrayList<>();
    private LinearLayout root;
    private String search="", filter="Все", sort="По сроку";
    private static final String[] STATES={"К выполнению","В работе","Выполнена"};
    private static final String[] LEVELS={"Низкий","Средний","Высокий"};
    @Override public void onCreate(Bundle state){super.onCreate(state);login();}
    @Override public void onDestroy(){worker.shutdownNow();super.onDestroy();}
    void page(String title){
        ScrollView scroll=new ScrollView(this);root=new LinearLayout(this);root.setOrientation(1);
        root.setPadding(32,64,32,48);scroll.addView(root);setContentView(scroll);
        TextView heading=label(title);heading.setTextSize(24);
    }
    TextView label(String s){TextView v=new TextView(this);v.setText(s);root.addView(v);return v;}
    EditText field(String title,String value){label(title);EditText e=new EditText(this);e.setSingleLine();e.setText(value);root.addView(e);return e;}
    void button(String title,Runnable action){Button b=new Button(this);b.setAllCaps(false);b.setText(title);root.addView(b);b.setOnClickListener(v->action.run());}
    Spinner select(String title,String[] options,String value){label(title);Spinner s=new Spinner(this);s.setAdapter(new ArrayAdapter<>(this,android.R.layout.simple_spinner_dropdown_item,options));s.setSelection(Math.max(0,Arrays.asList(options).indexOf(value)));root.addView(s);return s;}
    interface Work {void run() throws Exception;}
    void execute(Work work,Runnable next,Runnable back){
        page("Загрузка…");
        worker.execute(()->{try{work.run();runOnUiThread(()->{if(!isDestroyed())next.run();});}
            catch(Exception error){runOnUiThread(()->{if(isDestroyed())return;page("Операция не выполнена");label(error.getMessage());button("Вернуться",api.student()==0?this::login:back);});}});
    }
    void login(){page("Серверный аккаунт");EditText u=field("Логин",""),p=field("Пароль","");
        p.setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_PASSWORD);p.setSaveEnabled(false);
        button("Войти",()->{String name=u.getText().toString(),pw=p.getText().toString();execute(()->api.login(name,pw),this::refresh,this::login);});
        button("Регистрация",this::register);
    }
    void register(){page("Регистрация");EditText n=field("Имя",""),u=field("Логин",""),p=field("Пароль (12–128 символов)","");
        p.setInputType(129);p.setSaveEnabled(false);
        button("Создать аккаунт",()->{String name=n.getText().toString(),user=u.getText().toString(),pw=p.getText().toString();
            execute(()->api.request("POST","/auth/register",new JSONObject().put("name",name).put("username",user).put("password",pw)),this::login,this::register);});
        button("Назад",this::login);
    }
    void refresh(){execute(()->{
        JSONArray dirs=new JSONArray(api.request("GET","/subjects",null)),rows=new JSONArray(api.request("GET","/tasks",null));
        subjects.clear();tasks.clear();
        for(int i=0;i<dirs.length();i++){JSONObject d=dirs.getJSONObject(i);subjects.put(d.getString("name"),d.getInt("id"));}
        for(int i=0;i<rows.length();i++)tasks.add(rows.getJSONObject(i));
    },this::list,this::refresh);}
    void list(){page("Задачи аккаунта");EditText q=field("Поиск",search);
        Spinner f=select("Статус",new String[]{"Все",STATES[0],STATES[1],STATES[2]},filter);
        Spinner s=select("Порядок",new String[]{"По сроку","По названию"},sort);
        button("Применить",()->{search=q.getText().toString();filter=f.getSelectedItem().toString();sort=s.getSelectedItem().toString();list();});
        button("Добавить задачу",()->form(null));button("Обновить",this::refresh);
        int hits=0;tasks.sort(Comparator.comparing(t->t.optString(sort.equals("По сроку")?"due_date":"title")));
        for(JSONObject t:tasks){
            if(!t.optString("title").toLowerCase(Locale.ROOT).contains(search.toLowerCase(Locale.ROOT)) || !(filter.equals("Все")||filter.equals(t.optString("status"))))continue;
            hits++;button(t.optString("title")+" · "+t.optString("due_date")+" · "+t.optString("status"),()->form(t));
        }
        if(hits==0)label("Задач не найдено.");
        button("Выйти",()->{api.logout();tasks.clear();subjects.clear();login();});
    }
    void form(JSONObject task){boolean edit=task!=null;JSONObject old=edit?task:new JSONObject();page(edit?"Карточка задачи":"Новая задача");
        if(subjects.isEmpty()){label("Добавьте дисциплину на сайте.");button("Назад",this::list);return;}
        EditText title=field("Название",old.optString("title")),desc=field("Описание",old.optString("description")),due=field("Срок ГГГГ-ММ-ДД",old.optString("due_date",LocalDate.now().toString()));
        String subject=subjects.entrySet().stream().filter(e->e.getValue()==old.optInt("subject_id")).map(Map.Entry::getKey).findFirst().orElse("");
        Spinner discipline=select("Дисциплина",subjects.keySet().toArray(new String[0]),subject),status=select("Статус",STATES,old.optString("status")),priority=select("Приоритет",LEVELS,old.optString("priority",LEVELS[1]));
        button("Сохранить",()->{try{
            String name=title.getText().toString().strip(),description=desc.getText().toString(),date=due.getText().toString();
            if(name.isEmpty()||name.length()>160){title.setError("Нужно от 1 до 160 символов");return;}
            if(description.length()>3000){desc.setError("Максимум 3000 символов");return;}
            LocalDate.parse(date);
            JSONObject data=new JSONObject().put("title",name).put("description",description).put("due_date",date).put("status",status.getSelectedItem()).put("priority",priority.getSelectedItem()).put("student_id",api.student()).put("subject_id",subjects.get(discipline.getSelectedItem()));
            execute(()->api.request(edit?"PATCH":"POST",edit?"/tasks/"+old.optInt("id"):"/tasks",data),()->{Toast.makeText(this,"Сохранено",Toast.LENGTH_SHORT).show();refresh();},this::refresh);
        }catch(java.time.DateTimeException e){due.setError("Введите существующую дату");}catch(JSONException e){label("Ошибка данных");}});
        if(edit)button("Удалить",()->new AlertDialog.Builder(this).setMessage("Удалить задачу?").setNegativeButton("Отмена",null).setPositiveButton("Удалить",(d,w)->execute(()->api.request("DELETE","/tasks/"+old.optInt("id"),null),this::refresh,this::refresh)).show());
        button("Назад",this::list);
    }
}

