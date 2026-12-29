package com.jarvisultimate;

import android.app.Activity;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.content.Context;
import android.content.Intent;
import android.os.Build;

import com.facebook.react.bridge.Promise;
import com.facebook.react.bridge.ReactApplicationContext;
import com.facebook.react.bridge.ReactContextBaseJavaModule;
import com.facebook.react.bridge.ReactMethod;

/**
 * Нативный мост JARVIS: локальные уведомления (доклад о запуске) и
 * foreground-сервис постоянного подключения.
 */
public class JarvisNativeModule extends ReactContextBaseJavaModule {
  public static final String CHANNEL_ID = "jarvis_events";
  public static final String CONNECTION_CHANNEL = "jarvis_connection";

  public JarvisNativeModule(ReactApplicationContext reactContext) {
    super(reactContext);
    createChannels();
  }

  @Override
  public String getName() {
    return "JarvisNative";
  }

  private void createChannels() {
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
      NotificationManager nm = (NotificationManager)
          getReactApplicationContext().getSystemService(Context.NOTIFICATION_SERVICE);
      if (nm == null) return;
      NotificationChannel events = new NotificationChannel(
          CHANNEL_ID, "JARVIS уведомления", NotificationManager.IMPORTANCE_HIGH);
      events.setDescription("Доклады о запуске программ и событиях");
      nm.createNotificationChannel(events);
      NotificationChannel conn = new NotificationChannel(
          CONNECTION_CHANNEL, "JARVIS connection", NotificationManager.IMPORTANCE_LOW);
      nm.createNotificationChannel(conn);
    }
  }

  @ReactMethod
  public void showNotification(String title, String message, Promise promise) {
    try {
      NotificationManager nm = (NotificationManager)
          getReactApplicationContext().getSystemService(Context.NOTIFICATION_SERVICE);
      Notification.Builder builder = Build.VERSION.SDK_INT >= Build.VERSION_CODES.O
          ? new Notification.Builder(getReactApplicationContext(), CHANNEL_ID)
          : new Notification.Builder(getReactApplicationContext());
      builder.setContentTitle(title != null ? title : "J.A.R.V.I.S.")
          .setContentText(message != null ? message : "")
          .setStyle(new Notification.BigTextStyle().bigText(message != null ? message : ""))
          .setSmallIcon(android.R.drawable.ic_dialog_info)
          .setAutoCancel(true);
      if (nm != null) {
        nm.notify((int) (System.currentTimeMillis() % 100000), builder.build());
      }
      promise.resolve(true);
    } catch (Exception e) {
      promise.reject("NOTIFY_ERROR", e);
    }
  }

  @ReactMethod
  public void startConnectionService(String text, Promise promise) {
    try {
      Context ctx = getReactApplicationContext();
      Intent intent = new Intent(ctx, JarvisConnectionService.class);
      if (text != null) intent.putExtra("text", text);
      if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
        ctx.startForegroundService(intent);
      } else {
        ctx.startService(intent);
      }
      promise.resolve(true);
    } catch (Exception e) {
      promise.reject("SERVICE_ERROR", e);
    }
  }

  public static final int QR_SCAN_REQUEST = 4711;
  private static Promise qrScanPromise;

  @ReactMethod
  public void scanQr(Promise promise) {
    try {
      Activity activity = getCurrentActivity();
      if (activity == null) {
        promise.reject("NO_ACTIVITY", "Нет активного окна приложения");
        return;
      }
      if (qrScanPromise != null) {
        try { qrScanPromise.reject("QR_BUSY", "Сканирование уже запущено"); } catch (Exception ignored) {}
      }
      qrScanPromise = promise;
      Intent intent = new Intent(activity, QrScannerActivity.class);
      activity.startActivityForResult(intent, QR_SCAN_REQUEST);
    } catch (Exception e) {
      qrScanPromise = null;
      promise.reject("QR_ERROR", e);
    }
  }

  public static void handleQrScanResult(int requestCode, int resultCode, Intent data) {
    if (requestCode != QR_SCAN_REQUEST || qrScanPromise == null) return;
    Promise promise = qrScanPromise;
    qrScanPromise = null;
    if (resultCode == Activity.RESULT_OK && data != null && data.hasExtra("data")) {
      promise.resolve(data.getStringExtra("data"));
    } else if (data != null && data.hasExtra("error")) {
      promise.reject("QR_ERROR", data.getStringExtra("error"));
    } else {
      promise.reject("QR_CANCELLED", "Сканирование отменено");
    }
  }

  @ReactMethod
  public void stopConnectionService(Promise promise) {
    try {
      Context ctx = getReactApplicationContext();
      ctx.stopService(new Intent(ctx, JarvisConnectionService.class));
      promise.resolve(true);
    } catch (Exception e) {
      promise.reject("SERVICE_ERROR", e);
    }
  }
}
