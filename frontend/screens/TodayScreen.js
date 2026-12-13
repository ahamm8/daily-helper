import { useCallback, useEffect, useState } from 'react';
import { ActionSheetIOS, Alert, AppState, Pressable, RefreshControl, ScrollView, StyleSheet, Text, View } from 'react-native';
import NextUpCard from '../components/NextUpCard';
import OutfitCard from '../components/OutfitCard';
import OutfitPicker from '../components/OutfitPicker';
import PlanSheet from '../components/PlanSheet';
import TodoCard from '../components/TodoCard';
import * as api from '../api';
import { toDateStr } from '../dates';
import { LEVEL_LABELS, theme } from '../constants';

export default function TodayScreen() {
  const [rank, setRank] = useState(0);
  const [outfit, setOutfit] = useState(null);
  const [day, setDay] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);
  const [now, setNow] = useState(new Date());
  const [sheet, setSheet] = useState(null);
  const [picking, setPicking] = useState(false);
  const [swaps, setSwaps] = useState({});
  const [wardrobe, setWardrobe] = useState(null);

  const loadOutfit = useCallback(async () => {
    try {
      setOutfit(await api.getOutfit('auto', rank));
      setError(null);
    } catch (e) {
      setError(e.message);
    }
  }, [rank]);

  const loadDay = useCallback(async () => {
    try {
      setDay(await api.getDay(toDateStr(new Date())));
      setNow(new Date());
    } catch (e) {
      setError(e.message);
    }
  }, []);

  const loadAll = useCallback(async () => {
    setLoading(true);
    await Promise.all([loadOutfit(), loadDay()]);
    setLoading(false);
  }, [loadOutfit, loadDay]);

  useEffect(() => {
    loadOutfit();
  }, [loadOutfit]);

  useEffect(() => {
    setSwaps({});
    setWardrobe(null);
  }, [outfit]);

  useEffect(() => {
    loadDay();
    const timer = setInterval(() => setNow(new Date()), 60 * 1000);
    const subscription = AppState.addEventListener('change', (state) => {
      if (state === 'active') loadDay();
    });
    return () => {
      clearInterval(timer);
      subscription.remove();
    };
  }, [loadDay]);

  async function wear() {
    try {
      await api.wearItems(shown.map((p) => p.item.id));
      loadOutfit();
    } catch (e) {
      Alert.alert('Could not save', e.message);
    }
  }

  async function swap(current) {
    let items = wardrobe;
    try {
      if (!items) {
        items = await api.getItems();
        setWardrobe(items);
      }
    } catch (e) {
      return Alert.alert('Could not load wardrobe', e.message);
    }
    const choices = items.filter((i) => i.type === current.type && i.clean);
    const labels = choices.map((i) => (i.id === current.id ? `${i.name} ✓` : i.name));
    const canSkip = current.type === 'outerwear';
    if (canSkip) labels.push('No jacket');
    labels.push('Cancel');
    ActionSheetIOS.showActionSheetWithOptions(
      { title: `Swap ${current.type}`, options: labels, cancelButtonIndex: labels.length - 1, userInterfaceStyle: 'dark' },
      (index) => {
        if (index === labels.length - 1) return;
        const picked = index < choices.length ? choices[index] : null;
        setSwaps((s) => ({ ...s, [current.type]: picked }));
      }
    );
  }

  function closeSheet(saved) {
    setSheet(null);
    if (saved) loadDay();
  }

  const worn = outfit?.worn_today ?? [];
  const shown = (outfit?.picks ?? [])
    .map((p) => (p.item.type in swaps ? swaps[p.item.type] && { item: swaps[p.item.type], reason: swaps[p.item.type].id === p.item.id ? p.reason : 'Your pick' } : p))
    .filter(Boolean);
  const suggestion = Object.fromEntries(shown.map((p) => [p.item.type, p.item.id]));

  return (
    <ScrollView contentContainerStyle={styles.container} refreshControl={<RefreshControl tintColor={theme.muted} refreshing={loading} onRefresh={loadAll} />}>
      <Text style={styles.title}>Today</Text>

      {!outfit && !day && !error && (
        <Text style={styles.muted}>Loading… the first open of the day can take up to a minute while the server wakes up.</Text>
      )}
      {error && <Text style={styles.error}>{error}</Text>}

      {day && <NextUpCard day={day} now={now} />}

      {outfit && <WeatherSummary weather={outfit.weather} />}

      {outfit && (
        <View style={styles.section}>
          <Text style={styles.reason}>
            {LEVEL_LABELS[outfit.formality]} · {outfit.formality_reason}
          </Text>

          {worn.length > 0 ? (
            <>
              <Text style={styles.worn}>Wearing today ✓</Text>
              <OutfitCard picks={worn.map((item) => ({ item, reason: '' }))} />
            </>
          ) : (
            <>
              {outfit.notes.map((note) => (
                <Text key={note} style={styles.note}>{note}</Text>
              ))}
              {outfit.picks.length > 0 && (
                <>
                  <OutfitCard picks={shown} onChange={swap} />
                  <Text style={styles.muted}>Option {outfit.rank + 1} of {outfit.total}</Text>
                  <View style={styles.buttons}>
                    <Pressable style={[styles.button, styles.primary, shown.length === 0 && styles.disabled]} onPress={wear} disabled={shown.length === 0}>
                      <Text style={[styles.buttonText, styles.primaryText]}>Wear this</Text>
                    </Pressable>
                    <Pressable
                      style={[styles.button, outfit.total < 2 && styles.disabled]}
                      onPress={() => setRank((r) => r + 1)}
                      disabled={outfit.total < 2}
                    >
                      <Text style={styles.buttonText}>Reroll</Text>
                    </Pressable>
                  </View>
                </>
              )}
              <Pressable onPress={() => setPicking(true)} hitSlop={8}>
                <Text style={styles.link}>Pick my own outfit</Text>
              </Pressable>
            </>
          )}
        </View>
      )}

      {day && (
        <TodoCard
          tasks={day.tasks}
          onAdd={() => setSheet({ item: null })}
          onOpen={(task) => setSheet({ item: task })}
        />
      )}

      {sheet && (
        <PlanSheet
          key={sheet.item?.id ?? 'new'}
          kind="task"
          item={sheet.item}
          defaultDate={new Date()}
          onClose={() => closeSheet(false)}
          onSaved={() => closeSheet(true)}
        />
      )}

      {picking && (
        <OutfitPicker
          initial={suggestion}
          onClose={() => setPicking(false)}
          onSaved={() => {
            setPicking(false);
            loadOutfit();
          }}
        />
      )}
    </ScrollView>
  );
}

function WeatherSummary({ weather }) {
  return (
    <View style={styles.weather}>
      <Text style={styles.temp}>
        {Math.round(weather.high_f)}° / {Math.round(weather.low_f)}°
      </Text>
      <Text style={styles.mutedLeft}>Athens, GA · {weather.precip_pct}% chance of rain</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { padding: 16, gap: 16 },
  title: { fontSize: 32, fontWeight: '800', color: theme.text },
  weather: { backgroundColor: theme.card, borderRadius: 12, padding: 16, gap: 4 },
  temp: { fontSize: 28, fontWeight: '700', color: theme.text },
  section: { gap: 10 },
  reason: { fontSize: 14, color: theme.muted },
  muted: { color: theme.muted, textAlign: 'center' },
  mutedLeft: { color: theme.muted },
  note: { backgroundColor: theme.noteBg, color: theme.noteText, padding: 12, borderRadius: 8 },
  error: { color: theme.danger },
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
  link: { textAlign: 'center', fontSize: 16, fontWeight: '600', color: theme.accent },
  worn: { fontSize: 17, fontWeight: '600', color: theme.success },
});
