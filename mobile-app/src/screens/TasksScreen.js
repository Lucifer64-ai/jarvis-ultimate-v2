import React, { useState, useEffect } from 'react';
import { View, Text, FlatList, StyleSheet, TouchableOpacity, RefreshControl } from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import connection from '../services/connection';

/**
 * История запросов/задач: что говорили Джарвису, статус выполнения.
 * Хранится на ПК (data/tasks.json) и подтягивается через API/WS.
 */
export default function TasksScreen() {
  const [tasks, setTasks] = useState([]);
  const [refreshing, setRefreshing] = useState(false);

  const load = async () => {
    // 1) По HTTP API (если доступен), 2) локальная история из AsyncStorage
    let list = [];
    try {
      list = await connection.getTasks(100);
    } catch (e) { /* ignore */ }
    if (!list || list.length === 0) {
      try {
        const raw = await AsyncStorage.getItem('tasks_history');
        list = raw ? JSON.parse(raw) : [];
      } catch (e) { list = []; }
    }
    setTasks(list || []);
    try { await AsyncStorage.setItem('tasks_history', JSON.stringify((list || []).slice(0, 200))); } catch (e) {}
  };

  useEffect(() => {
    load();
    const unsubscribe = connection.addListener((ev) => {
      if (ev.type === 'tasks' && ev.tasks) setTasks(ev.tasks);
      if (ev.type === 'command_result') load();
    });
    return () => unsubscribe && unsubscribe();
  }, []);

  const onRefresh = async () => {
    setRefreshing(true);
    if (connection.isConnected()) {
      connection.send({ type: 'get_tasks', limit: 100 });
    }
    await load();
    setRefreshing(false);
  };

  const renderItem = ({ item }) => {
    const status = item.status || 'pending';
    const color = status === 'ok' ? '#00ff7f' : status === 'error' ? '#ff4444' : '#ffaa00';
    const icon = status === 'ok' ? '✓' : status === 'error' ? '✗' : '…';
    return (
      <View style={styles.item}>
        <View style={styles.header}>
          <Text style={[styles.status, { color }]}>{icon} {status}</Text>
          <Text style={styles.time}>{(item.created_at || '').slice(0, 16).replace('T', ' ')}</Text>
        </View>
        <Text style={styles.request}>{item.request || item.command || ''}</Text>
        {item.message ? <Text style={styles.message}>{item.message}</Text> : null}
      </View>
    );
  };

  return (
    <View style={styles.container}>
      <View style={styles.topRow}>
        <Text style={styles.title}>🗂 Запросы и задачи</Text>
        <TouchableOpacity onPress={onRefresh}><Text style={styles.refresh}>⟳</Text></TouchableOpacity>
      </View>
      <FlatList
        data={tasks}
        keyExtractor={(item, idx) => item.id || String(idx)}
        renderItem={renderItem}
        refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onRefresh} />}
        ListEmptyComponent={<Text style={styles.empty}>Пока пусто, Сэр. Скажите: «Джарвис, запусти браузер».</Text>}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#0f0f1e', padding: 16 },
  topRow: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 },
  title: { color: '#00d4ff', fontSize: 18, fontWeight: 'bold' },
  refresh: { color: '#00d4ff', fontSize: 22 },
  item: { backgroundColor: '#1a1a2e', borderRadius: 10, padding: 12, marginBottom: 10, borderLeftWidth: 3, borderLeftColor: '#00d4ff' },
  header: { flexDirection: 'row', justifyContent: 'space-between', marginBottom: 6 },
  status: { fontSize: 12, fontWeight: 'bold' },
  time: { color: '#888', fontSize: 12 },
  request: { color: '#fff', fontSize: 15, marginBottom: 4 },
  message: { color: '#aaa', fontSize: 13 },
  empty: { color: '#666', textAlign: 'center', marginTop: 60, fontSize: 15 },
});
