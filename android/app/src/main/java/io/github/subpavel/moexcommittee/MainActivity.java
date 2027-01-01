package io.github.subpavel.moexcommittee;

import android.Manifest;
import android.app.*;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.net.http.SslError;
import android.os.*;
import android.text.InputType;
import android.view.View;
import android.view.WindowManager;
import android.webkit.*;
import android.widget.*;
import com.chaquo.python.Python;
import com.chaquo.python.PyObject;
import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.json.JSONObject;

/** Native shell around the shared UI and embedded Python server, not a remote browser. */
public final class MainActivity extends Activity {
    private static final ExecutorService WORKER = Executors.newSingleThreadExecutor();
    private WebView web;
    private TextView status;
    private Button modelSettings, notifications;
    private boolean notificationsOn, destroyed;
    private final Handler timer = new Handler(Looper.getMainLooper());
    private static final String CHANNEL = "committee_results";
    private static final int NOTIFICATION_PERMISSION = 17;
    private volatile OriginPolicy origin;
    private String secret;
    private final String prefs = "local_model_settings";

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        LinearLayout layout = new LinearLayout(this);
        layout.setOrientation(LinearLayout.VERTICAL);
        layout.setBackgroundColor(Color.rgb(13, 21, 33));
        layout.setOnApplyWindowInsetsListener((view, insets) -> {
            view.setPadding(insets.getSystemWindowInsetLeft(), insets.getSystemWindowInsetTop(),
                    insets.getSystemWindowInsetRight(), insets.getSystemWindowInsetBottom());
            return insets;
        });
        LinearLayout actions = new LinearLayout(this);
        modelSettings = new Button(this);
        modelSettings.setText("Модель");
        modelSettings.setEnabled(false);
        modelSettings.setOnClickListener(v -> settings());
        Button reload = new Button(this);
        reload.setText("Обновить");
        reload.setOnClickListener(v -> { if (origin != null && web != null) web.loadUrl(origin.root()); });
        notifications = new Button(this);
        notifications.setText("Уведомления");
        notifications.setEnabled(false);
        notifications.setOnClickListener(v -> toggleNotifications());
        actions.addView(modelSettings, new LinearLayout.LayoutParams(0, -2, 1));
        actions.addView(notifications, new LinearLayout.LayoutParams(0, -2, 1));
        actions.addView(reload, new LinearLayout.LayoutParams(0, -2, 1));
        status = new TextView(this);
        status.setTextColor(Color.rgb(207, 220, 236));
        status.setPadding(16, 8, 16, 8);
        status.setText("Запуск локального комитета…");
        layout.addView(actions);
        layout.addView(status);
        web = new WebView(this);
        layout.addView(web, new LinearLayout.LayoutParams(-1, 0, 1));
        setContentView(layout);
        startEmbedded();
    }
    private static String freshSecret() {
        byte[] bytes = new byte[32];
        new SecureRandom().nextBytes(bytes);
        StringBuilder text = new StringBuilder(64);
        for (byte b : bytes) text.append(String.format(java.util.Locale.ROOT, "%02x", b & 255));
        return text.toString();
    }
    private static PyObject embedded() { return Python.getInstance().getModule("embedded"); }
    private void startEmbedded() {
        secret = freshSecret();
        final String dataDir = new java.io.File(getFilesDir(), "committee").getAbsolutePath();
        WORKER.execute(() -> {
            try {
                int bound = embedded().callAttr("start", dataDir, secret).toInt();
                runOnUiThread(() -> {
                    if (destroyed) return;
                    origin = OriginPolicy.parse("http://127.0.0.1:" + bound);
                    setupWeb();
                    CookieManager.getInstance().setCookie(origin.root(),
                            "committee_session=" + secret + "; Path=/; HttpOnly; SameSite=Lax",
                            ok -> {
                                if (destroyed) return;
                                if (!Boolean.TRUE.equals(ok)) {
                                    status.setText("Не удалось создать защищённую локальную сессию.");
                                    return;
                                }
                                modelSettings.setEnabled(true);
                                notifications.setEnabled(true);
                                web.loadUrl(origin.root());
                            });
                    status.setText("Встроенный сервер · без сделок. Модель можно настроить отдельно.");
                });
            } catch (Exception ignored) {
                runOnUiThread(() -> { if (!destroyed) status.setText("Не удалось запустить встроенный сервер. Перезапусти приложение."); });
            }
        });
    }
    private WebResourceResponse blocked() {
        return new WebResourceResponse("text/plain", "UTF-8", 403, "Forbidden",
                java.util.Collections.emptyMap(),
                new ByteArrayInputStream("External content blocked".getBytes(StandardCharsets.UTF_8)));
    }
    private void setupWeb() {
        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setAllowFileAccessFromFileURLs(false);
        settings.setAllowUniversalAccessFromFileURLs(false);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        settings.setJavaScriptCanOpenWindowsAutomatically(false);
        settings.setSupportMultipleWindows(false);
        settings.setDomStorageEnabled(false);
        settings.setSaveFormData(false);
        settings.setGeolocationEnabled(false);
        settings.setCacheMode(WebSettings.LOAD_NO_CACHE);
        web.setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_NO_EXCLUDE_DESCENDANTS);
        CookieManager cookies = CookieManager.getInstance();
        cookies.setAcceptCookie(true);
        cookies.setAcceptThirdPartyCookies(web, false);
        ServiceWorkerController workers = ServiceWorkerController.getInstance();
        workers.getServiceWorkerWebSettings().setAllowFileAccess(false);
        workers.getServiceWorkerWebSettings().setAllowContentAccess(false);
        workers.setServiceWorkerClient(new ServiceWorkerClient() {
            @Override public WebResourceResponse shouldInterceptRequest(WebResourceRequest request) {
                return origin != null && origin.allows(request.getUrl().toString()) ? null : blocked();
            }
        });
        web.setWebChromeClient(new WebChromeClient()); // No JavaScript bridge or new windows.
        web.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                boolean deny = origin == null || !origin.allows(request.getUrl().toString());
                if (deny && request.isForMainFrame())
                    status.setText("Внешние ссылки в приложении заблокированы; источники доступны в обычном браузере.");
                return deny;
            }
            @Override public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
                return origin != null && origin.allows(request.getUrl().toString()) ? null : blocked();
            }
            @Override public void onReceivedSslError(WebView view, SslErrorHandler handler, SslError error) { handler.cancel(); }
            @Override public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError error) {
                if (request.isForMainFrame()) status.setText("Локальная страница недоступна. Нажми «Обновить».");
            }
        });
    }
    private void toggleNotifications() {
        if (notificationsOn) {
            notificationsOn = false;
            timer.removeCallbacks(poll);
            notifications.setText("Уведомления");
            WORKER.execute(() -> embedded().callAttr("set_notifications", false));
            return;
        }
        if (Build.VERSION.SDK_INT >= 33 &&
                checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, NOTIFICATION_PERMISSION);
        } else enableNotifications();
    }
    @Override public void onRequestPermissionsResult(int code, String[] permissions, int[] results) {
        super.onRequestPermissionsResult(code, permissions, results);
        if (code == NOTIFICATION_PERMISSION && results.length > 0 &&
                results[0] == PackageManager.PERMISSION_GRANTED) enableNotifications();
    }
    private void enableNotifications() {
        NotificationManager manager = getSystemService(NotificationManager.class);
        if (!manager.areNotificationsEnabled()) {
            status.setText("Системные уведомления запрещены в настройках Android.");
            return;
        }
        manager.createNotificationChannel(new NotificationChannel(CHANNEL, "Результаты комитета", NotificationManager.IMPORTANCE_DEFAULT));
        notificationsOn = true;
        notifications.setText("Увед. вкл.");
        WORKER.execute(() -> {
            try {
                embedded().callAttr("set_notifications", true);
                runOnUiThread(() -> { if (!destroyed && notificationsOn) timer.post(poll); });
            } catch (Exception ignored) {
                runOnUiThread(() -> { if (!destroyed) { notificationsOn = false; notifications.setText("Уведомления"); } });
            }
        });
    }
    private final Runnable poll = new Runnable() {
        @Override public void run() {
            if (destroyed || !notificationsOn) return;
            WORKER.execute(() -> {
                String result = "";
                try { result = embedded().callAttr("take_notification").toString(); } catch (Exception ignored) {}
                final String delivered = result;
                runOnUiThread(() -> {
                    if (destroyed || !notificationsOn) return;
                    if (!delivered.isEmpty()) showNotification(delivered);
                    timer.postDelayed(this, 1500);
                });
            });
        }
    };
    private void showNotification(String text) {
        try {
            JSONObject data = new JSONObject(text);
            String title = data.optBoolean("demo") ? "MOEX Committee · демонстрация" : "MOEX Committee · анализ завершён";
            String body = "Проверено идей: " + data.optInt("count") + ". С рассчитанным размером: " + data.optInt("ready") + ".";
            Intent launch = new Intent(this, MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP);
            PendingIntent pending = PendingIntent.getActivity(this, 0, launch, PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
            Notification notification = new Notification.Builder(this, CHANNEL)
                    .setSmallIcon(android.R.drawable.ic_dialog_info)
                    .setContentTitle(title).setContentText(body)
                    .setContentIntent(pending).setAutoCancel(true)
                    .setVisibility(Notification.VISIBILITY_PRIVATE).build();
            getSystemService(NotificationManager.class).notify(1, notification);
        } catch (Exception ignored) {
            status.setText("Не удалось показать системное уведомление; результат доступен в приложении.");
        }
    }
    private void settings() {
        LinearLayout fields = new LinearLayout(this);
        fields.setOrientation(LinearLayout.VERTICAL);
        fields.setPadding(24, 8, 24, 8);
        TextView info = new TextView(this);
        info.setText("PocketPal должен запустить OpenAI-совместимый API. HTTP по Wi-Fi не шифрует запросы: используй доверенную сеть. Модель не встроена.");
        fields.addView(info);
        EditText url = new EditText(this);
        url.setSingleLine(true);
        url.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        url.setHint("http://192.168.1.42:8080/v1");
        EditText model = new EditText(this);
        model.setSingleLine(true);
        model.setHint("Имя (ID) загруженной модели");
        EditText key = new EditText(this);
        key.setSingleLine(true);
        key.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
        key.setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_NO);
        key.setHint("Ключ PocketPal (если требуется)");
        url.setText(getSharedPreferences(prefs, MODE_PRIVATE).getString("url", ""));
        model.setText(getSharedPreferences(prefs, MODE_PRIVATE).getString("model", ""));
        fields.addView(url); fields.addView(model); fields.addView(key);
        new AlertDialog.Builder(this).setTitle("Локальная модель").setView(fields)
                .setNegativeButton("Отмена", null)
                .setNeutralButton("Демо", (d, w) -> applyModel("", "", ""))
                .setPositiveButton("Применить", (d, w) -> {
                    String k = key.getText().toString();
                    key.setText("");
                    applyModel(url.getText().toString(), model.getText().toString(), k);
                }).show();
    }
    private void applyModel(String url, String name, String key) {
        modelSettings.setEnabled(false);
        WORKER.execute(() -> {
            try {
                embedded().callAttr("configure_model", url, name, key);
                getSharedPreferences(prefs, MODE_PRIVATE).edit().putString("url", url).putString("model", name).apply();
                runOnUiThread(() -> {
                    if (!destroyed) {
                        status.setText(url.isEmpty() ? "Демонстрационная модель." : "Настроена локальная модель; доступ проверится при анализе.");
                        modelSettings.setEnabled(true);
                    }
                });
            } catch (Exception ignored) {
                runOnUiThread(() -> {
                    if (!destroyed) {
                        modelSettings.setEnabled(true);
                        Toast.makeText(this, "Проверь локальный IP, адрес /v1 и имя модели.", Toast.LENGTH_LONG).show();
                    }
                });
            }
        });
    }
    @Override protected void onDestroy() {
        destroyed = true;
        timer.removeCallbacks(poll);
        if (notificationsOn) WORKER.execute(() -> embedded().callAttr("set_notifications", false));
        if (web != null) {
            web.stopLoading(); web.clearHistory(); web.clearFormData(); web.destroy(); web = null;
        }
        super.onDestroy();
    }
}
