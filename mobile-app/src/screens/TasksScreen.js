import React, { useState, useEffect } from 'react';
import { View, Text, FlatList, StyleSheet, TouchableOpacity, RefreshControl } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import AsyncStorage from '@react-native-async-storage/async-storage';
import connection from '../services/connection';
import { colors, common, spacing, radius } from '../theme';

export default function TasksScreen() {
  const [tasks, setTasks] = useState([]);
  const [refreshing, setRefreshing] = useState(false);

  const load = async () => {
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
    try {
      await AsyncStorage.setItem('tasks_history', JSON.stringify((list || []).slice(0, 200)));
    } catch (e) { /* ignore */ }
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
    if (connection.isConnected()) connection.send({ type: 'get_tasks', limit: 100 });
    await load();
    setTimeout(() => setRefreshing(false), 600);
  };

  const renderItem = ({ item }) => {
    const st = item.status || 'pending';
    const meta = {
      ok: { color: colors.success, bg: colors.successSoft, label: 'Выполнено', icon: '✓' },
      error: { color: colors.danger, bg: colors.dangerSoft, label: 'Ошибка', icon: '✗' },
    }[st] || { color: colors.warning, bg: colors.warningSoft, label: 'В работе', icon: '…' };
    return (
      <View style={styles.item}>
        <View style={styles.itemHead}>
          <View style={[styles.badge, { backgroundColor: meta.bg }]}>
            <Text style={[styles.badgeText, { color: meta.color }]}>{meta.icon} {meta.label}</Text>
          </View>
          <Text style={styles.time}>{(item.created_at || '').slice(0, 16).replace('T', ' ')}</Text>
        </View>
        <Text style={styles.request}>{item.request || item.command || ''}</Text>
        {item.message ? <Text style={styles.message}>{item.message}</Text> : null}
      </View>
    );
  };

  return (
    <SafeAreaView style={common.screen} edges={['top']}>
      <View style={styles.topBar}>
        <View>
          <Text style={styles.eyebrow}>MISSION ARCHIVE</Text>
          <Text style={common.title}>Задачи</Text>
          <Text style={common.subtitle}>История запросов к J.A.R.V.I.S.</Text>
        </View>
        <TouchableOpacity style={styles.refreshBtn} onPress={onRefresh}>
          <Text style={styles.refreshIcon}>⟳</Text>
        </TouchableOpacity>
      </View>
      <FlatList
        data={tasks}
        keyExtractor={(item, idx) => item.id || String(idx)}
        renderItem={renderItem}
        contentContainerStyle={{ padding: spacing.lg, paddingBottom: spacing.xxl * 2 }}
        refreshControl={
          <RefreshControl
            refreshing={refreshing}
            onRefresh={onRefresh}
            tintColor={colors.accent}
            colors={[colors.accent]}
            progressBackgroundColor={colors.card}
          />
        }
        ListEmptyComponent={
          <Text style={common.empty}>Пока пусто, Сэр.{'\n'}Скажите: «Джарвис, запусти браузер».</Text>
        }
      />
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  topBar: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: spacing.lg,
    paddingTop: spacing.md,
    paddingBottom: spacing.sm,
  },
  refreshBtn: {
    width: 40,
    height: 40,
    borderRadius: radius.md,
    backgroundColor: colors.glass,
    borderWidth: 1,
    borderColor: colors.border,
    alignItems: 'center',
    justifyContent: 'center',
  },
  refreshIcon: { color: colors.accent, fontSize: 20, fontWeight: '700' },
  item: {
    backgroundColor: colors.glass,
    borderRadius: radius.lg,
    borderWidth: 1,
    borderColor: colors.borderSoft,
    padding: spacing.lg,
    marginBottom: spacing.md,
  },
  eyebrow: {
    color: colors.accent,
    fontSize: 9,
    fontWeight: '800',
    letterSpacing: 2,
    marginBottom: 4,
  },
  itemHead: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginBottom: spacing.sm,
  },
  badge: { paddingHorizontal: 8, paddingVertical: 3, borderRadius: radius.pill },
  badgeText: { fontSize: 11, fontWeight: '700' },
  time: { color: colors.textDim, fontSize: 11 },
  request: { color: colors.text, fontSize: 15, fontWeight: '600', marginBottom: 4 },
  message: { color: colors.textMuted, fontSize: 13, lineHeight: 18 },
});
