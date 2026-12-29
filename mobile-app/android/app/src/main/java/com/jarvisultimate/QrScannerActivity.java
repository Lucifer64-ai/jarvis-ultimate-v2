package com.jarvisultimate;

import android.Manifest;
import android.app.Activity;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.hardware.Camera;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;
import android.view.Gravity;
import android.view.SurfaceHolder;
import android.view.SurfaceView;
import android.widget.FrameLayout;
import android.widget.TextView;

import com.google.zxing.BinaryBitmap;
import com.google.zxing.DecodeHintType;
import com.google.zxing.MultiFormatReader;
import com.google.zxing.PlanarYUVLuminanceSource;
import com.google.zxing.Result;
import com.google.zxing.common.HybridBinarizer;

import java.util.EnumMap;
import java.util.Map;

/**
 * Камера-сканер QR-кодов JARVIS (без внешних Activity-библиотек: Camera API + ZXing core).
 * Возвращает содержимое QR в Intent extra "data".
 */
@SuppressWarnings("deprecation")
public class QrScannerActivity extends Activity implements SurfaceHolder.Callback, Camera.PreviewCallback {
  private static final String TAG = "JarvisQrScanner";
  private static final int CAMERA_PERMISSION_REQUEST = 9101;

  private SurfaceView surfaceView;
  private SurfaceHolder surfaceHolder;
  private Camera camera;
  private boolean scanning = false;
  private int frameSkip = 0;
  private TextView hint;
  private MultiFormatReader reader;
  private final Handler mainHandler = new Handler(Looper.getMainLooper());

