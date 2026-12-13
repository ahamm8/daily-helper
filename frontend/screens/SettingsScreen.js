import { useCallback, useEffect, useState } from 'react';
import { Alert, AppState, Linking, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import * as api from '../api';
import { theme } from '../constants';

export default function SettingsScreen() {
  const [status, setStatus] = useState(null);
  const [error, setError] = useState(null);

  const load = useCallback(async () => {
    try {
      setStatus(await api.googleStatus());
      setError(null);
    } catch (e) {
      setError(e.message);
    }
  }, []);

  useEffect(() => {
    load();
    const subscription = AppState.addEventListener('change', (state) => {
      if (state === 'active') load();
    });
    return () => subscription.remove();
  }, [load]);

  async function connect() {
    try {
      const { url } = await api.googleConnect();
      await Linking.openURL(url);
    } catch (e) {
      Alert.alert('Could not start sign-in', e.message);
    }
  }

  function disconnect() {
    Alert.alert('Disconnect Google Calendar?', 'Events already synced stay in the app until the next sync.', [
      { text: 'Cancel', style: 'cancel' },
      {
        text: 'Disconnect',
        style: 'destructive',
        onPress: async () => {
          try {
            await api.googleDisconnect();
            load();
          } catch (e) {
            Alert.alert('Could not disconnect', e.message);
          }
        },
      },
    ]);
  }

  const lastSync = status?.last_sync_at ? new Date(status.last_sync_at).toLocaleString('en-US') : 'never';

  return (
    <ScrollView contentContainerStyle={styles.container}>
      <Text style={styles.title}>Settings</Text>
      <View style={styles.card}>
        <Text style={styles.heading}>Google Calendar</Text>
        {error && <Text style={styles.error}>{error}</Text>}
        {status && !status.configured && <Text style={styles.muted}>Not set up on the server yet.</Text>}
        {status?.configured && !status.connected && (
          <>
            <Text style={styles.muted}>Sync your Google Calendar both ways with the Planner.</Text>
            <Pressable style={styles.button} onPress={connect}>
              <Text style={styles.buttonText}>Connect Google Calendar</Text>
            </Pressable>
          </>
        )}
        {status?.connected && (
          <>
            <Text style={styles.connected}>Connected ✓</Text>
            <Text style={styles.muted}>Last sync: {lastSync}</Text>
            {status.sync_error && <Text style={styles.error}>{status.sync_error}</Text>}
            <Pressable onPress={disconnect}>
              <Text style={styles.danger}>Disconnect</Text>
            </Pressable>
          </>
        )}
      </View>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { padding: 16, gap: 16 },
  title: { fontSize: 32, fontWeight: '800', color: theme.text },
  card: { backgroundColor: theme.card, borderRadius: 12, padding: 16, gap: 10 },
  heading: { fontSize: 18, fontWeight: '700', color: theme.text },
  muted: { color: theme.muted },
  connected: { color: '#2a8a3a', fontSize: 16, fontWeight: '600' },
  error: { color: '#d33' },
  button: { backgroundColor: theme.accent, borderRadius: 10, paddingVertical: 12, alignItems: 'center' },
  buttonText: { color: '#fff', fontSize: 16, fontWeight: '700' },
  danger: { color: '#d33', fontSize: 16, fontWeight: '600' },
});
