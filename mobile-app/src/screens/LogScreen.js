import React, { useEffect, useState } from 'react';
import { View, Text, FlatList, StyleSheet, TouchableOpacity } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import connection from '../services/connection';
import { colors, common, spacing, radius } from '../theme';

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
          command: (ev.title || 'J.A.R.V.I.S.'),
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

  const statusColor = (st) =>
    st === 'ok' ? colors.success : st === 'error' ? colors.danger : colors.warning;

  const renderItem = ({ item }) => (
    <View style={styles.item}>
      <View style={styles.itemHead}>
        <Text style={styles.command} numberOfLines={2}>{item.command}</Text>
        <Text style={[styles.status, { color: statusColor(item.status) }]}>
          {String(item.status).toUpperCase()}
        </Text>
      </View>
      {item.response ? <Text style={styles.response}>{item.response}</Text> : null}
      <Text style={styles.time}>{(item.timestamp || '').slice(0, 16).replace('T', ' ')}</Text>
    </View>
  );

  return (
    <SafeAreaView style={common.screen} edges={['top']}>
      <View style={styles.topBar}>
        <View>
          <Text style={styles.eyebrow}>EVENT STREAM</Text>
          <Text style={common.title}>Лог</Text>
          <Text style={common.subtitle}>Команды и ответы в реальном времени</Text>
        </View>
        <TouchableOpacity style={styles.clearBtn} onPress={clearLogs}>
          <Text style={styles.clearText}>Очистить</Text>
        </TouchableOpacity>
      </View>
      <FlatList
        data={logs}
        keyExtractor={(_, i) => String(i)}
        renderItem={renderItem}
        contentContainerStyle={{ padding: spacing.lg, paddingBottom: spacing.xxl * 2 }}
        ListEmptyComponent={<Text style={common.empty}>Пока нет команд, Сэр.</Text>}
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
  clearBtn: {
    paddingHorizontal: spacing.md,
    paddingVertical: 8,
    borderRadius: radius.md,
    backgroundColor: colors.dangerSoft,
    borderWidth: 1,
    borderColor: colors.danger,
  },
  clearText: { color: colors.danger, fontSize: 12, fontWeight: '700' },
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
    justifyContent: 'space-between',
    alignItems: 'flex-start',
    marginBottom: 4,
  },
  command: { color: colors.text, fontSize: 15, fontWeight: '600', flex: 1, marginRight: spacing.sm },
  status: { fontSize: 11, fontWeight: '800' },
  response: { color: colors.textMuted, fontSize: 13, lineHeight: 18, marginBottom: 4 },
  time: { color: colors.textDim, fontSize: 11 },
});
