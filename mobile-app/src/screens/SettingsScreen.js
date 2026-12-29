import React, { useState, useEffect } from 'react';
import {
  View, Text, TextInput, TouchableOpacity, StyleSheet, Alert, Switch,
  ScrollView, KeyboardAvoidingView, Platform,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import AsyncStorage from '@react-native-async-storage/async-storage';
import connection from '../services/connection';
import { colors, common, spacing, radius } from '../theme';

const LLM_MODES = [
  { key: 'auto', title: 'Локальная (рекомендуется)', desc: 'GGUF llama.cpp / Ollama, оффлайн' },
  { key: 'ollama', title: 'Ollama', desc: 'Локальный сервер Ollama' },
  { key: 'openai', title: 'OpenAI', desc: 'Только при наличии API-ключа' },
];

export default function SettingsScreen({ navigation }) {
  const [serverIp, setServerIp] = useState('');
  const [serverPort, setServerPort] = useState('8765');
  const [apiPort, setApiPort] = useState('8080');
  const [autoConnect, setAutoConnect] = useState(true);
  const [llmMode, setLlmMode] = useState('auto');

  useEffect(() => {
    (async () => {
      try {
        const ip = await AsyncStorage.getItem('server_ip');
        const port = await AsyncStorage.getItem('server_port');
        const api = await AsyncStorage.getItem('api_port');
        const auto = await AsyncStorage.getItem('autoConnect');
        const mode = await AsyncStorage.getItem('llmMode');
        if (ip) setServerIp(ip);
        if (port) setServerPort(port);
        if (api) setApiPort(api);
        if (auto) setAutoConnect(auto === 'true');
        if (mode) setLlmMode(mode);
      } catch (e) { /* ignore */ }
    })();
  }, []);

  const saveSettings = async () => {
    if (!serverIp.trim()) {
      Alert.alert('Проверьте данные', 'Укажите IP-адрес компьютера с JARVIS');
      return;
    }
    try {
      await AsyncStorage.multiSet([
        ['server_ip', serverIp.trim()],
        ['server_port', String(serverPort || '8765').trim()],
        ['api_port', String(apiPort || '8080').trim()],
        ['autoConnect', autoConnect ? 'true' : 'false'],
        ['llmMode', llmMode],
      ]);
      Alert.alert('Сохранено', 'Настройки сохранены');
      try {
        await connection.connect({ ip: serverIp.trim(), port: String(serverPort || '8765').trim() });
      } catch (e) { /* подключение попробует позже */ }
    } catch (e) {
      Alert.alert('Ошибка', 'Не удалось сохранить настройки');
    }
  };

  const testConnection = async () => {
    try {
      await connection.connect({ ip: serverIp.trim(), port: String(serverPort || '8765').trim() });
      Alert.alert('Успешно', `JARVIS доступен: ${serverIp}:${serverPort}`);
    } catch (e) {
      Alert.alert('Нет связи', `Не удалось подключиться к ${serverIp}:${serverPort}`);
    }
  };

  return (
    <SafeAreaView style={common.screen} edges={['top']}>
      <KeyboardAvoidingView style={{ flex: 1 }} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
        <ScrollView
          contentContainerStyle={common.content}
          keyboardShouldPersistTaps="handled"
          showsVerticalScrollIndicator={false}
        >
          <View style={common.headerRow}>
            <View>
              <Text style={common.title}>Настройки</Text>
              <Text style={common.subtitle}>Подключение к компьютеру с JARVIS</Text>
            </View>
          </View>

          <View style={common.card}>
            <Text style={styles.cardTitle}>Подключение</Text>

            <Text style={styles.label}>IP-адрес ПК</Text>
            <TextInput
              style={common.input}
              value={serverIp}
              onChangeText={setServerIp}
              placeholder="192.168.1.100"
              placeholderTextColor={colors.textDim}
              keyboardType="numbers-and-punctuation"
              autoCapitalize="none"
              autoCorrect={false}
            />

            <View style={styles.rowFields}>
              <View style={{ flex: 1, marginRight: spacing.sm }}>
                <Text style={styles.label}>Порт WebSocket</Text>
                <TextInput
                  style={common.input}
                  value={serverPort}
                  onChangeText={setServerPort}
                  placeholder="8765"
                  placeholderTextColor={colors.textDim}
                  keyboardType="numeric"
                />
              </View>
              <View style={{ flex: 1 }}>
                <Text style={styles.label}>Порт API</Text>
                <TextInput
                  style={common.input}
                  value={apiPort}
                  onChangeText={setApiPort}
                  placeholder="8080"
                  placeholderTextColor={colors.textDim}
                  keyboardType="numeric"
                />
              </View>
            </View>

            <TouchableOpacity style={[common.button, common.buttonSecondary, styles.testButton]} onPress={testConnection}>
              <Text style={common.buttonSecondaryText}>Проверить подключение</Text>
            </TouchableOpacity>

            <TouchableOpacity style={styles.qrLink} onPress={() => navigation.navigate('QRScanner')}>
              <Text style={styles.qrLinkText}>Подключить по QR / JSON</Text>
            </TouchableOpacity>
          </View>

          <View style={common.card}>
            <Text style={styles.cardTitle}>Режим ИИ</Text>
            {LLM_MODES.map((m) => {
              const active = llmMode === m.key;
              return (
                <TouchableOpacity
                  key={m.key}
                  style={[styles.modeRow, active && styles.modeRowActive]}
                  onPress={() => setLlmMode(m.key)}
                  activeOpacity={0.8}
                >
                  <View style={[styles.radio, active && styles.radioActive]}>
                    {active ? <View style={styles.radioDot} /> : null}
                  </View>
                  <View style={{ flex: 1 }}>
                    <Text style={[styles.modeTitle, active && styles.modeTitleActive]}>{m.title}</Text>
                    <Text style={styles.modeDesc}>{m.desc}</Text>
                  </View>
                </TouchableOpacity>
              );
            })}
          </View>

          <View style={[common.card, styles.switchCard]}>
            <View style={{ flex: 1 }}>
              <Text style={styles.cardTitle}>Автоподключение</Text>
              <Text style={styles.modeDesc}>Подключаться к JARVIS при запуске приложения</Text>
            </View>
            <Switch
              value={autoConnect}
              onValueChange={setAutoConnect}
              trackColor={{ false: '#2a3a52', true: colors.accent }}
              thumbColor={Platform.OS === 'android' ? '#ffffff' : undefined}
            />
          </View>

          <TouchableOpacity style={common.button} onPress={saveSettings} activeOpacity={0.85}>
            <Text style={common.buttonText}>Сохранить настройки</Text>
          </TouchableOpacity>
        </ScrollView>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  cardTitle: {
    color: colors.text,
    fontSize: 16,
    fontWeight: '700',
    marginBottom: spacing.md,
  },
  label: {
    color: colors.textMuted,
    fontSize: 12,
    fontWeight: '600',
    marginBottom: 6,
    marginTop: spacing.sm,
  },
  rowFields: { flexDirection: 'row' },
  testButton: { marginTop: spacing.lg },
  qrLink: { marginTop: spacing.md, alignItems: 'center', paddingVertical: 6 },
  qrLinkText: { color: colors.accent, fontSize: 13, fontWeight: '600' },

  modeRow: {
    flexDirection: 'row',
    alignItems: 'center',
    borderWidth: 1,
    borderColor: colors.borderSoft,
    borderRadius: radius.md,
    padding: spacing.md,
    marginBottom: spacing.sm,
  },
  modeRowActive: {
    borderColor: colors.accent,
    backgroundColor: colors.accentSoft,
  },
  radio: {
    width: 20,
    height: 20,
    borderRadius: 10,
    borderWidth: 2,
    borderColor: colors.textDim,
    alignItems: 'center',
    justifyContent: 'center',
    marginRight: spacing.md,
  },
  radioActive: { borderColor: colors.accent },
  radioDot: { width: 10, height: 10, borderRadius: 5, backgroundColor: colors.accent },
  modeTitle: { color: colors.text, fontSize: 15, fontWeight: '700' },
  modeTitleActive: { color: colors.accent },
  modeDesc: { color: colors.textMuted, fontSize: 12, marginTop: 2 },

  switchCard: {
    flexDirection: 'row',
    alignItems: 'center',
  },
});
