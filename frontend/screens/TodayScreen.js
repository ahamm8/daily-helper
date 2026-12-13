import { useCallback, useEffect, useState } from 'react';
import { Alert, Pressable, RefreshControl, ScrollView, StyleSheet, Text, View } from 'react-native';
import Chips from '../components/Chips';
import OutfitCard from '../components/OutfitCard';
import TodoCard from '../components/TodoCard';
import * as api from '../api';
import { LEVEL_LABELS, LEVELS, theme } from '../constants';

export default function TodayScreen() {
  const [level, setLevel] = useState('auto');
  const [rank, setRank] = useState(0);
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);
  const [worn, setWorn] = useState(false);
  const [todoKey, setTodoKey] = useState(0);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setData(await api.getOutfit(level, rank));
      setError(null);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }, [level, rank]);

  useEffect(() => {
    setWorn(false);
    load();
  }, [load]);

  function changeLevel(newLevel) {
    setLevel(newLevel);
    setRank(0);
  }

  async function wear() {
    try {
      await api.wearItems(data.picks.map((p) => p.item.id));
      setWorn(true);
    } catch (e) {
      Alert.alert('Could not save', e.message);
    }
  }

  const hasOutfit = data && data.picks.length > 0;

  return (
    <ScrollView
      contentContainerStyle={styles.container}
      refreshControl={
        <RefreshControl
          refreshing={loading}
          onRefresh={() => {
            setTodoKey((k) => k + 1);
            load();
          }}
        />
      }
    >
      <Text style={styles.title}>Today</Text>

      {data && <WeatherSummary weather={data.weather} />}

      <View style={styles.section}>
        <Text style={styles.label}>How dressy?</Text>
        <Chips options={LEVELS} value={level} onChange={changeLevel} renderLabel={(l) => LEVEL_LABELS[l]} />
        {data && (
          <Text style={styles.reason}>
            {level === 'auto' ? `${LEVEL_LABELS[data.formality]}: ${data.formality_reason}` : data.formality_reason}
          </Text>
        )}
      </View>

      {loading && !data && (
        <Text style={styles.muted}>Loading… the first open of the day can take up to a minute while the server wakes up.</Text>
      )}

      {error && <Text style={styles.error}>{error}</Text>}

      {data?.notes.map((note) => (
        <Text key={note} style={styles.note}>{note}</Text>
      ))}

      {hasOutfit && (
        <>
          <OutfitCard picks={data.picks} />
          <Text style={styles.muted}>Option {data.rank + 1} of {data.total}</Text>
          {worn ? (
            <Text style={styles.worn}>Wearing this today ✓</Text>
          ) : (
            <View style={styles.buttons}>
              <Pressable style={[styles.button, styles.primary]} onPress={wear}>
                <Text style={[styles.buttonText, styles.primaryText]}>Wear this</Text>
              </Pressable>
              <Pressable
                style={[styles.button, data.total < 2 && styles.disabled]}
                onPress={() => setRank((r) => r + 1)}
                disabled={data.total < 2}
              >
                <Text style={styles.buttonText}>Reroll</Text>
              </Pressable>
            </View>
          )}
        </>
      )}

      <TodoCard refreshKey={todoKey} />
    </ScrollView>
  );
}

function WeatherSummary({ weather }) {
  return (
    <View style={styles.weather}>
      <Text style={styles.temp}>
        {Math.round(weather.high_f)}° / {Math.round(weather.low_f)}°
      </Text>
      <Text style={styles.muted}>Athens, GA · {weather.precip_pct}% chance of rain</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { padding: 16, gap: 16 },
  title: { fontSize: 32, fontWeight: '800', color: theme.text },
  weather: { backgroundColor: theme.card, borderRadius: 12, padding: 16, gap: 4 },
  temp: { fontSize: 28, fontWeight: '700', color: theme.text },
  section: { gap: 8 },
  label: { fontSize: 14, color: theme.muted },
  reason: { fontSize: 14, color: theme.text },
  muted: { color: theme.muted, textAlign: 'center' },
  note: { backgroundColor: '#fff4d6', color: '#7a5a00', padding: 12, borderRadius: 8 },
  error: { color: '#d33' },
  buttons: { flexDirection: 'row', gap: 12 },
  button: {
    flex: 1,
    alignItems: 'center',
    paddingVertical: 14,
    borderRadius: 12,
    borderWidth: 1,
    borderColor: theme.border,
    backgroundColor: theme.card,
  },
  primary: { backgroundColor: theme.accent, borderColor: theme.accent },
  disabled: { opacity: 0.4 },
  buttonText: { fontSize: 17, fontWeight: '600', color: theme.text },
  primaryText: { color: '#fff' },
  worn: { textAlign: 'center', fontSize: 17, fontWeight: '600', color: '#2a8a3a' },
});
