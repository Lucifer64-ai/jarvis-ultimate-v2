import React from 'react';
import { StatusBar, View, StyleSheet } from 'react-native';
import { NavigationContainer, DarkTheme } from '@react-navigation/native';
import { createBottomTabNavigator } from '@react-navigation/bottom-tabs';
import { createStackNavigator } from '@react-navigation/stack';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import HomeScreen from './src/screens/HomeScreen';
import StatusScreen from './src/screens/StatusScreen';
import TasksScreen from './src/screens/TasksScreen';
import LogScreen from './src/screens/LogScreen';
import SettingsScreen from './src/screens/SettingsScreen';
import QRScannerScreen from './src/screens/QRScannerScreen';
import { colors } from './src/theme';

const Tab = createBottomTabNavigator();
const Stack = createStackNavigator();

const navTheme = {
  ...DarkTheme,
  dark: true,
  colors: {
    ...DarkTheme.colors,
    primary: colors.accent,
    background: colors.bg,
    card: colors.bgDeep,
    text: colors.text,
    border: colors.borderSoft,
    notification: colors.orange,
  },
};

function TabIcon({ kind, color }) {
  if (kind === 'home') {
    return (
      <View style={[styles.iconWrap, { borderColor: color }]}>
        <View style={[styles.iconCore, { backgroundColor: color }]} />
      </View>
    );
  }
  if (kind === 'status') {
    return (
      <View style={styles.barsIcon}>
        <View style={[styles.bar, { height: 7, backgroundColor: color }]} />
        <View style={[styles.bar, { height: 13, backgroundColor: color }]} />
        <View style={[styles.bar, { height: 18, backgroundColor: color }]} />
      </View>
    );
  }
  if (kind === 'tasks') {
    return (
      <View style={styles.linesIcon}>
        <View style={[styles.lineRow]}>
          <View style={[styles.lineDot, { backgroundColor: color }]} />
          <View style={[styles.lineLong, { backgroundColor: color }]} />
        </View>
        <View style={[styles.lineRow]}>
          <View style={[styles.lineDot, { backgroundColor: color }]} />
          <View style={[styles.lineShort, { backgroundColor: color }]} />
        </View>
        <View style={[styles.lineRow]}>
          <View style={[styles.lineDot, { backgroundColor: color }]} />
          <View style={[styles.lineMid, { backgroundColor: color }]} />
        </View>
      </View>
    );
  }
  if (kind === 'log') {
    return (
      <View style={[styles.logIcon, { borderColor: color }]}>
        <View style={[styles.logLine, { backgroundColor: color }]} />
        <View style={[styles.logLineShort, { backgroundColor: color }]} />
      </View>
    );
  }
  return (
    <View style={styles.slidersIcon}>
      <View style={styles.sliderRow}>
        <View style={[styles.sliderKnob, { left: 2, backgroundColor: color }]} />
        <View style={[styles.sliderTrack, { backgroundColor: color }]} />
      </View>
      <View style={styles.sliderRow}>
        <View style={[styles.sliderKnob, { left: 10, backgroundColor: color }]} />
        <View style={[styles.sliderTrack, { backgroundColor: color }]} />
      </View>
      <View style={styles.sliderRow}>
        <View style={[styles.sliderKnob, { left: 5, backgroundColor: color }]} />
        <View style={[styles.sliderTrack, { backgroundColor: color }]} />
      </View>
    </View>
  );
}

