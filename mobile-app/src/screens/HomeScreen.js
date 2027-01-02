import React, { useState, useEffect, useRef } from 'react';
import {
  View, Text, TextInput, TouchableOpacity, StyleSheet, Alert,
  ScrollView, KeyboardAvoidingView, Platform, ActivityIndicator, PermissionsAndroid,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import Voice from '@react-native-voice/voice';
import AsyncStorage from '@react-native-async-storage/async-storage';
import connection from '../services/connection';
import { colors, common, spacing, radius } from '../theme';

const QUICK = [
  { text: 'Запусти браузер', icon: '🌐' },
  { text: 'Доложи обстановку', icon: '🛰' },
  { text: 'Который час?', icon: '🕐' },
  { text: 'Статус системы', icon: '📊' },
];

export default function HomeScreen({ navigation }) {
  const [command, setCommand] = useState('');
  const [isListening, setIsListening] = useState(false);
  const [response, setResponse] = useState('');
  const [pending, setPending] = useState(false);
  const [isConnected, setIsConnected] = useState(connection.isConnected());
  const [events, setEvents] = useState([]);
  const scrollRef = useRef(null);

  useEffect(() => {
    if (Platform.OS === 'android' && Platform.Version >= 33) {
      PermissionsAndroid.request(PermissionsAndroid.PERMISSIONS.POST_NOTIFICATIONS).catch(() => {});
    }
  }, []);

  useEffect(() => {
    const unsubscribe = connection.addListener((ev) => {
      if (ev.type === 'connected') {
        setIsConnected(true);
      } else if (ev.type === 'disconnected') {
        setIsConnected(false);
      } else if (ev.type === 'command_result') {
        const r = ev.result || {};
        setPending(false);
        setResponse(r.message || (typeof r === 'string' ? r : JSON.stringify(r)));
        setTimeout(() => scrollRef.current && scrollRef.current.scrollToEnd({ animated: true }), 50);
      } else if (ev.type === 'notify') {
        setEvents((prev) => [{ title: ev.title, message: ev.message, ts: ev.timestamp }, ...prev].slice(0, 20));
      }
    });

    Voice.onSpeechStart = () => setIsListening(true);
    Voice.onSpeechEnd = () => setIsListening(false);
    Voice.onSpeechError = () => setIsListening(false);
    Voice.onSpeechResults = (e) => {
      if (e.value && e.value[0]) {
        setCommand(e.value[0]);
        sendCommand(e.value[0]);
      }
    };
    Voice.onSpeechPartialResults = (e) => {
      if (e.value && e.value[0]) setCommand(e.value[0]);
    };

    (async () => {
      try {
        const auto = await AsyncStorage.getItem('autoConnect');
        if (auto === 'false') return;
      } catch (e) { /* ignore */ }
      if (!connection.isConnected()) {
        connection.connect()
          .then(() => setIsConnected(connection.isConnected()))
          .catch(() => {});
      }
    })();

    return () => {
      unsubscribe && unsubscribe();
      Voice.destroy();
    };
  }, []);

  const sendCommand = async (text) => {
    const cmd = (text || '').trim();
    if (!cmd) return;
    if (!connection.isConnected()) {
      Alert.alert('Нет связи', 'Подключитесь к JARVIS на экране «Настройки».');
      return;
    }
    setCommand('');
    setPending(true);
    setResponse('');
    try {
      await connection.sendCommand(cmd);
    } catch (e) {
      setPending(false);
      Alert.alert('Ошибка', e.message);
    }
  };

  const toggleListening = async () => {
    if (isListening) {
      try { await Voice.stop(); } catch (e) { /* ignore */ }
      return;
    }
    try {
      await Voice.start('ru-RU');
    } catch (e) {
      Alert.alert('Голос', 'Не удалось запустить распознавание речи');
    }
  };

  return (
    <SafeAreaView style={common.screen} edges={['top']}>
      <KeyboardAvoidingView
        style={{ flex: 1 }}
        behavior={Platform.OS === 'ios' ? 'padding' : undefined}
      >
        <ScrollView
          ref={scrollRef}
          contentContainerStyle={common.content}
          keyboardShouldPersistTaps="handled"
          showsVerticalScrollIndicator={false}
        >
          {/* Шапка */}
          <View style={common.headerRow}>
            <View>
              <Text style={common.title}>J.A.R.V.I.S.</Text>
              <Text style={common.subtitle}>Голосовой интерфейс</Text>
            </View>
            <View style={styles.statusPill}>
              <View style={[styles.dot, { backgroundColor: isConnected ? colors.success : colors.danger }]} />
              <Text style={styles.statusText}>{isConnected ? 'На связи' : 'Не в сети'}</Text>
            </View>
          </View>

          {/* Ответ / статус */}
          {pending ? (
            <View style={styles.replyCard}>
              <ActivityIndicator color={colors.accent} />
              <Text style={styles.replyText}>Выполняю, Сэр...</Text>
            </View>
          ) : response ? (
            <View style={styles.replyCard}>
              <Text style={styles.replyLabel}>JARVIS</Text>
              <Text style={styles.replyText}>{response}</Text>
            </View>
          ) : null}

          {/* Поле ввода */}
          <View style={styles.inputRow}>
            <TextInput
              style={styles.input}
              placeholder="Скажите: Джарвис, запусти программу..."
              placeholderTextColor={colors.textDim}
              value={command}
              onChangeText={setCommand}
              onSubmitEditing={() => sendCommand(command)}
              returnKeyType="send"
            />
            <TouchableOpacity
              style={[styles.micButton, isListening && styles.micButtonActive]}
              onPress={toggleListening}
              activeOpacity={0.8}
            >
              <Text style={styles.micIcon}>{isListening ? '⏹' : '🎤'}</Text>
            </TouchableOpacity>
            <TouchableOpacity
              style={styles.sendButton}
              onPress={() => sendCommand(command)}
              activeOpacity={0.8}
            >
              <Text style={styles.sendIcon}>➤</Text>
            </TouchableOpacity>
          </View>

          {/* Быстрые команды */}
          <Text style={common.sectionLabel}>Быстрые команды</Text>
          <View style={styles.quickGrid}>
            {QUICK.map((q) => (
              <TouchableOpacity
                key={q.text}
                style={styles.quickButton}
                onPress={() => sendCommand(q.text)}
                activeOpacity={0.75}
              >
                <Text style={styles.quickIcon}>{q.icon}</Text>
                <Text style={styles.quickText}>{q.text}</Text>
              </TouchableOpacity>
            ))}
          </View>

          {/* Доклады */}
          <Text style={common.sectionLabel}>Доклады</Text>
          {events.length === 0 ? (
            <Text style={common.empty}>Пока тихо, Сэр. Доклады появятся здесь.</Text>
          ) : (
            events.map((e, i) => (
              <View key={i} style={common.card}>
                <Text style={styles.eventTitle}>{e.title || 'J.A.R.V.I.S.'}</Text>
                <Text style={styles.eventText}>{e.message}</Text>
              </View>
            ))
          )}

          {/* Ссылка на подключение */}
          <TouchableOpacity
            style={styles.connectLink}
            onPress={() => navigation.navigate('QRScanner')}
          >
            <Text style={styles.connectLinkText}>+ Подключить новое устройство (QR / JSON)</Text>
          </TouchableOpacity>
        </ScrollView>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  statusPill: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: colors.card,
    borderRadius: radius.pill,
    paddingHorizontal: 12,
    paddingVertical: 6,
    borderWidth: 1,
    borderColor: colors.borderSoft,
  },
  dot: { width: 8, height: 8, borderRadius: 4, marginRight: 6 },
  statusText: { color: colors.textMuted, fontSize: 12, fontWeight: '600' },

  replyCard: {
    backgroundColor: colors.card,
    borderRadius: radius.lg,
    borderWidth: 1,
    borderColor: colors.border,
    padding: spacing.lg,
    marginBottom: spacing.md,
  },
  replyLabel: {
    color: colors.accent,
    fontSize: 11,
    fontWeight: '800',
    letterSpacing: 1.5,
    marginBottom: 6,
  },
  replyText: { color: colors.text, fontSize: 16, lineHeight: 22 },

  inputRow: {
    flexDirection: 'row',
    alignItems: 'center',
    marginBottom: spacing.sm,
  },
  input: {
    ...common.input,
    flex: 1,
    marginRight: spacing.sm,
  },
  micButton: {
    width: 46,
    height: 46,
    borderRadius: radius.md,
    backgroundColor: colors.card,
    borderWidth: 1,
    borderColor: colors.borderSoft,
    alignItems: 'center',
    justifyContent: 'center',
    marginRight: spacing.sm,
  },
  micButtonActive: {
    backgroundColor: colors.dangerSoft,
    borderColor: colors.danger,
  },
  micIcon: { fontSize: 20 },
  sendButton: {
    width: 46,
    height: 46,
    borderRadius: radius.md,
    backgroundColor: colors.accent,
    alignItems: 'center',
    justifyContent: 'center',
  },
  sendIcon: { fontSize: 18, color: colors.accentDark, fontWeight: '800' },

  quickGrid: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    justifyContent: 'space-between',
  },
  quickButton: {
    width: '48.5%',
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: colors.card,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: colors.borderSoft,
    paddingVertical: spacing.md,
    paddingHorizontal: spacing.md,
    marginBottom: spacing.sm,
  },
  quickIcon: { fontSize: 16, marginRight: 8 },
  quickText: { color: colors.text, fontSize: 13, fontWeight: '600', flexShrink: 1 },

  eventTitle: { color: colors.accent, fontSize: 12, fontWeight: '700', marginBottom: 4 },
  eventText: { color: colors.text, fontSize: 14 },

  connectLink: { marginTop: spacing.lg, alignItems: 'center', paddingVertical: spacing.md },
  connectLinkText: { color: colors.accent, fontSize: 13, fontWeight: '600' },
});
