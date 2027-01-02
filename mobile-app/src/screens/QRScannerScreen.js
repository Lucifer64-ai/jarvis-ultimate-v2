import React, { useState, useEffect } from 'react';
import {
  View, Text, TextInput, StyleSheet, Alert, TouchableOpacity,
  ScrollView, KeyboardAvoidingView, Platform, PermissionsAndroid, NativeModules,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import AsyncStorage from '@react-native-async-storage/async-storage';
import connection from '../services/connection';
import { explainConnectionError } from '../services/errors';
import { colors, common, spacing, radius } from '../theme';

export default function QRScannerScreen({ navigation }) {
  const [qrDataText, setQrDataText] = useState('');
  const [scanning, setScanning] = useState(false);
  const [connecting, setConnecting] = useState(false);
  const [pendingCode, setPendingCode] = useState('');
  const [guardError, setGuardError] = useState('');

  useEffect(() => {
    const unsubscribe = connection.addListener((ev) => {
      if (!ev) return;
      if (ev.type === 'auth_pending') {
        setPendingCode(ev.code || '');
        setConnecting(true);
        setGuardError('');
      } else if (ev.type === 'auth_error' || ev.type === 'auth_denied') {
        setGuardError(ev.message || 'Подключение отклонено на компьютере');
      } else if (ev.type === 'connected') {
        setPendingCode('');
      }
    });
    return unsubscribe;
  }, []);

  const connectWithJsonText = async (rawText) => {
    let qrData;
    try {
      qrData = JSON.parse(rawText);
    } catch {
      Alert.alert('Ошибка', 'Некорректные JSON-данные из QR-кода JARVIS');
      return;
    }

    const hasWsUrl = typeof qrData.ws_url === 'string' && /^wss?:\/\//.test(qrData.ws_url);
    const hasLocal = typeof qrData.server_ip === 'string' && !!qrData.server_ip && !!qrData.server_port;
    if (
      qrData.type !== 'jarvis_connection' ||
      (!hasLocal && !hasWsUrl) ||
      typeof qrData.auth_token !== 'string' ||
      !qrData.auth_token
    ) {
      Alert.alert('Ошибка', 'В данных не найдены параметры подключения JARVIS');
      return;
    }

    if (qrData.expires_at && Date.now() / 1000 > Number(qrData.expires_at)) {
      Alert.alert('Ошибка', 'QR-код истёк. Создайте новый QR на компьютере.');
      return;
    }

    setConnecting(true);
    setPendingCode('');
    setGuardError('');
    try {
      const wsUrl = hasWsUrl ? qrData.ws_url : '';
      const apiUrl = typeof qrData.api_url === 'string' ? qrData.api_url : '';
      await AsyncStorage.multiSet([
        ['server_ip', qrData.server_ip || ''],
        ['server_port', String(qrData.server_port || '')],
        ['auth_token', qrData.auth_token],
        ['server_tls', qrData.tls === true ? 'true' : 'false'],
        ['ws_url', wsUrl],
        ['api_url', apiUrl],
      ]);
      let connected = false;
      let connError = '';
      try {
        // Всегда используем НОВЫЙ QR-токен — иначе старый device_token
        // подключит устройство в обход Steam Guard-подтверждения.
        await connection.connect({
          ip: qrData.server_ip || '',
          port: String(qrData.server_port || ''),
          ws_url: wsUrl,
          api_url: apiUrl,
          token: qrData.auth_token,
        });
        connected = true;
      } catch (e) {
        connError = explainConnectionError((e && e.message) || 'Не удалось подключиться');
      } finally {
        setConnecting(false);
        setPendingCode('');
      }
      const where = hasWsUrl ? 'через интернет-туннель' : `${qrData.server_ip}:${qrData.server_port}`;
      Alert.alert(
        connected ? 'Подключено!' : 'Не подключено',
        connected
          ? `Соединение с JARVIS установлено (${where})`
          : `Настройки сохранены, но подключиться не удалось:\n${connError}\n\nПроверьте, что JARVIS запущен на ПК, и подтвердите подключение в окне на компьютере.`,
        [{ text: 'OK', onPress: () => { if (connected) navigation.goBack(); } }]
      );
    } catch (error) {
      setConnecting(false);
      setPendingCode('');
      Alert.alert('Ошибка', `Не удалось сохранить подключение: ${error.message}`);
    }
  };

  const saveConnection = async () => {
    const raw = qrDataText.trim();
    if (!raw) {
      Alert.alert('Ошибка', 'Отсканируйте QR-код или вставьте JSON подключения');
      return;
    }
    await connectWithJsonText(raw);
  };

  const scanWithCamera = async () => {
    if (scanning) return;
    try {
      if (Platform.OS === 'android') {
        const granted = await PermissionsAndroid.request(
          PermissionsAndroid.PERMISSIONS.CAMERA,
          {
            title: 'Доступ к камере',
            message: 'Камера нужна для сканирования QR-кода JARVIS',
            buttonPositive: 'Разрешить',
            buttonNegative: 'Отмена',
          }
        );
        if (granted !== PermissionsAndroid.RESULTS.GRANTED) {
          Alert.alert('Нет доступа к камере', 'Разрешите доступ к камере в настройках приложения');
          return;
        }
        if (Platform.Version >= 33) {
          try {
            await PermissionsAndroid.request(PermissionsAndroid.PERMISSIONS.POST_NOTIFICATIONS);
          } catch (e) { /* уведомления не критичны — код покажем на экране */ }
        }
      }

      const native = NativeModules.JarvisNative;
      if (!native || !native.scanQr) {
        Alert.alert('Камера недоступна', 'В этой сборке нет модуля сканирования — вставьте JSON вручную');
        return;
      }

      setScanning(true);
      const text = await native.scanQr();
      if (text) {
        setQrDataText(text);
        await connectWithJsonText(text);
      }
    } catch (e) {
      if (e && e.code === 'QR_CANCELLED') return;
      Alert.alert('Ошибка сканирования', (e && e.message) || 'Не удалось считать QR-код');
    } finally {
      setScanning(false);
    }
  };

  return (
    <SafeAreaView style={common.screen} edges={['bottom']}>
      <KeyboardAvoidingView style={{ flex: 1 }} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
        <ScrollView contentContainerStyle={common.content} keyboardShouldPersistTaps="handled">
          <Text style={styles.eyebrow}>LINK ESTABLISHMENT</Text>
          <Text style={common.title}>Подключение</Text>
          <Text style={common.subtitle}>
            Нажмите «Сканировать QR камерой» и наведите на QR-код в окне J.A.R.V.I.S. на компьютере
          </Text>

          <View style={common.card}>
            {(connecting || pendingCode) ? (
              <View style={styles.guardBox}>
                <Text style={styles.guardTitle}>STEAM GUARD · ПОДТВЕРЖДЕНИЕ ВХОДА</Text>
                {pendingCode ? (
                  <Text style={styles.guardCode}>{pendingCode}</Text>
                ) : (
                  <Text style={styles.guardWait}>Ожидание запроса от JARVIS…</Text>
                )}
                <Text style={styles.guardHint}>
                  Сверьте код с окном на компьютере JARVIS и нажмите «Разрешить» на ПК.
                </Text>
                {guardError ? <Text style={styles.guardError}>{guardError}</Text> : null}
              </View>
            ) : null}
            <TouchableOpacity
              style={[common.button, (scanning || connecting) && { opacity: 0.6 }]}
              onPress={scanWithCamera}
              disabled={scanning || connecting}
            >
              <Text style={common.buttonText}>
                {scanning ? 'Сканирование...' : connecting ? 'Ожидание подтверждения...' : 'Сканировать QR камерой'}
              </Text>
            </TouchableOpacity>

            <Text style={styles.label}>Или вставьте JSON подключения вручную</Text>
            <TextInput
              style={[common.input, styles.multiline]}
              value={qrDataText}
              onChangeText={setQrDataText}
              placeholder='{"type":"jarvis_connection", ...}'
              placeholderTextColor={colors.textDim}
              multiline
              autoCapitalize="none"
              autoCorrect={false}
              textAlignVertical="top"
            />
            <TouchableOpacity style={common.button} onPress={saveConnection}>
              <Text style={common.buttonText}>Сохранить и подключить</Text>
            </TouchableOpacity>
            <TouchableOpacity style={styles.cancelBtn} onPress={() => navigation.goBack()}>
              <Text style={styles.cancelText}>Отмена</Text>
            </TouchableOpacity>
          </View>
        </ScrollView>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  eyebrow: {
    color: colors.accent,
    fontSize: 9,
    fontWeight: '800',
    letterSpacing: 2,
    marginBottom: 4,
  },
  guardBox: {
    backgroundColor: colors.glassStrong, borderRadius: radius.lg, padding: 14, marginBottom: spacing.md,
    alignItems: 'center', borderWidth: 1, borderColor: colors.border,
  },
  guardTitle: { color: colors.accent, fontSize: 11, fontWeight: '800', letterSpacing: 1.2, marginBottom: 8, textAlign: 'center' },
  guardCode: { color: '#ffffff', fontSize: 34, fontWeight: '800', letterSpacing: 7, marginVertical: 6 },
  guardWait: { color: colors.text, fontSize: 14, marginVertical: 8 },
  guardHint: { color: colors.textMuted, fontSize: 12, textAlign: 'center', marginTop: 6 },
  guardError: { color: colors.danger, fontSize: 12, textAlign: 'center', marginTop: 6 },
  label: { color: colors.textMuted, fontSize: 12, fontWeight: '600', marginBottom: 6, marginTop: spacing.md },
  multiline: { minHeight: 130, marginBottom: spacing.lg },
  cancelBtn: { alignItems: 'center', paddingVertical: spacing.md, marginTop: spacing.sm },
  cancelText: { color: colors.danger, fontSize: 14, fontWeight: '600' },
});