function Tabs() {
  return (
    <Tab.Navigator
      initialRouteName="Home"
      screenOptions={{
        headerShown: false,
        tabBarActiveTintColor: colors.accent,
        tabBarInactiveTintColor: colors.textDim,
        tabBarStyle: {
          backgroundColor: colors.bgDeep,
          borderTopColor: 'rgba(54,232,255,0.22)',
          borderTopWidth: 1,
          height: 64,
          paddingBottom: 9,
          paddingTop: 7,
          elevation: 0,
        },
        tabBarLabelStyle: {
          fontSize: 9,
          fontWeight: '800',
          letterSpacing: 0.8,
        },
        tabBarItemStyle: { paddingVertical: 2 },
      }}
    >
      <Tab.Screen
        name="Home"
        component={HomeScreen}
        options={{ title: 'ДЖАРВИС', tabBarIcon: (p) => <TabIcon kind="home" {...p} /> }}
      />
      <Tab.Screen
        name="Status"
        component={StatusScreen}
        options={{ title: 'СТАТУС', tabBarIcon: (p) => <TabIcon kind="status" {...p} /> }}
      />
      <Tab.Screen
        name="Tasks"
        component={TasksScreen}
        options={{ title: 'ЗАДАЧИ', tabBarIcon: (p) => <TabIcon kind="tasks" {...p} /> }}
      />
      <Tab.Screen
        name="Log"
        component={LogScreen}
        options={{ title: 'ЛОГ', tabBarIcon: (p) => <TabIcon kind="log" {...p} /> }}
      />
      <Tab.Screen
        name="Settings"
        component={SettingsScreen}
        options={{ title: 'НАСТРОЙКИ', tabBarIcon: (p) => <TabIcon kind="settings" {...p} /> }}
      />
    </Tab.Navigator>
  );
}

const styles = StyleSheet.create({
  iconWrap: {
    width: 20,
    height: 20,
    borderRadius: 10,
    borderWidth: 1.6,
    alignItems: 'center',
    justifyContent: 'center',
  },
  iconCore: { width: 6, height: 6, borderRadius: 3 },
  barsIcon: {
    width: 22,
    height: 20,
    flexDirection: 'row',
    alignItems: 'flex-end',
    justifyContent: 'space-between',
  },
  bar: { width: 4, borderRadius: 2, opacity: 0.9 },
  linesIcon: { width: 22, height: 20, justifyContent: 'space-between', paddingVertical: 2 },
  lineRow: { flexDirection: 'row', alignItems: 'center' },
  lineDot: { width: 4, height: 4, borderRadius: 2, marginRight: 4 },
  lineLong: { height: 2.4, width: 14, borderRadius: 1.2 },
  lineMid: { height: 2.4, width: 11, borderRadius: 1.2 },
  lineShort: { height: 2.4, width: 8, borderRadius: 1.2 },
  logIcon: {
    width: 20,
    height: 19,
    borderRadius: 5,
    borderWidth: 1.5,
    padding: 4,
    justifyContent: 'center',
  },
  logLine: { height: 2, width: 10, borderRadius: 1, marginBottom: 3 },
  logLineShort: { height: 2, width: 6, borderRadius: 1 },
  slidersIcon: { width: 22, height: 20, justifyContent: 'space-between', paddingVertical: 2 },
  sliderRow: { height: 5, justifyContent: 'center' },
  sliderTrack: { height: 1.8, width: 22, borderRadius: 1, opacity: 0.55 },
  sliderKnob: { position: 'absolute', width: 5, height: 5, borderRadius: 2.5, zIndex: 2 },
});

export default function App() {
  return (
    <SafeAreaProvider>
      <StatusBar barStyle="light-content" backgroundColor={colors.bgDeep} />
      <View style={{ flex: 1, backgroundColor: colors.bg }}>
        <NavigationContainer theme={navTheme}>
          <Stack.Navigator
            screenOptions={{
              headerStyle: { backgroundColor: colors.bgDeep },
              headerTintColor: colors.accent,
              headerTitleStyle: { fontWeight: '800', letterSpacing: 1 },
              headerShadowVisible: false,
            }}
          >
            <Stack.Screen name="Main" component={Tabs} options={{ headerShown: false }} />
            <Stack.Screen name="QRScanner" component={QRScannerScreen} options={{ title: 'ПОДКЛЮЧЕНИЕ' }} />
          </Stack.Navigator>
        </NavigationContainer>
      </View>
    </SafeAreaProvider>
  );
}
