/**
 * Постоянное подключение к JARVIS (синглтон).
 * - переподключается автоматически (WebSocketService);
 * - локальные Android-уведомления на push-события (доклад о запуске);
 * - foreground-сервис, пока приложение на связи;
 * - хранит историю событий/докладов.
 */
import { NativeModules, Platform, AppState } from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import WebSocketService from './websocket';

const Native = Platform.OS === 'android' ? NativeModules.JarvisNative : null;

class ConnectionService {
  constructor() {
    this.ws = null;
    this.listeners = new Set();
    this.connected = false;
    this.lastMessage = null;
    this.events = [];
    this._appState = AppState.currentState || 'active';
    this._appStateSub = AppState.addEventListener('change', (state) => {
      this._appState = state;
      this._syncForegroundService();
    });
  }

  _syncForegroundService() {
    if (!this.connected || !Native) return;
    try {
      if (this._appState === 'active') {
        // Пока приложение открыто, постоянное уведомление не показываем.
        if (Native.stopConnectionService) Native.stopConnectionService().catch(() => {});
      } else if (Native.startConnectionService) {
        Native.startConnectionService('J.A.R.V.I.S. — соединение активно').catch(() => {});
      }
    } catch (e) { /* ignore */ }
  }

  addListener(fn) {
    this.listeners.add(fn);
    return () => this.listeners.delete(fn);
  }

  _emit(event) {
    this.events.unshift({ ...event, timestamp: event.timestamp || new Date().toISOString() });
    if (this.events.length > 200) this.events = this.events.slice(0, 200);
    this.listeners.forEach((fn) => {
      try { fn(event); } catch (e) { /* ignore */ }
    });
  }

  async getSettings() {
    const ip = await AsyncStorage.getItem('server_ip');
    const port = await AsyncStorage.getItem('server_port');
    const tls = await AsyncStorage.getItem('server_tls');
    const ws_url = await AsyncStorage.getItem('ws_url');
    const api_url = await AsyncStorage.getItem('api_url');
    const token = (await AsyncStorage.getItem('device_token'))
      || (await AsyncStorage.getItem('auth_token'));
    return { ip, port, tls: tls === 'true', token, ws_url: ws_url || '', api_url: api_url || '' };
  }

  async connect(override = {}) {
    const cfg = { ...(await this.getSettings()), ...override };
    const hasWsUrl = typeof cfg.ws_url === 'string' && /^wss?:\/\//.test(cfg.ws_url);
    if (!hasWsUrl && (!cfg.ip || !cfg.port)) {
      throw new Error('Не настроено подключение: отсканируйте QR-код JARVIS');
    }
    if (this.ws) this.ws.disconnect();

    const url = hasWsUrl ? cfg.ws_url : `${cfg.tls ? 'wss' : 'ws'}://${cfg.ip}:${cfg.port}`;
    this.ws = new WebSocketService(url, {
      token: cfg.token,
      onConnect: () => {
        this.connected = true;
        this._emit({ type: 'connected' });
        this._syncForegroundService();
      },
      onDisconnect: () => {
        this.connected = false;
        this._emit({ type: 'disconnected' });
      },
      onError: (e) => {
        const msg = (e && e.message) ? e.message : 'Ошибка WebSocket';
        this._emit({ type: 'error', message: msg });
      },
      onMessage: (data) => {
        this.lastMessage = data;
        if (data.type === 'auth_pending') {
          const code = data.code ? `Код: ${data.code}` : '';
          this._showNotification({
            title: 'JARVIS — подтверждение входа',
            message: `Подтвердите подключение на компьютере JARVIS.\n${code}`.trim(),
            kind: 'auth',
          }, { native: true });
        } else if (data.type === 'auth_error' || data.type === 'auth_denied') {
          this._showNotification({
            title: 'JARVIS — доступ отклонён',
            message: data.message || 'Подключение отклонено на компьютере',
            kind: 'error',
          }, { native: true });
        }
        // События подключения не дублируем
        if (data.type !== 'welcome') this._emit(data);
      },
      onNotify: (data) => this._showNotification(data),
    });
    await this.ws.connect();
    return this.ws;
  }

  _showNotification(data, opts = {}) {
    const title = data.title || 'J.A.R.V.I.S.';
    const message = data.message || '';
    // Ответы J.A.R.V.I.S. по умолчанию показываются голограммой/лентой внутри
    // приложения. Системные Android-уведомления — только если пользователь
    // включил их в настройках (или это подтверждение входа Steam Guard).
    const authNative = opts.native === true && data.kind === 'auth';
    if (Native && Native.showNotification) {
      if (authNative) {
        Native.showNotification(String(title), String(message)).catch(() => {});
      } else {
        AsyncStorage.getItem('nativeNotifications')
          .then((v) => {
            if (v === 'true') {
              Native.showNotification(String(title), String(message)).catch(() => {});
            }
          })
          .catch(() => {});
      }
    }
    this._emit({ type: 'notify', title, message, kind: data.kind, data: data.data });
  }

  disconnect() {
    if (this.ws) this.ws.disconnect();
    this.ws = null;
    this.connected = false;
    if (Native && Native.stopConnectionService) {
      Native.stopConnectionService().catch(() => {});
    }
  }

  send(data) {
    if (this.ws && this.ws.isConnected()) {
      return this.ws.send(data);
    }
    return false;
  }

  async sendCommand(text) {
    if (!this.ws || !this.ws.isConnected()) {
      throw new Error('Нет подключения к JARVIS');
    }
    if (!this.ws.authToken) {
      const token = await AsyncStorage.getItem('device_token')
        || await AsyncStorage.getItem('auth_token');
      if (token) this.ws.send({ type: 'auth', token });
    }
    this.ws.send({ type: 'command', text });
    return true;
  }

  async getTasks(limit = 50) {
    const cfg = await this.getSettings();
    let base = '';
    if (cfg.api_url) {
      base = String(cfg.api_url).replace(/\/$/, '');
    } else {
      if (!cfg.ip || !cfg.port) return [];
      const apiPort = (await AsyncStorage.getItem('api_port')) || '8080';
      base = `http://${cfg.ip}:${apiPort}`;
    }
    const token = cfg.token || '';
    // HTTP API /api/tasks (порт 8080) — если WS недоступен
    try {
      const resp = await fetch(`${base}/api/tasks?limit=${limit}`, {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      if (!resp.ok) return [];
      const data = await resp.json();
      return data.tasks || [];
    } catch (e) {
      return [];
    }
  }

  isConnected() {
    return this.ws ? this.ws.isConnected() : false;
  }
}

export default new ConnectionService();
