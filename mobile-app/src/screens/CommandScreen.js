import React, { useContext, useState } from 'react';
import { View, Text, TextInput, TouchableOpacity, StyleSheet, ScrollView, Alert } from 'react-native';
import { colors, spacing, radius } from '../theme';
import { AuthContext } from '../services/AuthContext';
import ApiService from '../services/ApiService';

export default function CommandScreen() {
  const { token } = useContext(AuthContext);
  const [command, setCommand] = useState('');
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);

  const sendCommand = async () => {
    if (!command.trim()) {
      Alert.alert('Ошибка', 'Введите команду');
      return;
    }

    setLoading(true);
    try {
      const data = await ApiService.sendCommand(token, command);
      setResult(data);
    } catch (error) {
      Alert.alert('Ошибка', 'Не удалось выполнить команду');
    } finally {
      setLoading(false);
    }
  };

  const quickCommands = [
    'Который час?',
    'Какая погода?',
    'Статус системы',
    'Открой YouTube',
    'Включи свет',
  ];

  return (
    <View style={styles.container}>
      <ScrollView>
        <View style={styles.inputCard}>
          <TextInput
            style={styles.input}
            placeholder="Введите команду..."
            placeholderTextColor="#666"
            value={command}
            onChangeText={setCommand}
            multiline
          />
          <TouchableOpacity
            style={[styles.sendButton, loading && styles.sendButtonDisabled]}
            onPress={sendCommand}
            disabled={loading}
          >
            <Text style={styles.sendButtonText}>
              {loading ? 'Выполнение...' : 'Отправить'}
            </Text>
          </TouchableOpacity>
        </View>

        <View style={styles.quickCommands}>
          <Text style={styles.sectionTitle}>Быстрые команды</Text>
          {quickCommands.map((cmd, index) => (
            <TouchableOpacity
              key={index}
              style={styles.quickButton}
              onPress={() => setCommand(cmd)}
            >
              <Text style={styles.quickButtonText}>{cmd}</Text>
            </TouchableOpacity>
          ))}
        </View>

        {result && (
          <View style={styles.resultCard}>
            <Text style={styles.sectionTitle}>Результат</Text>
            <Text style={styles.resultText}>
              {JSON.stringify(result, null, 2)}
            </Text>
          </View>
        )}
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#02060c',
    padding: 20,
  },
  inputCard: {
    backgroundColor: '#071523',
    borderRadius: 15,
    padding: 15,
    marginBottom: 20,
    borderWidth: 1,
    borderColor: '#36e8ff',
  },
  input: {
    backgroundColor: '#02060c',
    borderRadius: 10,
    padding: 15,
    color: '#ecfaff',
    fontSize: 16,
    minHeight: 100,
    textAlignVertical: 'top',
    marginBottom: 10,
  },
  sendButton: {
    backgroundColor: '#36e8ff',
    borderRadius: 10,
    padding: 15,
    alignItems: 'center',
  },
  sendButtonDisabled: {
    opacity: 0.5,
  },
  sendButtonText: {
    color: '#02060c',
    fontSize: 16,
    fontWeight: 'bold',
  },
  quickCommands: {
    marginBottom: 20,
  },
  sectionTitle: {
    fontSize: 18,
    fontWeight: 'bold',
    color: '#36e8ff',
    marginBottom: 10,
  },
  quickButton: {
    backgroundColor: '#071523',
    borderRadius: 10,
    padding: 12,
    marginBottom: 8,
    borderWidth: 1,
    borderColor: 'rgba(84,170,210,0.16)',
  },
  quickButtonText: {
    color: '#ecfaff',
    fontSize: 14,
  },
  resultCard: {
    backgroundColor: '#071523',
    borderRadius: 15,
    padding: 15,
    borderWidth: 1,
    borderColor: '#4dffb8',
  },
  resultText: {
    color: '#ecfaff',
    fontSize: 12,
    fontFamily: 'monospace',
  },
});
