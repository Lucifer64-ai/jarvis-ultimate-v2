/**
 * WebSocket-клиент JARVIS с постоянным подключением:
 * - автоматическое переподключение (бесконечно, с backoff);
 * - heartbeat (ping/pong) для контроля соединения;
 * - авторизация по долгоживущему токену устройства или QR-токену;
 * - Steam Guard-подтверждение нового устройства на компьютере (auth_pending -> auth_success);
 * - обработка push-уведомлений (type=notify).
 */
import AsyncStorage from '@react-native-async-storage/async-storage';
import { explainConnectionError } from './errors';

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
    this._authTimer = null;
    this._authed = false;
  }

  connect() {
    return new Promise((resolve, reject) => {
      let settled = false;
      this._authed = false;
      const settleOk = () => {
        if (!settled) {
          settled = true;
          this._clearAuthTimer();
          resolve();
        }
      };
      const settleErr = (err) => {
        if (!settled) {
          settled = true;
          this._clearAuthTimer();
          reject(err instanceof Error ? err : new Error(String(err || 'Ошибка подключения')));
        }
      };

      try {
        this.shouldReconnect = true;
        this.ws = new WebSocket(this.url);

        this.ws.onopen = async () => {
          console.log('WebSocket подключен (ожидание авторизации)');
          this._startHeartbeat();

          const token = this.authToken
            || (await AsyncStorage.getItem('device_token'))
            || (await AsyncStorage.getItem('auth_token'));
          if (!token) {
            this.shouldReconnect = false;
            settleErr(new Error('Нет токена устройства — отсканируйте QR-код JARVIS'));
            try { this.ws.close(); } catch (e) { /* ignore */ }
            return;
          }
          // Ждём ответ сервера на авторизацию (до 3 минут — пользователь подтверждает на ПК)
          this._authTimer = setTimeout(() => {
            settleErr(new Error('JARVIS не ответил на запрос авторизации (таймаут)'));
            this.attemptReconnect();
          }, 180000);
          this.send({ type: 'auth', token });
        };

        this.ws.onmessage = async (event) => {
          let data;
          try {
            data = JSON.parse(event.data);
          } catch (e) {
            console.error('Ошибка парсинга сообщения:', e);
            return;
          }

          if (data.type === 'auth_pending') {
            if (this.onMessage) this.onMessage(data);
            return;
          }
          if (data.type === 'auth_success') {
            if (data.device_token) {
              this.authToken = data.device_token;
              await AsyncStorage.setItem('device_token', data.device_token);
            }
            if (!this._authed) {
              this._authed = true;
              this.reconnectAttempts = 0;
              if (this.onConnect) this.onConnect();
            }
            settleOk();
            if (this.onMessage) this.onMessage(data);
            return;
          }
          if (data.type === 'auth_error' || data.type === 'auth_denied') {
            this.shouldReconnect = false;
            settleErr(new Error(data.message || 'Авторизация отклонена'));
            try { this.ws.close(); } catch (e) { /* ignore */ }
            if (this.onMessage) this.onMessage(data);
            return;
          }

          if (data.type === 'notify' && this.onNotify) {
            this.onNotify(data);
          }
          if (this.onMessage) this.onMessage(data);
        };

        this.ws.onclose = () => {
          console.log('WebSocket отключен');
          const wasAuthed = this._authed;
          this._authed = false;
          this._stopHeartbeat();
          if (wasAuthed && this.onDisconnect) this.onDisconnect();
          settleErr(new Error('Соединение закрыто до завершения авторизации'));
          this.attemptReconnect();
        };

        this.ws.onerror = (error) => {
          console.error('WebSocket ошибка:', error);
          const raw = (error && error.message) ? error.message : 'Ошибка WebSocket';
          const explained = explainConnectionError(raw);
          if (this.onError) this.onError({ ...(error || {}), message: explained });
          settleErr(new Error(explained));
        };
      } catch (e) {
        reject(e);
      }
    });
  }

  _clearAuthTimer() {
    if (this._authTimer) {
      clearTimeout(this._authTimer);
      this._authTimer = null;
    }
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
    this._clearAuthTimer();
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
    return Boolean(this._authed && this.ws && this.ws.readyState === WebSocket.OPEN);
  }
}
