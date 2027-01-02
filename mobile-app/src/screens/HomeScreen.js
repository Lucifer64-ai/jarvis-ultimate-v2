import React, { useState, useEffect, useRef } from 'react';
import {
  View, Text, TextInput, TouchableOpacity, StyleSheet, Alert,
  ScrollView, KeyboardAvoidingView, Platform, ActivityIndicator,
  useWindowDimensions,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import Voice from '@react-native-voice/voice';
import AsyncStorage from '@react-native-async-storage/async-storage';
import connection from '../services/connection';
import Hologram from '../components/Hologram';
import { colors, common, spacing, radius } from '../theme';

const QUICK = [
  { code: '01', label: 'СТАТУС', text: 'статус системы' },
  { code: '02', label: 'ВРЕМЯ', text: 'который час' },
  { code: '03', label: 'БРАУЗЕР', text: 'запусти браузер' },
  { code: '04', label: 'ОБНОВИСЬ', text: 'обновись' },
];

const MODE_LABEL = {
  idle: 'ОНЛАЙН',
  listening: 'СЛУШАЮ',
  thinking: 'АНАЛИЗ',
  speaking: 'ОТВЕТ',
};

export default function HomeScreen({ navigation }) {
  const { width } = useWindowDimensions();
  const holoSize = Math.min(Math.max(width - 76, 220), 310);
  const [command, setCommand] = useState('');
  const [isListening, setIsListening] = useState(false);
  const [response, setResponse] = useState('');
  const [pending, setPending] = useState(false);
  const [isConnected, setIsConnected] = useState(connection.isConnected());
  const [events, setEvents] = useState([]);
  const [messages, setMessages] = useState([]);
  const [holoMode, setHoloMode] = useState('idle');
  const [pulseKey, setPulseKey] = useState(0);
  const [error, setError] = useState('');
  const scrollRef = useRef(null);
  const modeTimer = useRef(null);
  const pendingRef = useRef(false);

  const scrollToEnd = () => {
    setTimeout(() => {
      if (scrollRef.current && scrollRef.current.scrollToEnd) {
        scrollRef.current.scrollToEnd({ animated: true });
      }
    }, 60);
  };

  const sendCommand = async (text) => {
    const cmd = (text || '').trim();
    if (!cmd) return;
    if (!connection.isConnected()) {
      setError('Нет связи с ПК. Откройте «Настройки» и подключитесь к J.A.R.V.I.S.');
      return;
    }
    setError('');
    setCommand('');
    pendingRef.current = true;
    setPending(true);
    setResponse('');
    setHoloMode('thinking');
    setMessages((prev) => [...prev, { role: 'user', text: cmd, id: `${Date.now()}-u` }].slice(-12));
    scrollToEnd();
    try {
      await connection.sendCommand(cmd);
    } catch (e) {
      pendingRef.current = false;
      setPending(false);
      setHoloMode('idle');
      setError(e.message || 'Не удалось отправить команду');
    }
  };

  useEffect(() => {
    const unsubscribe = connection.addListener((ev) => {
      if (!ev) return;
      if (ev.type === 'connected') {
        setIsConnected(true);
        setError('');
      } else if (ev.type === 'disconnected') {
        setIsConnected(false);
        pendingRef.current = false;
        setPending(false);
        setHoloMode('idle');
      } else if (ev.type === 'command_result') {
        const r = ev.result || {};
        const text = r.message || (typeof r === 'string' ? r : JSON.stringify(r));
        pendingRef.current = false;
        setPending(false);
        setResponse(text);
        setHoloMode('speaking');
        setPulseKey((k) => k + 1);
        setMessages((prev) => [
          ...prev,
          { role: 'jarvis', text, id: `${Date.now()}-j` },
        ].slice(-12));
        if (modeTimer.current) clearTimeout(modeTimer.current);
        modeTimer.current = setTimeout(() => setHoloMode('idle'), 3200);
        scrollToEnd();
      } else if (ev.type === 'notify') {
        setEvents((prev) => [
          { title: ev.title, message: ev.message, ts: ev.timestamp, kind: ev.kind },
          ...prev,
        ].slice(0, 12));
        setPulseKey((k) => k + 1);
      }
    });

    Voice.onSpeechStart = () => {
      setIsListening(true);
      setHoloMode('listening');
    };
    Voice.onSpeechEnd = () => {
      setIsListening(false);
      if (!pendingRef.current) setHoloMode('idle');
    };
    Voice.onSpeechError = () => {
      setIsListening(false);
      if (!pendingRef.current) setHoloMode('idle');
    };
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
      if (modeTimer.current) clearTimeout(modeTimer.current);
      unsubscribe && unsubscribe();
      Voice.destroy();
    };
  }, []);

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

  const modeColor = holoMode === 'thinking'
    ? colors.orange
    : holoMode === 'listening'
      ? colors.success
      : colors.accent;

  return (
    <SafeAreaView style={common.screen} edges={['top']}>
      <View pointerEvents="none" style={styles.bgLayer}>
        <View style={styles.bgGlowOne} />
        <View style={styles.bgGlowTwo} />
      </View>
      <KeyboardAvoidingView
        style={{ flex: 1 }}
        behavior={Platform.OS === 'ios' ? 'padding' : undefined}
      >
        <ScrollView
          ref={scrollRef}
          contentContainerStyle={styles.content}
          keyboardShouldPersistTaps="handled"
          showsVerticalScrollIndicator={false}
        >
          {/* Шапка */}
          <View style={styles.header}>
            <View style={styles.brandRow}>
              <View style={styles.brandMark}>
                <View style={styles.brandMarkInner} />
              </View>
              <View>
                <Text style={styles.brandTitle}>J.A.R.V.I.S.</Text>
                <Text style={styles.brandSub}>NEURAL MOBILE INTERFACE</Text>
              </View>
            </View>
            <View style={[styles.statusPill, { borderColor: isConnected ? colors.border : 'rgba(255,93,120,0.4)' }]}>
              <View style={[styles.dot, { backgroundColor: isConnected ? colors.success : colors.danger }]} />
              <Text style={styles.statusText}>{isConnected ? 'НА СВЯЗИ' : 'НЕТ СВЯЗИ'}</Text>
            </View>
          </View>

          {/* Голограмма */}
          <View style={styles.holoSection}>
            <View style={styles.holoAura} />
            <Hologram size={holoSize} mode={holoMode} pulseKey={pulseKey} />
            <View style={styles.holoCaptionRow}>
              <View style={[styles.holoDot, { backgroundColor: modeColor }]} />
              <Text style={[styles.holoState, { color: modeColor }]}>
                {pending ? 'ОБРАБОТКА ЗАПРОСА' : MODE_LABEL[holoMode] || 'ОНЛАЙН'}
              </Text>
            </View>
            <Text style={styles.holoHint}>J.A.R.V.I.S. // HOLOGRAPHIC CORE</Text>
          </View>

          {/* Ответ / передача */}
          <View style={styles.transmission}>
            <View style={styles.transmissionHead}>
              <Text style={styles.transmissionLabel}>ПЕРЕДАЧА J.A.R.V.I.S.</Text>
              <View style={styles.transmissionLine} />
              <Text style={styles.transmissionCode}>{pending ? '···' : 'LIVE'}</Text>
            </View>
            {pending ? (
              <View style={styles.pendingRow}>
                <ActivityIndicator color={colors.accent} size="small" />
                <Text style={styles.pendingText}>Выполняю, Сэр…</Text>
              </View>
            ) : response ? (
              <Text style={styles.responseText}>{response}</Text>
            ) : (
              <Text style={styles.idleText}>Готов к команде. Нажмите МИК или напишите сообщение ниже.</Text>
            )}
          </View>

          {error ? (
            <View style={styles.errorBox}>
              <Text style={styles.errorText}>{error}</Text>
            </View>
          ) : null}

          {/* Ввод */}
          <View style={styles.inputPanel}>
            <Text style={styles.inputPrompt}>›</Text>
            <TextInput
              style={styles.input}
              placeholder="Скажите: Джарвис, запусти программу…"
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
              <Text style={[styles.micText, isListening && { color: colors.success }]}>
                {isListening ? 'СТОП' : 'МИК'}
              </Text>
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
                key={q.code}
                style={styles.quickButton}
                onPress={() => sendCommand(q.text)}
                activeOpacity={0.75}
              >
                <Text style={styles.quickCode}>{q.code}</Text>
                <Text style={styles.quickText}>{q.label}</Text>
              </TouchableOpacity>
            ))}
          </View>

          {/* Лента диалога */}
          {messages.length > 0 ? (
            <>
              <Text style={common.sectionLabel}>Лента диалога</Text>
              {messages.map((m) => (
                <View
                  key={m.id}
                  style={[
                    styles.bubble,
                    m.role === 'user' ? styles.bubbleUser : styles.bubbleJarvis,
                  ]}
                >
                  <Text style={styles.bubbleRole}>
                    {m.role === 'user' ? 'ВЫ' : 'J.A.R.V.I.S.'}
                  </Text>
                  <Text style={styles.bubbleText}>{m.text}</Text>
                </View>
              ))}
            </>
          ) : null}

          {/* Доклады */}
          {events.length > 0 ? (
            <>
              <Text style={common.sectionLabel}>События</Text>
              {events.slice(0, 6).map((e, i) => (
                <View key={`${e.ts || i}-${i}`} style={styles.eventCard}>
                  <View style={styles.eventHead}>
                    <Text style={styles.eventTitle}>{e.title || 'J.A.R.V.I.S.'}</Text>
                    <Text style={styles.eventKind}>{String(e.kind || 'EVENT').toUpperCase()}</Text>
                  </View>
                  <Text style={styles.eventText}>{e.message}</Text>
                </View>
              ))}
            </>
          ) : null}

          {/* Подключение */}
          <TouchableOpacity
            style={styles.connectLink}
            onPress={() => navigation.navigate('QRScanner')}
            activeOpacity={0.8}
          >
            <Text style={styles.connectLinkText}>ПОДКЛЮЧИТЬ УСТРОЙСТВО · QR / JSON</Text>
          </TouchableOpacity>
        </ScrollView>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  content: {
    paddingHorizontal: spacing.lg,
    paddingTop: spacing.md,
    paddingBottom: spacing.xxl * 2,
  },
  bgLayer: {
    ...StyleSheet.absoluteFillObject,
    overflow: 'hidden',
  },
  bgGlowOne: {
    position: 'absolute',
    top: -120,
    right: -120,
    width: 320,
    height: 320,
    borderRadius: 160,
    backgroundColor: 'rgba(0, 170, 230, 0.08)',
  },
  bgGlowTwo: {
    position: 'absolute',
    top: 240,
    left: -150,
    width: 340,
    height: 340,
    borderRadius: 170,
    backgroundColor: 'rgba(0, 230, 255, 0.045)',
  },
  header: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginBottom: spacing.sm,
  },
  brandRow: {
    flexDirection: 'row',
    alignItems: 'center',
  },
  brandMark: {
    width: 34,
    height: 34,
    borderRadius: 17,
    borderWidth: 1.2,
    borderColor: colors.accent,
    alignItems: 'center',
    justifyContent: 'center',
    marginRight: spacing.sm,
    backgroundColor: 'rgba(54,232,255,0.08)',
  },
  brandMarkInner: {
    width: 10,
    height: 10,
    borderRadius: 5,
    backgroundColor: colors.accent,
  },
  brandTitle: {
    color: colors.text,
    fontSize: 19,
    fontWeight: '800',
    letterSpacing: 3,
  },
  brandSub: {
    color: colors.textDim,
    fontSize: 8,
    letterSpacing: 1.5,
    marginTop: 1,
  },
  statusPill: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: colors.glass,
    borderRadius: radius.pill,
    paddingHorizontal: 10,
    paddingVertical: 5,
    borderWidth: 1,
  },
  dot: { width: 6, height: 6, borderRadius: 3, marginRight: 5 },
  statusText: { color: colors.textMuted, fontSize: 9, fontWeight: '800', letterSpacing: 1 },

  holoSection: {
    alignItems: 'center',
    justifyContent: 'center',
    paddingVertical: spacing.sm,
  },
  holoAura: {
    position: 'absolute',
    width: 260,
    height: 260,
    borderRadius: 130,
    backgroundColor: 'rgba(0, 190, 240, 0.045)',
  },
  holoCaptionRow: {
    flexDirection: 'row',
    alignItems: 'center',
    marginTop: spacing.xs,
  },
  holoDot: {
    width: 6,
    height: 6,
    borderRadius: 3,
    marginRight: 6,
  },
  holoState: {
    fontSize: 11,
    fontWeight: '800',
    letterSpacing: 2.5,
  },
  holoHint: {
    color: colors.textDim,
    fontSize: 8,
    letterSpacing: 2,
    marginTop: 4,
  },

  transmission: {
    backgroundColor: colors.glassStrong,
    borderRadius: radius.lg,
    borderWidth: 1,
    borderColor: colors.border,
    padding: spacing.lg,
    marginTop: spacing.sm,
    marginBottom: spacing.md,
  },
  transmissionHead: {
    flexDirection: 'row',
    alignItems: 'center',
    marginBottom: spacing.sm,
  },
  transmissionLabel: {
    color: colors.accent,
    fontSize: 9,
    fontWeight: '800',
    letterSpacing: 1.6,
  },
  transmissionCode: {
    color: colors.orange,
    fontSize: 9,
    fontWeight: '800',
    letterSpacing: 1.2,
  },
  transmissionLine: {
    flex: 1,
    height: 1,
    backgroundColor: colors.borderSoft,
    marginHorizontal: spacing.sm,
  },
  pendingRow: {
    flexDirection: 'row',
    alignItems: 'center',
  },
  pendingText: {
    color: colors.textMuted,
    fontSize: 14,
    marginLeft: spacing.sm,
  },
  responseText: {
    color: colors.text,
    fontSize: 15,
    lineHeight: 22,
  },
  idleText: {
    color: colors.textDim,
    fontSize: 13,
    lineHeight: 19,
  },
  errorBox: {
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: 'rgba(255,93,120,0.45)',
    backgroundColor: colors.dangerSoft,
    padding: spacing.md,
    marginBottom: spacing.md,
  },
  errorText: {
    color: '#ffb3c0',
    fontSize: 12,
    lineHeight: 17,
  },

  inputPanel: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: colors.input,
    borderRadius: radius.lg,
    borderWidth: 1,
    borderColor: colors.border,
    paddingLeft: spacing.md,
    paddingRight: 6,
    paddingVertical: 6,
  },
  inputPrompt: {
    color: colors.accent,
    fontSize: 20,
    fontWeight: '800',
    marginRight: 6,
  },
  input: {
    flex: 1,
    color: colors.text,
    fontSize: 14,
    paddingVertical: 7,
    paddingHorizontal: 0,
  },
  micButton: {
    minWidth: 46,
    height: 40,
    borderRadius: radius.md,
    backgroundColor: 'rgba(54,232,255,0.08)',
    borderWidth: 1,
    borderColor: colors.borderSoft,
    alignItems: 'center',
    justifyContent: 'center',
    marginRight: 6,
    paddingHorizontal: 6,
  },
  micButtonActive: {
    backgroundColor: colors.successSoft,
    borderColor: colors.success,
  },
  micText: {
    color: colors.accent,
    fontSize: 9,
    fontWeight: '800',
    letterSpacing: 0.8,
  },
  sendButton: {
    width: 42,
    height: 42,
    borderRadius: radius.md,
    backgroundColor: colors.accent,
    alignItems: 'center',
    justifyContent: 'center',
  },
  sendIcon: { fontSize: 16, color: colors.accentDark, fontWeight: '800' },

  quickGrid: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    justifyContent: 'space-between',
  },
  quickButton: {
    width: '48.5%',
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: colors.glass,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: colors.borderSoft,
    paddingVertical: 12,
    paddingHorizontal: spacing.md,
    marginBottom: spacing.sm,
  },
  quickCode: {
    color: colors.orange,
    fontSize: 9,
    fontWeight: '800',
    letterSpacing: 1,
    marginRight: 8,
  },
  quickText: {
    color: colors.text,
    fontSize: 11,
    fontWeight: '800',
    letterSpacing: 1.2,
  },

  bubble: {
    borderRadius: radius.lg,
    padding: spacing.md,
    marginBottom: spacing.sm,
    maxWidth: '92%',
  },
  bubbleUser: {
    alignSelf: 'flex-end',
    backgroundColor: 'rgba(10, 52, 78, 0.78)',
    borderWidth: 1,
    borderColor: 'rgba(54,232,255,0.22)',
  },
  bubbleJarvis: {
    alignSelf: 'flex-start',
    backgroundColor: colors.glass,
    borderWidth: 1,
    borderColor: colors.borderSoft,
  },
  bubbleRole: {
    color: colors.accent,
    fontSize: 8,
    fontWeight: '800',
    letterSpacing: 1.4,
    marginBottom: 4,
  },
  bubbleText: {
    color: colors.text,
    fontSize: 13,
    lineHeight: 19,
  },

  eventCard: {
    backgroundColor: colors.glass,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: colors.borderSoft,
    padding: spacing.md,
    marginBottom: spacing.sm,
  },
  eventHead: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    marginBottom: 4,
  },
  eventTitle: {
    color: colors.accent,
    fontSize: 10,
    fontWeight: '800',
    letterSpacing: 1.2,
  },
  eventKind: {
    color: colors.orange,
    fontSize: 8,
    fontWeight: '800',
    letterSpacing: 1,
  },
  eventText: {
    color: colors.textMuted,
    fontSize: 13,
    lineHeight: 18,
  },

  connectLink: {
    marginTop: spacing.lg,
    alignItems: 'center',
    paddingVertical: spacing.md,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: colors.borderSoft,
    backgroundColor: 'rgba(7,21,35,0.55)',
  },
  connectLinkText: {
    color: colors.accent,
    fontSize: 10,
    fontWeight: '800',
    letterSpacing: 1.4,
  },
});
