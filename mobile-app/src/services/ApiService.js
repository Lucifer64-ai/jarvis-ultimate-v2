import AsyncStorage from '@react-native-async-storage/async-storage';

/**
 * HTTP API клиент JARVIS (без сторонних зависимостей — fetch).
 * Базовый адрес берётся из настроек (server_ip + api_port).
 */
async function baseUrl() {
  const ip = (await AsyncStorage.getItem('server_ip')) || '127.0.0.1';
  const port = (await AsyncStorage.getItem('api_port')) || '8080';
  return `http://${ip}:${port}`;
}

async function request(path, options = {}) {
  const url = `${await baseUrl()}${path}`;
  const resp = await fetch(url, options);
  if (!resp.ok) {
    throw new Error(`HTTP ${resp.status}`);
  }
  return resp.json();
}

class ApiService {
  static async login(username, password) {
    return request('/api/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username, password }),
    });
  }

  static async getStatus(token) {
    return request('/api/status', {
      headers: { Authorization: `Bearer ${token}` },
    });
  }

  static async sendCommand(token, command) {
    return request('/api/command', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({ command }),
    });
  }

  static async getTasks(token) {
    return request('/api/tasks', {
      headers: { Authorization: `Bearer ${token}` },
    });
  }

  static async getDevices(token) {
    return request('/api/devices', {
      headers: { Authorization: `Bearer ${token}` },
    });
  }

  static async controlDevice(token, entityId, action) {
    return request('/api/device/control', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({ entity_id: entityId, action }),
    });
  }

  static async getSensors(token) {
    return request('/api/sensors', {
      headers: { Authorization: `Bearer ${token}` },
    });
  }
}

export default ApiService;
