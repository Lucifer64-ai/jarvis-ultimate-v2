import React, { useEffect, useState } from 'react';
import { View, Text, FlatList, StyleSheet, TouchableOpacity } from 'react-native';
import connection from '../services/connection';

/**
 * Лог команд и ответов (в реальном времени через постоянное подключение).
 */
export default function LogScreen() {
  const [logs, setLogs] = useState([]);

  useEffect(() => {
    const unsubscribe = connection.addListener((ev) => {
      if (ev.type === 'command_result') {
        const r = ev.result || {};
        setLogs((prev) => [{
          command: ev.request || '',
          response: r.message || (typeof r === 'string' ? r : JSON.stringify(r)),
          status: r.status || 'ok',
          timestamp: ev.timestamp || new Date().toISOString(),
        }, ...prev].slice(0, 200));
      } else if (ev.type === 'logs_history' && Array.isArray(ev.logs)) {
        setLogs(ev.logs.map((l) => ({
          command: l.command || l.request || '',
          response: l.response || l.message || l.status || '',
          status: l.status || 'ok',
          timestamp: l.timestamp || '',
        })));
      } else if (ev.type === 'notify') {
        setLogs((prev) => [{
          command: '🔔 ' + (ev.title || 'J.A.R.V.I.S.'),
          response: ev.message || '',
          status: ev.kind === 'error' ? 'error' : 'ok',
          timestamp: ev.timestamp || new Date().toISOString(),
        }, ...prev].slice(0, 200));
      }
    });
    if (connection.isConnected()) connection.send({ type: 'get_logs' });
    return () => unsubscribe && unsubscribe();
  }, []);

  const clearLogs = () => {
    setLogs([]);
    if (connection.isConnected()) connection.send({ type: 'clear_logs' });
  };

  const statusColor = (status) => (status === 'ok' ? '#00ff7f' : status === 'error' ? '#ff4444' : '#ffaa00');

  const renderItem = ({ item }) => (
    <View style={styles.item}>
      <View style={styles.header}>
        <Text style={styles.time}>{(item.timestamp || '').slice(0, 16).replace('T', ' ')}</Text>
        <Text style={[styles.status, { color: statusColor(item.status) }]}>{String(item.status).toUpperCase()}</Text>
      </View>
      <Text style={styles.command}>{item.command}</Text>
      {item.response ? <Text style={styles.response}>{item.response}</Text> : null}
    </View>
  );

  return (
    <View style={styles.container}>
      <View style={styles.topRow}>
        <Text style={styles.title}>📝 Лог команд</Text>
        <TouchableOpacity onPress={clearLogs}><Text style={styles.clear}>Очистить</Text></TouchableOpacity>
      </View>
      <FlatList
        data={logs}
        keyExtractor={(_, i) => String(i)}
        renderItem={renderItem}
        ListEmptyComponent={<Text style={styles.empty}>Пока нет команд, Сэр.</Text>}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#0f0f1e', padding: 16 },
  topRow: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 },
  title: { color: '#00d4ff', fontSize: 18, fontWeight: 'bold' },
  clear: { color: '#ff6666' },
  item: { backgroundColor: '#1a1a2e', padding: 14, borderRadius: 10, marginBottom: 10, borderLeftWidth: 3, borderLeftColor: '#00d4ff' },
  header: { flexDirection: 'row', justifyContent: 'space-between', marginBottom: 6 },
  time: { color: '#888', fontSize: 12 },
  status: { fontSize: 12, fontWeight: 'bold' },
  command: { color: '#fff', fontSize: 15, marginBottom: 4 },
  response: { color: '#aaa', fontSize: 13 },
  empty: { color: '#666', textAlign: 'center', marginTop: 60 },
});
