import React, { useContext, useEffect, useState } from 'react';
import { View, Text, StyleSheet, FlatList, TouchableOpacity, Alert } from 'react-native';
import { colors } from '../theme';
import { AuthContext } from '../services/AuthContext';
import ApiService from '../services/ApiService';

export default function DevicesScreen() {
  const { token } = useContext(AuthContext);
  const [devices, setDevices] = useState([]);

  useEffect(() => {
    loadDevices();
  }, []);

  const loadDevices = async () => {
    try {
      const data = await ApiService.getDevices(token);
      setDevices(data.devices || []);
    } catch (error) {
      Alert.alert('Ошибка', 'Не удалось загрузить устройства');
    }
  };

  const toggleDevice = async (entityId, currentState) => {
    try {
      const action = currentState === 'on' ? 'off' : 'on';
      await ApiService.controlDevice(token, entityId, action);
      loadDevices();
    } catch (error) {
      Alert.alert('Ошибка', 'Не удалось управлять устройством');
    }
  };

  const renderItem = ({ item }) => (
    <View style={styles.deviceCard}>
      <View style={styles.deviceInfo}>
        <Text style={styles.deviceName}>
          {item.attributes?.friendly_name || item.entity_id}
        </Text>
        <Text style={styles.deviceType}>{item.entity_id.split('.')[0]}</Text>
      </View>
      <TouchableOpacity
        style={[styles.toggleButton, item.state === 'on' && styles.toggleButtonOn]}
        onPress={() => toggleDevice(item.entity_id, item.state)}
      >
        <Text style={styles.toggleText}>
          {item.state === 'on' ? 'ON' : 'OFF'}
        </Text>
      </TouchableOpacity>
    </View>
  );

  return (
    <View style={styles.container}>
      <FlatList
        data={devices}
        keyExtractor={(item) => item.entity_id}
        renderItem={renderItem}
        ListEmptyComponent={
          <Text style={styles.emptyText}>Устройства не найдены</Text>
        }
      />
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#02060c',
    padding: 20,
  },
  deviceCard: {
    backgroundColor: '#071523',
    borderRadius: 10,
    padding: 15,
    marginBottom: 10,
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    borderWidth: 1,
    borderColor: 'rgba(84,170,210,0.16)',
  },
  deviceInfo: {
    flex: 1,
  },
  deviceName: {
    fontSize: 16,
    color: '#ecfaff',
    fontWeight: 'bold',
    marginBottom: 5,
  },
  deviceType: {
    fontSize: 12,
    color: '#587a90',
  },
  toggleButton: {
    backgroundColor: 'rgba(84,170,210,0.16)',
    borderRadius: 20,
    padding: 10,
    paddingHorizontal: 20,
  },
  toggleButtonOn: {
    backgroundColor: '#36e8ff',
  },
  toggleText: {
    color: '#ecfaff',
    fontWeight: 'bold',
  },
  emptyText: {
    textAlign: 'center',
    color: '#587a90',
    fontSize: 16,
    marginTop: 50,
  },
});
