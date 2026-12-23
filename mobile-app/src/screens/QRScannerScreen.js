import React, { useState } from 'react';
import { View, Text, TextInput, StyleSheet, Alert, TouchableOpacity } from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';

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
      Alert.alert(
        'Успешно!',
        `Данные подключения сохранены для ${qrData.server_ip}:${qrData.server_port}`,
        [{ text: 'OK', onPress: () => navigation.navigate('Home') }]
      );
    } catch (error) {
      Alert.alert('Ошибка', `Не удалось сохранить подключение: ${error.message}`);
    }
  };

  return (
    <View style={styles.container}>
      <View style={styles.card}>
        <Text style={styles.title}>Подключение к JARVIS</Text>
        <Text style={styles.instructions}>
          Скопируйте JSON-данные QR-кода с компьютера и вставьте их сюда.
        </Text>
        <TextInput
          style={styles.input}
          value={qrDataText}
          onChangeText={setQrDataText}
          placeholder='{"type":"jarvis_connection", ...}'
          placeholderTextColor="#777"
          multiline
          autoCapitalize="none"
          autoCorrect={false}
          textAlignVertical="top"
        />
        <TouchableOpacity style={styles.connectButton} onPress={saveConnection}>
          <Text style={styles.connectButtonText}>Сохранить подключение</Text>
        </TouchableOpacity>
        <TouchableOpacity
          style={styles.cancelButton}
          onPress={() => navigation.goBack()}
        >
          <Text style={styles.cancelButtonText}>Отмена</Text>
        </TouchableOpacity>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#0f0f1e',
    justifyContent: 'center',
    padding: 20,
  },
  card: {
    backgroundColor: '#1a1a2e',
    borderRadius: 12,
    padding: 20,
  },
  title: {
    color: '#00d4ff',
    fontSize: 22,
    fontWeight: 'bold',
    textAlign: 'center',
    marginBottom: 12,
  },
  instructions: {
    color: '#fff',
    fontSize: 14,
    marginBottom: 12,
  },
  input: {
    minHeight: 150,
    backgroundColor: '#0f0f1e',
    color: '#fff',
    borderRadius: 8,
    padding: 12,
    marginBottom: 16,
    fontSize: 13,
  },
  connectButton: {
    backgroundColor: '#00d4ff',
    padding: 14,
    borderRadius: 8,
    alignItems: 'center',
  },
  connectButtonText: {
    color: '#0f0f1e',
    fontSize: 16,
    fontWeight: 'bold',
  },
  cancelButton: {
    marginTop: 12,
    borderWidth: 1,
    borderColor: '#ff4444',
    padding: 14,
    borderRadius: 8,
    alignItems: 'center',
  },
  cancelButtonText: {
    color: '#ff6666',
    fontSize: 16,
    fontWeight: 'bold',
  },
});
