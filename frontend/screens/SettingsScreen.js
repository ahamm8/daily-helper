import { useCallback, useEffect, useState } from 'react';
import { Alert, AppState, Linking, Pressable, ScrollView, StyleSheet, Switch, Text, View } from 'react-native';
import DateTimePicker from '@react-native-community/datetimepicker';
import * as api from '../api';
import Chips from '../components/Chips';
import { timeOn, toTimeStr } from '../dates';
import { syncMorningNotifications } from '../notifications';
import { theme } from '../constants';

export default function SettingsScreen() {
  const [status, setStatus] = useState(null);
  const [error, setError] = useState(null);
  const [hours, setHours] = useState(null);
  const [notifyStatus, setNotifyStatus] = useState(null);

  const load = useCallback(async () => {
    try {
      const [google, settings] = await Promise.all([api.googleStatus(), api.getSettings()]);
      setStatus(google);
      setHours(settings);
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

  async function saveHours(changes) {
    const next = { ...hours, ...changes };
    setHours(next);
    try {
      setHours(await api.saveSettings(next));
      if (Object.keys(changes).some((k) => k.startsWith('notify'))) {
        setNotifyStatus(await syncMorningNotifications());
      }
    } catch (e) {
      Alert.alert('Could not save', e.message);
      load();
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

      {hours && (
        <View style={styles.card}>
          <Text style={styles.heading}>Planning</Text>
          <Text style={styles.muted}>Tasks are only suggested inside these hours.</Text>
          <TimeRow label="Start" value={hours.work_start} onChange={(t) => saveHours({ work_start: t })} />
          <TimeRow label="End" value={hours.work_end} onChange={(t) => saveHours({ work_end: t })} />
          <Text style={styles.label}>Break around events</Text>
          <Chips
            options={[0, 5, 10, 15]}
            renderLabel={(m) => (m ? `${m} min` : 'None')}
            value={hours.buffer_min}
            onChange={(m) => saveHours({ buffer_min: m })}
          />
        </View>
      )}

      {hours && (
        <View style={styles.card}>
          <Text style={styles.heading}>Morning summary</Text>
          <View style={styles.row}>
            <Text style={styles.label}>Notify me</Text>
            <Switch value={hours.notify_on} onValueChange={(on) => saveHours({ notify_on: on })} />
          </View>
          {hours.notify_on && (
            <>
              <TimeRow label="Mon – Thu" value={hours.notify_mon_thu} onChange={(t) => saveHours({ notify_mon_thu: t })} />
              <TimeRow label="Fri – Sun" value={hours.notify_fri_sun} onChange={(t) => saveHours({ notify_fri_sun: t })} />
            </>
          )}
          <Text style={styles.muted}>
            Weather, your first event, and your to-do count. Updated each time you open the app.
          </Text>
          {notifyStatus === 'denied' && (
            <Text style={styles.error}>Notifications are blocked. Allow them for Expo Go in the iPhone Settings app.</Text>
          )}
        </View>
      )}
    </ScrollView>
  );
}

function TimeRow({ label, value, onChange }) {
  return (
    <View style={styles.row}>
      <Text style={styles.label}>{label}</Text>
      <DateTimePicker
        themeVariant="dark"
        value={timeOn(new Date(), value)}
        mode="time"
        display="compact"
        minuteInterval={5}
        onValueChange={(_, picked) => onChange(toTimeStr(picked))}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  label: { fontSize: 16, color: theme.text },
  container: { padding: 16, gap: 16 },
  title: { fontSize: 32, fontWeight: '800', color: theme.text },
  card: { backgroundColor: theme.card, borderRadius: 12, padding: 16, gap: 10 },
  heading: { fontSize: 18, fontWeight: '700', color: theme.text },
  muted: { color: theme.muted },
  connected: { color: theme.success, fontSize: 16, fontWeight: '600' },
  error: { color: theme.danger },
  button: { backgroundColor: theme.accent, borderRadius: 10, paddingVertical: 12, alignItems: 'center' },
  buttonText: { color: '#fff', fontSize: 16, fontWeight: '700' },
  danger: { color: theme.danger, fontSize: 16, fontWeight: '600' },
});
