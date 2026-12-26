package com.jarvisultimate;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.Service;
import android.content.Intent;
import android.os.Build;
import android.os.IBinder;

/**
 * Foreground-сервис «J.A.R.V.I.S. подключён» — удерживает постоянное
 * соединение с ПК (WebSocket в JS-слое), пока приложение на связи.
 */
public class JarvisConnectionService extends Service {
  public static final String CHANNEL_ID = "jarvis_connection";
  public static final int NOTIFICATION_ID = 9001;

  @Override
  public void onCreate() {
    super.onCreate();
    createChannel();
  }

  private void createChannel() {
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
      NotificationChannel ch = new NotificationChannel(
          CHANNEL_ID, "JARVIS connection", NotificationManager.IMPORTANCE_LOW);
      ch.setDescription("Постоянное подключение к JARVIS");
      NotificationManager nm = getSystemService(NotificationManager.class);
      if (nm != null) nm.createNotificationChannel(ch);
    }
  }

  @Override
  public int onStartCommand(Intent intent, int flags, int startId) {
    String text = intent != null && intent.getStringExtra("text") != null
        ? intent.getStringExtra("text") : "Подключение к J.A.R.V.I.S. активно";
    Notification.Builder builder = Build.VERSION.SDK_INT >= Build.VERSION_CODES.O
        ? new Notification.Builder(this, CHANNEL_ID)
        : new Notification.Builder(this);
    builder.setContentTitle("J.A.R.V.I.S.")
        .setContentText(text)
        .setSmallIcon(android.R.drawable.stat_sys_upload_done)
        .setOngoing(true);
    startForeground(NOTIFICATION_ID, builder.build());
    return START_STICKY;
  }

  @Override
  public IBinder onBind(Intent intent) {
    return null;
  }
}
