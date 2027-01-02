import React, { useState, useContext } from 'react';
import { View, Text, TextInput, TouchableOpacity, StyleSheet, Alert } from 'react-native';
import { AuthContext } from '../services/AuthContext';

export default function LoginScreen({ navigation }) {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const { login } = useContext(AuthContext);

  const handleLogin = async () => {
    if (!username || !password) {
      Alert.alert('Ошибка', 'Заполните все поля');
      return;
    }

    setLoading(true);
    try {
      const success = await login(username, password);
      if (success) {
        navigation.replace('Home');
      } else {
        Alert.alert('Ошибка', 'Неверные учетные данные');
      }
    } catch (error) {
      Alert.alert('Ошибка', 'Не удалось подключиться к серверу');
    } finally {
      setLoading(false);
    }
  };

  return (
    <View style={styles.container}>
      <View style={styles.card}>
        <Text style={styles.title}>J.A.R.V.I.S</Text>
        <Text style={styles.subtitle}>Mobile Control</Text>

        <TextInput
          style={styles.input}
          placeholder="Username"
          placeholderTextColor="#587a90"
          value={username}
          onChangeText={setUsername}
          autoCapitalize="none"
        />

        <TextInput
          style={styles.input}
          placeholder="Password"
          placeholderTextColor="#587a90"
          value={password}
          onChangeText={setPassword}
          secureTextEntry
        />

        <TouchableOpacity
          style={[styles.button, loading && styles.buttonDisabled]}
          onPress={handleLogin}
          disabled={loading}
        >
          <Text style={styles.buttonText}>
            {loading ? 'Подключение...' : 'Войти'}
          </Text>
        </TouchableOpacity>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#02060c',
    justifyContent: 'center',
    padding: 20,
  },
  card: {
    backgroundColor: '#071523',
    borderRadius: 20,
    padding: 30,
    borderWidth: 2,
    borderColor: '#36e8ff',
  },
  title: {
    fontSize: 36,
    fontWeight: 'bold',
    color: '#36e8ff',
    textAlign: 'center',
    marginBottom: 5,
  },
  subtitle: {
    fontSize: 16,
    color: '#587a90',
    textAlign: 'center',
    marginBottom: 30,
  },
  input: {
    backgroundColor: '#02060c',
    borderRadius: 10,
    padding: 15,
    marginBottom: 15,
    color: '#ecfaff',
    fontSize: 16,
    borderWidth: 1,
    borderColor: 'rgba(84,170,210,0.20)',
  },
  button: {
    backgroundColor: '#36e8ff',
    borderRadius: 10,
    padding: 15,
    alignItems: 'center',
    marginTop: 10,
  },
  buttonDisabled: {
    opacity: 0.5,
  },
  buttonText: {
    color: '#02060c',
    fontSize: 18,
    fontWeight: 'bold',
  },
});
