import React, { useState } from 'react';
import {
  View, Text, TextInput, StyleSheet, Alert, TouchableOpacity,
  ScrollView, KeyboardAvoidingView, Platform,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import AsyncStorage from '@react-native-async-storage/async-storage';
import connection from '../services/connection';
import { colors, common, spacing, radius } from '../theme';

export default function QRScannerScreen({ navigation }) {
  const [qrDataText, setQrDataText] = useState('');

  const saveConnection = async () => {
    let qrData;
    try {
      qrData = JSON.parse(qrDataText);
    } catch {
      Alert.alert('Ошибка', 'Вставьте корректные JSON-данные из QR-кода JARVIS');
      return;
    }

    if (
      qrData.type !== 'jarvis_connection' ||
      typeof qrData.server_ip !== 'string' ||
      !qrData.server_ip ||
      !qrData.server_port ||
      typeof qrData.auth_token !== 'string' ||
      !qrData.auth_token
    ) {
      Alert.alert('Ошибка', 'В данных не найдены параметры подключения JARVIS');
      return;
    }

    if (qrData.expires_at && Date.now() / 1000 > Number(qrData.expires_at)) {
      Alert.alert('Ошибка', 'QR-код истёк. Создайте новый на компьютере.');
      return;
    }

    try {
      await AsyncStorage.multiSet([
        ['server_ip', qrData.server_ip],
        ['server_port', String(qrData.server_port)],
        ['auth_token', qrData.auth_token],
        ['server_tls', qrData.tls === true ? 'true' : 'false'],
      ]);
      try {
        await connection.connect({ ip: qrData.server_ip, port: String(qrData.server_port) });
      } catch (e) { /* подключение попробует позже */ }
      Alert.alert(
        'Успешно!',
        `Подключение сохранено: ${qrData.server_ip}:${qrData.server_port}`,
        [{ text: 'OK', onPress: () => navigation.goBack() }]
      );
    } catch (error) {
      Alert.alert('Ошибка', `Не удалось сохранить подключение: ${error.message}`);
    }
  };

  return (
    <SafeAreaView style={common.screen} edges={['bottom']}>
      <KeyboardAvoidingView style={{ flex: 1 }} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
        <ScrollView contentContainerStyle={common.content} keyboardShouldPersistTaps="handled">
          <Text style={common.title}>Подключение</Text>
          <Text style={common.subtitle}>Скопируйте JSON с компьютера (JARVIS → подключение по QR)</Text>

          <View style={common.card}>
            <Text style={styles.label}>JSON подключения</Text>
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
  label: { color: colors.textMuted, fontSize: 12, fontWeight: '600', marginBottom: 6 },
  multiline: { minHeight: 150, marginBottom: spacing.lg },
  cancelBtn: { alignItems: 'center', paddingVertical: spacing.md, marginTop: spacing.sm },
  cancelText: { color: colors.danger, fontSize: 14, fontWeight: '600' },
});
