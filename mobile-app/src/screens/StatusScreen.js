import React, { useState, useEffect } from 'react';
import { View, Text, StyleSheet, ScrollView, RefreshControl } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import connection from '../services/connection';
import { colors, common, spacing, radius } from '../theme';

export default function StatusScreen() {
  const [status, setStatus] = useState({
    cpu: 0,
    ram: 0,
    network: 'N/A',
    uptime: '0:00:00',
    processes: 0,
  });
  const [refreshing, setRefreshing] = useState(false);
  const [isConnected, setIsConnected] = useState(connection.isConnected());

  useEffect(() => {
    const unsubscribe = connection.addListener((ev) => {
      if (ev.type === 'status' && ev.data) setStatus((prev) => ({ ...prev, ...ev.data }));
      if (ev.type === 'connected') setIsConnected(true);
      if (ev.type === 'disconnected') setIsConnected(false);
    });
    if (!connection.isConnected()) connection.connect().catch(() => {});
    fetchStatus();
    const interval = setInterval(fetchStatus, 5000);
    return () => {
      clearInterval(interval);
      unsubscribe && unsubscribe();
    };
  }, []);

  const fetchStatus = async () => {
    try {
      if (!connection.isConnected()) await connection.connect();
      connection.send({ type: 'get_status' });
    } catch (e) { /* ignore */ }
  };

  const onRefresh = async () => {
    setRefreshing(true);
    await fetchStatus();
    setTimeout(() => setRefreshing(false), 600);
  };

  const colorFor = (value) => {
    if (value < 50) return colors.success;
    if (value < 80) return colors.warning;
    return colors.danger;
  };

  const MetricCard = ({ title, value, percent }) => (
    <View style={common.card}>
      <View style={styles.metricHead}>
        <Text style={styles.metricTitle}>{title}</Text>
        <Text style={[styles.metricValue, percent != null && { color: colorFor(percent) }]}>{value}</Text>
      </View>
      {percent != null ? (
        <View style={styles.barTrack}>
          <View
            style={[
              styles.barFill,
              { width: `${Math.max(0, Math.min(100, percent))}%`, backgroundColor: colorFor(percent) },
            ]}
          />
        </View>
      ) : null}
    </View>
  );

  return (
    <SafeAreaView style={common.screen} edges={['top']}>
      <ScrollView
        contentContainerStyle={common.content}
        showsVerticalScrollIndicator={false}
        refreshControl={
          <RefreshControl
            refreshing={refreshing}
            onRefresh={onRefresh}
            tintColor={colors.accent}
            colors={[colors.accent]}
            progressBackgroundColor={colors.card}
          />
        }
      >
        <View style={common.headerRow}>
          <View>
            <Text style={common.title}>Статус системы</Text>
            <Text style={common.subtitle}>
              {isConnected ? 'Обновляется каждые 5 секунд' : 'Нет связи с ПК'}
            </Text>
          </View>
        </View>

        <MetricCard title="Процессор" value={`${Math.round(status.cpu || 0)}%`} percent={status.cpu || 0} />
        <MetricCard title="Оперативная память" value={`${Math.round(status.ram || 0)}%`} percent={status.ram || 0} />
        <MetricCard title="Сеть" value={status.network || 'N/A'} />
        <MetricCard title="Время работы" value={status.uptime || '—'} />
        <MetricCard title="Процессы" value={String(status.processes ?? '—')} />
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  metricHead: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginBottom: spacing.sm,
  },
  metricTitle: { color: colors.textMuted, fontSize: 13, fontWeight: '600', letterSpacing: 0.5 },
  metricValue: { color: colors.text, fontSize: 20, fontWeight: '800' },
  barTrack: {
    height: 8,
    borderRadius: radius.pill,
    backgroundColor: colors.input,
    overflow: 'hidden',
  },
  barFill: { height: '100%', borderRadius: radius.pill },
});