  @Override
  protected void onCreate(Bundle savedInstanceState) {
    super.onCreate(savedInstanceState);

    FrameLayout root = new FrameLayout(this);
    root.setBackgroundColor(Color.BLACK);

    surfaceView = new SurfaceView(this);
    surfaceView.getHolder().addCallback(this);
    root.addView(surfaceView, new FrameLayout.LayoutParams(-1, -1));

    hint = new TextView(this);
    hint.setText("Наведите камеру на QR-код JARVIS");
    hint.setTextColor(Color.WHITE);
    hint.setTextSize(16);
    hint.setGravity(Gravity.CENTER);
    hint.setBackgroundColor(Color.argb(150, 0, 0, 0));
    hint.setPadding(24, 18, 24, 18);
    FrameLayout.LayoutParams hintParams = new FrameLayout.LayoutParams(-1, -2);
    hintParams.gravity = Gravity.BOTTOM;
    root.addView(hint, hintParams);

    setContentView(root);

    Map<DecodeHintType, Object> hints = new EnumMap<>(DecodeHintType.class);
    hints.put(DecodeHintType.TRY_HARDER, Boolean.TRUE);
    reader = new MultiFormatReader();
    reader.setHints(hints);

    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M
        && checkSelfPermission(Manifest.permission.CAMERA) != PackageManager.PERMISSION_GRANTED) {
      requestPermissions(new String[]{Manifest.permission.CAMERA}, CAMERA_PERMISSION_REQUEST);
    }
  }

  @Override
  public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] grantResults) {
    super.onRequestPermissionsResult(requestCode, permissions, grantResults);
    if (requestCode == CAMERA_PERMISSION_REQUEST) {
      if (grantResults.length > 0 && grantResults[0] == PackageManager.PERMISSION_GRANTED) {
        if (surfaceHolder != null && surfaceHolder.getSurface().isValid()) {
          startCamera(surfaceHolder);
        }
      } else {
        finishWithError("Нет разрешения на камеру");
      }
    }
  }

  private void finishWithError(String message) {
    Intent data = new Intent();
    data.putExtra("error", message);
    setResult(RESULT_CANCELED, data);
    finish();
  }

  @Override
  public void surfaceCreated(SurfaceHolder holder) {
    surfaceHolder = holder;
    if (Build.VERSION.SDK_INT < Build.VERSION_CODES.M
        || checkSelfPermission(Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED) {
      startCamera(holder);
    }
  }

  @Override
  public void surfaceChanged(SurfaceHolder holder, int format, int width, int height) {
  }

  @Override
  public void surfaceDestroyed(SurfaceHolder holder) {
    stopCamera();
  }

  private void startCamera(SurfaceHolder holder) {
    if (camera != null) return;
    try {
      camera = Camera.open();
      if (camera == null) {
        finishWithError("Камера не найдена");
        return;
      }
      Camera.Parameters params = camera.getParameters();
      try {
        Camera.Size best = null;
        int bestDiff = Integer.MAX_VALUE;
        for (Camera.Size size : params.getSupportedPreviewSizes()) {
          int diff = Math.abs(size.width - 1280) + Math.abs(size.height - 720);
          if (diff < bestDiff) {
            bestDiff = diff;
            best = size;
          }
        }
        if (best != null) {
          params.setPreviewSize(best.width, best.height);
        }
      } catch (Exception ignored) {
      }
      try {
        if (params.getSupportedFocusModes() != null
            && params.getSupportedFocusModes().contains(Camera.Parameters.FOCUS_MODE_CONTINUOUS_PICTURE)) {
          params.setFocusMode(Camera.Parameters.FOCUS_MODE_CONTINUOUS_PICTURE);
        }
      } catch (Exception ignored) {
      }
      camera.setParameters(params);
      try {
        camera.setDisplayOrientation(90);
      } catch (Exception ignored) {
      }
      camera.setPreviewDisplay(holder);
      camera.setPreviewCallback(this);
      camera.startPreview();
      scanning = true;
    } catch (Exception e) {
      Log.e(TAG, "Camera start failed", e);
      finishWithError("Не удалось включить камеру: " + e.getMessage());
    }
  }

  private void stopCamera() {
    scanning = false;
    if (camera != null) {
      try {
        camera.setPreviewCallback(null);
        camera.stopPreview();
      } catch (Exception ignored) {
      }
      try {
        camera.release();
      } catch (Exception ignored) {
      }
      camera = null;
    }
  }

  @Override
  public void onPreviewFrame(byte[] data, Camera cam) {
    if (!scanning || data == null || cam == null) return;
    frameSkip++;
    if (frameSkip % 2 != 0) return;
    try {
      Camera.Size size = cam.getParameters().getPreviewSize();
      int width = size.width;
      int height = size.height;
      int ySize = width * height;
      if (data.length < ySize) return;

      // NV21: первые width*height байт — яркость (Y). Поворачиваем на 90° для портретной ориентации.
      byte[] rotated = new byte[ySize];
      for (int y = 0; y < height; y++) {
        int row = y * width;
        int col = height - 1 - y;
        for (int x = 0; x < width; x++) {
          rotated[x * height + col] = data[row + x];
        }
      }

      Result result = null;
      // Сначала пробуем повёрнутый кадр (портрет), затем исходный — на случай иной ориентации
      PlanarYUVLuminanceSource[] sources = new PlanarYUVLuminanceSource[] {
          new PlanarYUVLuminanceSource(rotated, height, width, 0, 0, height, width, false),
          new PlanarYUVLuminanceSource(data, width, height, 0, 0, width, height, false),
      };
      for (PlanarYUVLuminanceSource source : sources) {
        try {
          BinaryBitmap bitmap = new BinaryBitmap(new HybridBinarizer(source));
          synchronized (reader) {
            reader.reset();
            result = reader.decodeWithState(bitmap);
          }
          if (result != null && result.getText() != null && !result.getText().isEmpty()) {
            break;
          }
        } catch (Exception ignored) {
          result = null;
        }
      }
      if (result != null && result.getText() != null && !result.getText().isEmpty()) {
        scanning = false;
        final String text = result.getText();
        mainHandler.post(new Runnable() {
          @Override
          public void run() {
            Intent out = new Intent();
            out.putExtra("data", text);
            setResult(RESULT_OK, out);
            finish();
          }
        });
      }
    } catch (Exception ignored) {
      // NotFoundException на большинстве кадров — норма
    }
  }

  @Override
  protected void onPause() {
    super.onPause();
    stopCamera();
  }

  @Override
  protected void onDestroy() {
    super.onDestroy();
    stopCamera();
  }
}
