package kz.edu.planner.data;

import org.json.JSONObject;
import org.json.JSONArray;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.io.IOException;

public final class PlannerApi {
    private String token;
    private int student;
    public int student() { return student; }
    public void logout() { token = null; student = 0; }

    public void login(String login, String password) throws Exception {
        JSONObject result = new JSONObject(request("POST", "/auth/login",
                new JSONObject().put("username", login).put("password", password)));
        token = result.getString("access_token");
        student = result.getJSONObject("student").getInt("id");
    }

    public String request(String method, String path, JSONObject body) throws Exception {
        HttpURLConnection conn = (HttpURLConnection)new URL("http://127.0.0.1:8000"+path).openConnection();
        try {
            conn.setConnectTimeout(5000); conn.setReadTimeout(8000);
            conn.setInstanceFollowRedirects(false);
            conn.setRequestMethod(method);
            if (token != null) conn.setRequestProperty("Authorization","Bearer "+token);
            if (body != null) {
                conn.setDoOutput(true);
                conn.setRequestProperty("Content-Type","application/json");
                try(var out=conn.getOutputStream()){out.write(body.toString().getBytes(StandardCharsets.UTF_8));}
            }
            int code=conn.getResponseCode();
            if(code==401){logout(); throw new IOException("Проверьте логин и пароль или войдите снова.");}
            if(code>=400) throw new IOException("Операция отклонена сервером ("+code+"). Проверьте введённые данные.");
            if(code==204)return "";
            try(var in=conn.getInputStream()){return new String(in.readAllBytes(),StandardCharsets.UTF_8);}
        } catch(java.net.ConnectException | java.net.SocketTimeoutException e){
            throw new IOException("Сервер недоступен. Проверьте подключение и повторите.");
        } finally {conn.disconnect();}
    }
}

