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
    <View style={styles.metricCard}>
      <View style={[styles.metricAccent, { backgroundColor: percent != null ? colorFor(percent) : colors.accent }]} />
      <View style={{ flex: 1 }}>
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
            <Text style={styles.eyebrow}>SYSTEM TELEMETRY</Text>
            <Text style={common.title}>Статус системы</Text>
            <Text style={common.subtitle}>
              {isConnected ? 'Поток данных · обновление каждые 5 сек' : 'Нет связи с ПК'}
            </Text>
          </View>
          <View style={[styles.livePill, { borderColor: isConnected ? colors.border : 'rgba(255,93,120,0.4)' }]}>
            <View style={[styles.liveDot, { backgroundColor: isConnected ? colors.success : colors.danger }]} />
            <Text style={styles.liveText}>{isConnected ? 'LIVE' : 'OFFLINE'}</Text>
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
  eyebrow: {
    color: colors.accent,
    fontSize: 9,
    fontWeight: '800',
    letterSpacing: 2,
    marginBottom: 4,
  },
  livePill: {
    flexDirection: 'row',
    alignItems: 'center',
    borderWidth: 1,
    borderRadius: radius.pill,
    paddingHorizontal: 10,
    paddingVertical: 5,
    backgroundColor: colors.glass,
  },
  liveDot: { width: 6, height: 6, borderRadius: 3, marginRight: 5 },
  liveText: { color: colors.accent, fontSize: 9, fontWeight: '800', letterSpacing: 1.2 },
  metricCard: {
    flexDirection: 'row',
    backgroundColor: colors.glass,
    borderRadius: radius.lg,
    borderWidth: 1,
    borderColor: colors.borderSoft,
    padding: spacing.lg,
    marginBottom: spacing.md,
  },
  metricAccent: {
    width: 3,
    borderRadius: 2,
    marginRight: spacing.md,
    opacity: 0.85,
  },
  metricHead: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginBottom: spacing.sm,
  },
  metricTitle: { color: colors.textMuted, fontSize: 13, fontWeight: '600', letterSpacing: 0.5 },
  metricValue: { color: colors.text, fontSize: 20, fontWeight: '800' },
  barTrack: {
    height: 6,
    borderRadius: radius.pill,
    backgroundColor: colors.input,
    overflow: 'hidden',
  },
  barFill: { height: '100%', borderRadius: radius.pill },
});
