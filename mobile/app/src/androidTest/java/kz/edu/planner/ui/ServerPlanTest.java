package kz.edu.planner.ui;

import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;
import org.json.JSONArray;
import org.json.JSONObject;
import org.junit.Test;
import org.junit.runner.RunWith;
import java.io.IOException;
import java.time.LocalDate;
import java.util.UUID;
import kz.edu.planner.data.PlannerApi;
import static org.junit.Assert.*;
import static org.junit.Assume.assumeTrue;

@RunWith(AndroidJUnit4.class)
public final class ServerPlanTest {
    @Test public void accountCrudPersistsAndLogoutDeniesAccess() throws Exception {
        assumeTrue("Requires disposable backend via adb reverse",
                "true".equals(InstrumentationRegistry.getArguments().getString("serverTest")));
        PlannerApi api = new PlannerApi();
        String username = "android-test-" + UUID.randomUUID();
        String password = UUID.randomUUID().toString();
        api.request("POST", "/auth/register", new JSONObject()
                .put("username", username).put("password", password).put("name", "Android QA"));
        api.login(username, password);
        int subject = new JSONArray(api.request("GET", "/subjects", null)).getJSONObject(0).getInt("id");
        JSONObject fields = new JSONObject().put("title", "QA").put("subject_id", subject)
                .put("student_id", api.student()).put("due_date", LocalDate.now().toString());
        int id = new JSONObject(api.request("POST", "/tasks", fields)).getInt("id");
        String path = "/tasks/" + id;
        api.request("PATCH", path, new JSONObject().put("status", "Выполнена"));
        api.logout();
        try { api.request("GET", path, null); fail("Authenticated session required"); }
        catch (IOException expected) { assertEquals(0, api.student()); }
        api.login(username, password);
        assertEquals("Выполнена", new JSONObject(api.request("GET", path, null)).getString("status"));
        api.request("DELETE", path, null);
        assertEquals(0, new JSONArray(api.request("GET", "/tasks", null)).length());
    }
}
