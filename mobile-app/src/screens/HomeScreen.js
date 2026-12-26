import React, { useState, useEffect } from 'react';
import { View, Text, TextInput, TouchableOpacity, StyleSheet, Alert, ScrollView } from 'react-native';
import Voice from '@react-native-voice/voice';
import connection from '../services/connection';

export default function HomeScreen({ navigation }) {
  const [command, setCommand] = useState('');
  const [isListening, setIsListening] = useState(false);
  const [response, setResponse] = useState('');
  const [isConnected, setIsConnected] = useState(false);
  const [events, setEvents] = useState([]);

  useEffect(() => {
    const unsubscribe = connection.addListener((ev) => {
      if (ev.type === 'connected') setIsConnected(true);
      else if (ev.type === 'disconnected') setIsConnected(false);
      else if (ev.type === 'command_result') {
        const r = ev.result || {};
        setResponse(r.message || JSON.stringify(r));
      } else if (ev.type === 'notify') {
        setEvents((prev) => [{ title: ev.title, message: ev.message, ts: ev.timestamp }, ...prev].slice(0, 10));
      }
    });

    Voice.onSpeechStart = () => setIsListening(true);
    Voice.onSpeechEnd = () => setIsListening(false);
    Voice.onSpeechResults = (e) => {
      if (e.value && e.value[0]) {
        setCommand(e.value[0]);
        sendCommand(e.value[0]);
      }
    };

    // Постоянное подключение к JARVIS
    connection.connect()
      .then(() => setIsConnected(connection.isConnected()))
      .catch((e) => console.log('connect failed:', e && e.message));

    return () => {
      unsubscribe && unsubscribe();
      Voice.destroy();
      // соединение НЕ рвём при переходе между экранами — оно постоянное
    };
  }, []);

  const sendCommand = async (text) => {
    const cmd = (text || '').trim();
    if (!cmd) return;
    if (!connection.isConnected()) {
      Alert.alert('Ошибка', 'Нет подключения к JARVIS. Открывайте экран настроек для подключения.');
      return;
    }
    setResponse('Выполняю, Сэр...');
    try {
      await connection.sendCommand(cmd);
    } catch (e) {
      Alert.alert('Ошибка', e.message);
    }
  };

  const startListening = async () => {
    try {
      await Voice.start('ru-RU');
    } catch (e) {
      Alert.alert('Ошибка', 'Не удалось запустить голосовое распознавание');
    }
  };

  const stopListening = async () => {
    try { await Voice.stop(); } catch (e) { /* ignore */ }
  };

  const quick = [
    { text: 'Запусти браузер' },
    { text: 'Который час?' },
    { text: 'Доложи обстановку' },
    { text: 'Статус системы' },
  ];

  return (
    <ScrollView style={styles.container}>
      <View style={styles.statusBar}>
        <View style={[styles.statusDot, { backgroundColor: isConnected ? '#00ff7f' : '#ff3b30' }]} />
        <Text style={styles.statusText}>{isConnected ? 'Подключено (постоянно)' : 'Нет связи'}</Text>
        <TouchableOpacity style={styles.linkBtn} onPress={() => navigation.navigate('Settings')}>
          <Text style={styles.linkBtnText}>⚙️</Text>
        </TouchableOpacity>
      </View>

      {response ? (
        <View style={styles.responseBox}>
          <Text style={styles.responseLabel}>JARVIS:</Text>
          <Text style={styles.responseText}>{response}</Text>
        </View>
      ) : null}

      <View style={styles.inputContainer}>
        <TextInput
          style={styles.input}
          placeholder="Скажите: Джарвис, запусти программу..."
          placeholderTextColor="#666"
          value={command}
          onChangeText={setCommand}
          onSubmitEditing={() => sendCommand(command)}
        />
        <TouchableOpacity style={styles.voiceButton} onPress={isListening ? stopListening : startListening}>
          <Text style={styles.voiceButtonText}>🎤</Text>
        </TouchableOpacity>
      </View>

      <View style={styles.quickCommands}>
        {quick.map((c, i) => (
          <TouchableOpacity key={i} style={styles.commandButton} onPress={() => sendCommand(c.text)}>
            <Text style={styles.commandText}>{c.text}</Text>
          </TouchableOpacity>
        ))}
      </View>

      {events.length > 0 ? (
        <View style={styles.eventsBox}>
          <Text style={styles.sectionTitle}>Доклады</Text>
          {events.map((e, i) => (
            <View key={i} style={styles.eventItem}>
              <Text style={styles.eventTitle}>{e.title}</Text>
              <Text style={styles.eventMessage}>{e.message}</Text>
            </View>
          ))}
        </View>
      ) : null}

      <View style={styles.navButtons}>
        <TouchableOpacity style={styles.navButton} onPress={() => navigation.navigate('Tasks')}>
          <Text style={styles.navButtonText}>🗂 Задачи</Text>
        </TouchableOpacity>
        <TouchableOpacity style={styles.navButton} onPress={() => navigation.navigate('Log')}>
          <Text style={styles.navButtonText}>📝 Лог</Text>
        </TouchableOpacity>
        <TouchableOpacity style={styles.navButton} onPress={() => navigation.navigate('Settings')}>
          <Text style={styles.navButtonText}>⚙️ Настройки</Text>
        </TouchableOpacity>
      </View>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#0f0f1e', padding: 20 },
  statusBar: { flexDirection: 'row', alignItems: 'center', marginBottom: 15 },
  statusDot: { width: 12, height: 12, borderRadius: 6, marginRight: 8 },
  statusText: { color: '#ccc', flex: 1 },
  linkBtn: { padding: 6 },
  linkBtnText: { fontSize: 20 },
  responseBox: { backgroundColor: '#1a1a2e', borderRadius: 10, padding: 15, marginBottom: 15, borderLeftWidth: 3, borderLeftColor: '#00d4ff' },
  responseLabel: { color: '#00d4ff', fontWeight: 'bold', marginBottom: 6 },
  responseText: { color: '#fff', fontSize: 15 },
  inputContainer: { flexDirection: 'row', marginBottom: 15 },
  input: { flex: 1, backgroundColor: '#1a1a2e', borderRadius: 10, padding: 12, color: '#fff' },
  voiceButton: { justifyContent: 'center', padding: 12, marginLeft: 8, backgroundColor: '#1a1a2e', borderRadius: 10 },
  voiceButtonText: { fontSize: 20 },
  quickCommands: { flexDirection: 'row', flexWrap: 'wrap', marginBottom: 15 },
  commandButton: { backgroundColor: '#1a1a2e', borderRadius: 8, padding: 10, margin: 4 },
  commandText: { color: '#00d4ff', fontSize: 13 },
  eventsBox: { backgroundColor: '#1a1a2e', borderRadius: 10, padding: 12, marginBottom: 15 },
  sectionTitle: { color: '#00d4ff', fontWeight: 'bold', marginBottom: 8 },
  eventItem: { borderBottomWidth: 1, borderBottomColor: '#2a2a4e', paddingVertical: 6 },
  eventTitle: { color: '#00d4ff', fontSize: 12, fontWeight: 'bold' },
  eventMessage: { color: '#ddd', fontSize: 13 },
  navButtons: { flexDirection: 'row', justifyContent: 'space-between' },
  navButton: { backgroundColor: '#1a1a2e', borderRadius: 10, padding: 12, flex: 1, marginHorizontal: 4, alignItems: 'center' },
  navButtonText: { color: '#00d4ff', fontWeight: 'bold' },
});
