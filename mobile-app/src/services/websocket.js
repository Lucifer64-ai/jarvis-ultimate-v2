/**
 * WebSocket-клиент JARVIS с постоянным подключением:
 * - автоматическое переподключение (бесконечно, с backoff);
 * - heartbeat (ping/pong) для контроля соединения;
 * - авторизация по долгоживущему токену устройства;
 * - обработка push-уведомлений (type=notify).
 */
import AsyncStorage from '@react-native-async-storage/async-storage';

export default class WebSocketService {
  constructor(url, options = {}) {
    this.url = url;
    this.ws = null;
    this.onConnect = options.onConnect || null;
    this.onDisconnect = options.onDisconnect || null;
    this.onMessage = options.onMessage || null;
    this.onError = options.onError || null;
    this.onNotify = options.onNotify || null;
    this.reconnectAttempts = 0;
    this.maxReconnectDelay = 30000;
    this.shouldReconnect = true;
    this.authToken = options.token || null;
    this._heartbeatTimer = null;
    this._reconnectTimer = null;
  }

  connect() {
    return new Promise((resolve, reject) => {
      try {
        this.shouldReconnect = true;
        this.ws = new WebSocket(this.url);

        this.ws.onopen = async () => {
          console.log('WebSocket подключен');
          this.reconnectAttempts = 0;
          this._startHeartbeat();
          if (this.onConnect) this.onConnect();

          // Авторизация: токен устройства (постоянный) или QR-токен
          const token = this.authToken || (await AsyncStorage.getItem('device_token'))
            || (await AsyncStorage.getItem('auth_token'));
          if (token) {
            this.send({ type: 'auth', token });
          }
          resolve();
        };

        this.ws.onmessage = async (event) => {
          let data;
          try {
            data = JSON.parse(event.data);
          } catch (e) {
            console.error('Ошибка парсинга сообщения:', e);
            return;
          }
          // Сервер выдаёт долгоживущий токен — сохраняем для будущих подключений
          if (data.type === 'auth_success' && data.device_token) {
            this.authToken = data.device_token;
            await AsyncStorage.setItem('device_token', data.device_token);
          }
          if (data.type === 'notify' && this.onNotify) {
            this.onNotify(data);
          }
          if (this.onMessage) this.onMessage(data);
        };

        this.ws.onclose = () => {
          console.log('WebSocket отключен');
          this._stopHeartbeat();
          if (this.onDisconnect) this.onDisconnect();
          this.attemptReconnect();
        };

        this.ws.onerror = (error) => {
          console.error('WebSocket ошибка:', error);
          if (this.onError) this.onError(error);
          reject(error);
        };
      } catch (e) {
        reject(e);
      }
    });
  }

  _startHeartbeat() {
    this._stopHeartbeat();
    this._heartbeatTimer = setInterval(() => {
      if (this.isConnected()) {
        this.send({ type: 'ping' });
      }
    }, 20000);
  }

  _stopHeartbeat() {
    if (this._heartbeatTimer) {
      clearInterval(this._heartbeatTimer);
      this._heartbeatTimer = null;
    }
  }

  disconnect() {
    this.shouldReconnect = false;
    this._stopHeartbeat();
    if (this._reconnectTimer) {
      clearTimeout(this._reconnectTimer);
      this._reconnectTimer = null;
    }
    if (this.ws) {
      this.ws.onclose = null;
      this.ws.close();
      this.ws = null;
    }
  }

  send(data) {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(data));
      return true;
    }
    console.error('WebSocket не подключен');
    return false;
  }

  attemptReconnect() {
    if (!this.shouldReconnect) return;
    // Бесконечное переподключение с экспоненциальной задержкой (постоянное соединение)
    const delay = Math.min(1000 * Math.pow(2, Math.min(this.reconnectAttempts, 5)),
      this.maxReconnectDelay);
    this.reconnectAttempts++;
    console.log(`Переподключение #${this.reconnectAttempts} через ${delay} мс`);
    this._reconnectTimer = setTimeout(() => {
      this.connect().catch(() => {});
    }, delay);
  }

  isConnected() {
    return this.ws && this.ws.readyState === WebSocket.OPEN;
  }
}
