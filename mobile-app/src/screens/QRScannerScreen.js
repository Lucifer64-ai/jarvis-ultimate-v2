import React, { useState } from 'react';
import {
  View, Text, TextInput, StyleSheet, Alert, TouchableOpacity,
  ScrollView, KeyboardAvoidingView, Platform, PermissionsAndroid, NativeModules,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import AsyncStorage from '@react-native-async-storage/async-storage';
import connection from '../services/connection';
import { colors, common, spacing } from '../theme';

export default function QRScannerScreen({ navigation }) {
  const [qrDataText, setQrDataText] = useState('');
  const [scanning, setScanning] = useState(false);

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
        await connection.connect({
          ip: qrData.server_ip || '',
          port: String(qrData.server_port || ''),
          ws_url: wsUrl,
          api_url: apiUrl,
        });
        connected = true;
      } catch (e) {
        connError = (e && e.message) || 'Не удалось подключиться';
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
          <Text style={common.title}>Подключение</Text>
          <Text style={common.subtitle}>
            Нажмите «Сканировать QR камерой» и наведите на QR-код в окне JARVIS на компьютере
          </Text>

          <View style={common.card}>
            <TouchableOpacity
              style={[common.button, scanning && { opacity: 0.6 }]}
              onPress={scanWithCamera}
              disabled={scanning}
            >
              <Text style={common.buttonText}>
                {scanning ? 'Сканирование...' : 'Сканировать QR камерой'}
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
  label: { color: colors.textMuted, fontSize: 12, fontWeight: '600', marginBottom: 6, marginTop: spacing.md },
  multiline: { minHeight: 130, marginBottom: spacing.lg },
  cancelBtn: { alignItems: 'center', paddingVertical: spacing.md, marginTop: spacing.sm },
  cancelText: { color: colors.danger, fontSize: 14, fontWeight: '600' },
});
