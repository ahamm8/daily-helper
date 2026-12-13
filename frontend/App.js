import { useEffect, useState } from 'react';
import { StatusBar } from 'expo-status-bar';
import { AppState, Pressable, StyleSheet, Text, View } from 'react-native';
import { SafeAreaProvider, SafeAreaView } from 'react-native-safe-area-context';
import PlannerScreen from './screens/PlannerScreen';
import SettingsScreen from './screens/SettingsScreen';
import TodayScreen from './screens/TodayScreen';
import WardrobeScreen from './screens/WardrobeScreen';
import { theme } from './constants';
import { syncMorningNotifications } from './notifications';

const syncQuietly = () => syncMorningNotifications().catch(() => {});

const TABS = [
  { key: 'today', label: 'Today' },
  { key: 'planner', label: 'Planner' },
  { key: 'wardrobe', label: 'Wardrobe' },
  { key: 'settings', label: 'Settings' },
];

export default function App() {
  const [tab, setTab] = useState('today');

  useEffect(() => {
    syncQuietly();
    const subscription = AppState.addEventListener('change', (state) => {
      if (state === 'active') syncQuietly();
    });
    return () => subscription.remove();
  }, []);

  return (
    <SafeAreaProvider>
      <SafeAreaView style={styles.container}>
        <View style={styles.screen}>
          {tab === 'today' && <TodayScreen />}
          {tab === 'planner' && <PlannerScreen />}
          {tab === 'wardrobe' && <WardrobeScreen />}
          {tab === 'settings' && <SettingsScreen />}
        </View>
        <View style={styles.tabBar}>
          {TABS.map(({ key, label }) => (
            <Pressable key={key} style={styles.tab} onPress={() => setTab(key)}>
              <Text style={[styles.tabLabel, tab === key && styles.tabActive]}>{label}</Text>
            </Pressable>
          ))}
        </View>
        <StatusBar style="light" />
      </SafeAreaView>
    </SafeAreaProvider>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: theme.bg },
  screen: { flex: 1 },
  tabBar: {
    flexDirection: 'row',
    borderTopWidth: StyleSheet.hairlineWidth,
    borderTopColor: theme.border,
    backgroundColor: theme.card,
  },
  tab: { flex: 1, alignItems: 'center', paddingVertical: 12 },
  tabLabel: { fontSize: 16, color: theme.muted },
  tabActive: { color: theme.accent, fontWeight: '700' },
});
