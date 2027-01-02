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

function normalizeServerUrl(raw) {
  let s = String(raw || '').trim();
  if (!s) return '';
  if (s.startsWith('https://')) s = `wss://${s.slice(8)}`;
  else if (s.startsWith('http://')) s = `ws://${s.slice(7)}`;
  else if (!/^wss?:\/\//i.test(s)) s = `wss://${s}`;
  return s.replace(/\/+$/, '');
}

export default function SettingsScreen({ navigation }) {
  const [serverIp, setServerIp] = useState('');
  const [serverPort, setServerPort] = useState('8765');
  const [apiPort, setApiPort] = useState('8080');
  const [autoConnect, setAutoConnect] = useState(true);
  const [nativeNotifications, setNativeNotifications] = useState(false);
  const [llmMode, setLlmMode] = useState('auto');
  const [wsUrl, setWsUrl] = useState('');
  const [savedWsUrl, setSavedWsUrl] = useState('');
  const [apiUrl, setApiUrl] = useState('');
  const [hasToken, setHasToken] = useState(false);
  const [diagStatus, setDiagStatus] = useState('Отключено');
  const [diagError, setDiagError] = useState('');

  const loadSettings = async () => {
    try {
      const ip = await AsyncStorage.getItem('server_ip');
      const port = await AsyncStorage.getItem('server_port');
      const api = await AsyncStorage.getItem('api_port');
      const auto = await AsyncStorage.getItem('autoConnect');
      const nativeNotif = await AsyncStorage.getItem('nativeNotifications');
      const mode = await AsyncStorage.getItem('llmMode');
      const wsu = await AsyncStorage.getItem('ws_url');
      const apiu = await AsyncStorage.getItem('api_url');
      const tok = (await AsyncStorage.getItem('device_token')) || (await AsyncStorage.getItem('auth_token'));
      if (ip) setServerIp(ip);
      if (port) setServerPort(port);
      if (api) setApiPort(api);
      if (auto) setAutoConnect(auto === 'true');
      setNativeNotifications(nativeNotif === 'true');
      if (mode) setLlmMode(mode);
      setWsUrl(wsu || '');
      setSavedWsUrl(wsu || '');
      setApiUrl(apiu || '');
      setHasToken(Boolean(tok));
      setDiagStatus(connection.isConnected() ? 'Подключено' : 'Отключено');
    } catch (e) { /* ignore */ }
  };

  useEffect(() => {
    loadSettings();
    const unsubscribeFocus = navigation && navigation.addListener
      ? navigation.addListener('focus', loadSettings)
      : null;
    return () => { if (typeof unsubscribeFocus === 'function') unsubscribeFocus(); };
  }, [navigation]);

  useEffect(() => {
    const unsubscribe = connection.addListener((ev) => {
      if (!ev) return;
      if (ev.type === 'connected') {
        setDiagStatus('Подключено');
        setDiagError('');
      } else if (ev.type === 'disconnected') {
        setDiagStatus('Отключено');
      } else if (ev.type === 'error') {
        setDiagStatus('Ошибка');
        setDiagError(ev.message || 'Ошибка WebSocket');
      } else if (ev.type === 'auth_error' || ev.type === 'auth_denied') {
        setDiagStatus('Доступ отклонён');
        setDiagError(ev.message || 'Подключение отклонено на компьютере');
      } else if (ev.type === 'auth_pending') {
        setDiagStatus('Ожидание подтверждения на ПК');
      }
    });
    return unsubscribe;
  }, []);

  const reconnect = async () => {
    try {
      await connection.connect();
      setDiagStatus('Подключено');
      setDiagError('');
      Alert.alert('Подключено', 'Соединение с JARVIS восстановлено');
    } catch (e) {
      const msg = (e && e.message) || 'Не удалось подключиться';
      setDiagStatus('Ошибка');
      setDiagError(msg);
      Alert.alert('Нет связи', msg);
    }
  };

  const disconnect = () => {
    connection.disconnect();
    setDiagStatus('Отключено');
  };

  const saveSettings = async () => {
    const manualWsUrl = normalizeServerUrl(wsUrl);
    const parsed = manualWsUrl.match(/^wss?:\/\/([^/:]+)(?::(\d+))?/i);
    const saveIp = serverIp.trim() || (parsed ? parsed[1] : '');
    if (!saveIp && !manualWsUrl) {
      Alert.alert('Проверьте данные', 'Укажите IP-адрес ПК или адрес сервера wss://...');
      return;
    }
    try {
      const apiCleared = manualWsUrl !== savedWsUrl;
      await AsyncStorage.multiSet([
        ['server_ip', saveIp],
        ['server_port', String(serverPort || (parsed && parsed[2]) || '8765').trim()],
        ['api_port', String(apiPort || '8080').trim()],
        ['autoConnect', autoConnect ? 'true' : 'false'],
        ['nativeNotifications', nativeNotifications ? 'true' : 'false'],
        ['llmMode', llmMode],
        ['ws_url', manualWsUrl],
        ['api_url', apiCleared ? '' : (apiUrl || '')],
      ]);
      if (parsed && !serverIp.trim()) setServerIp(parsed[1]);
      setWsUrl(manualWsUrl);
      setSavedWsUrl(manualWsUrl);
      if (apiCleared) setApiUrl('');
      Alert.alert('Сохранено', 'Настройки сервера сохранены');
      try {
        if (manualWsUrl) {
          await connection.connect({ ws_url: manualWsUrl });
        } else {
          await connection.connect({ ip: saveIp, port: String(serverPort || '8765').trim() });
        }
      } catch (e) { /* подключение попробует позже */ }
    } catch (e) {
      Alert.alert('Ошибка', 'Не удалось сохранить настройки');
    }
  };

  const testConnection = async () => {
    const manualWsUrl = normalizeServerUrl(wsUrl);
    try {
      if (manualWsUrl) {
        await connection.connect({ ws_url: manualWsUrl });
        Alert.alert('Успешно', `JARVIS доступен: ${manualWsUrl}`);
      } else {
        await connection.connect({ ip: serverIp.trim(), port: String(serverPort || '8765').trim() });
        Alert.alert('Успешно', `JARVIS доступен: ${serverIp}:${serverPort}`);
      }
      setDiagStatus('Подключено');
      setDiagError('');
    } catch (e) {
      const msg = (e && e.message) || 'Ошибка WebSocket';
      setDiagStatus('Ошибка');
      setDiagError(msg);
      Alert.alert('Нет связи', `Не удалось подключиться: ${msg}\n\nПроверьте, что JARVIS запущен на ПК, и при необходимости пересканируйте QR или обновите адрес сервера (быстрый туннель меняется после перезапуска ПК).`);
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
              <Text style={styles.eyebrow}>SYSTEM CONFIG</Text>
              <Text style={common.title}>Настройки</Text>
              <Text style={common.subtitle}>Подключение к компьютеру с J.A.R.V.I.S.</Text>
            </View>
          </View>

          <View style={common.card}>
            <Text style={styles.cardTitle}>Подключение к серверу</Text>

            <Text style={styles.label}>Адрес сервера (wss://… — для интернета)</Text>
            <TextInput
              style={common.input}
              value={wsUrl}
              onChangeText={setWsUrl}
              placeholder="wss://ваш-сервер.trycloudflare.com"
              placeholderTextColor={colors.textDim}
              autoCapitalize="none"
              autoCorrect={false}
              keyboardType="url"
            />
            <Text style={styles.modeDesc}>
              Оставьте пустым для локальной сети по IP. Для постоянного доступа укажите адрес
              именованного Cloudflare Tunnel или Tailscale-сервера.
            </Text>

            <Text style={styles.label}>IP-адрес ПК (локальная сеть)</Text>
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
            <Text style={styles.cardTitle}>Диагностика соединения</Text>
            <Text style={styles.modeDesc}>Статус: {diagStatus}</Text>
            <Text style={styles.modeDesc}>Адрес: {wsUrl || `${serverIp || '—'}:${serverPort || '—'}`}</Text>
            <Text style={styles.modeDesc}>API: {apiUrl || `http://${serverIp || '—'}:${apiPort || '8080'}`}</Text>
            <Text style={styles.modeDesc}>Токен устройства: {hasToken ? 'сохранён' : 'нет (отсканируйте QR)'}</Text>
            {diagError ? <Text style={[styles.modeDesc, { color: colors.danger }]}>Ошибка: {diagError}</Text> : null}
            <View style={styles.diagRow}>
              <TouchableOpacity style={[common.button, common.buttonSecondary, { flex: 1, marginRight: spacing.sm }]} onPress={reconnect}>
                <Text style={common.buttonSecondaryText}>Переподключиться</Text>
              </TouchableOpacity>
              <TouchableOpacity style={[common.button, common.buttonSecondary, { flex: 1 }]} onPress={disconnect}>
                <Text style={common.buttonSecondaryText}>Отключиться</Text>
              </TouchableOpacity>
            </View>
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
              trackColor={{ false: '#182b3c', true: colors.accent }}
              thumbColor={Platform.OS === 'android' ? '#ffffff' : undefined}
            />
          </View>

          <View style={[common.card, styles.switchCard]}>
            <View style={{ flex: 1 }}>
              <Text style={styles.cardTitle}>Системные уведомления</Text>
              <Text style={styles.modeDesc}>
                Показывать ответы J.A.R.V.I.S. обычными Android-уведомлениями.
                По умолчанию ответы отображаются голограммой внутри приложения.
              </Text>
            </View>
            <Switch
              value={nativeNotifications}
              onValueChange={setNativeNotifications}
              trackColor={{ false: '#182b3c', true: colors.accent }}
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
  eyebrow: {
    color: colors.accent,
    fontSize: 9,
    fontWeight: '800',
    letterSpacing: 2,
    marginBottom: 4,
  },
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
  diagRow: { flexDirection: 'row', marginTop: spacing.md },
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
