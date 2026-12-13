import { useCallback, useEffect, useRef, useState } from 'react';
import { Alert, Pressable, RefreshControl, ScrollView, StyleSheet, Text, View } from 'react-native';
import { colorFor } from './DayTimeline';
import TaskRow from './TaskRow';
import * as api from '../api';
import { addDays, formatShortDate, formatTime, parseDate, startOfWeek, toDateStr } from '../dates';
import { theme } from '../constants';

const hoursLabel = (m) => (m < 60 ? `${m}m` : `${Number((m / 60).toFixed(1))}h`);

function rangeLabel(monday) {
  const sunday = addDays(monday, 6);
  const end = sunday.getMonth() === monday.getMonth() ? sunday.getDate() : formatShortDate(sunday);
  return `${formatShortDate(monday)} – ${end}`;
}

export default function WeekView({ reloadKey, onOpen }) {
  const [monday, setMonday] = useState(startOfWeek(new Date()));
  const [week, setWeek] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const startStr = toDateStr(monday);
  const shown = useRef(startStr);
  shown.current = startStr;
  const todayStr = toDateStr(new Date());
  const isThisWeek = startStr === toDateStr(startOfWeek(new Date()));

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const data = await api.getWeek(startStr);
      if (shown.current !== startStr) return;
      setWeek(data);
      setError(null);
    } catch (e) {
      if (shown.current === startStr) setError(e.message);
    } finally {
      setLoading(false);
    }
  }, [startStr]);

  useEffect(() => {
    setWeek(null);
    load();
  }, [load, reloadKey]);

  async function finish(task) {
    try {
      await api.completeTask(task.id);
      load();
    } catch (e) {
      Alert.alert('Could not update', e.message);
    }
  }

  return (
    <ScrollView
      contentContainerStyle={styles.container}
      refreshControl={<RefreshControl tintColor={theme.muted} refreshing={loading && week !== null} onRefresh={load} />}
    >
      <View style={styles.nav}>
        <Pressable onPress={() => setMonday(addDays(monday, -7))} hitSlop={12}>
          <Text style={styles.arrow}>‹</Text>
        </Pressable>
        <Text style={styles.range}>{rangeLabel(monday)}</Text>
        <Pressable onPress={() => setMonday(addDays(monday, 7))} hitSlop={12}>
          <Text style={styles.arrow}>›</Text>
        </Pressable>
        <View style={styles.flex} />
        {!isThisWeek && (
          <Pressable onPress={() => setMonday(startOfWeek(new Date()))}>
            <Text style={styles.link}>This week</Text>
          </Pressable>
        )}
      </View>

      {error && <Text style={styles.error}>{error}</Text>}
      {!week && loading && <Text style={styles.muted}>Loading…</Text>}

      {week?.days.map((day) => {
        const date = parseDate(day.date);
        const isToday = day.date === todayStr;
        const overloaded = day.free_min !== null && day.task_min > day.free_min;
        const empty = !day.all_day.length && !day.timed.length && !day.tasks.length;
        return (
          <View key={day.date} style={[styles.card, day.past && styles.past]}>
            <View style={styles.dayHeader}>
              <Text style={[styles.dayTitle, isToday && styles.today]}>
                {isToday ? 'TODAY · ' : ''}
                {date.toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric' }).toUpperCase()}
              </Text>
              {day.free_min !== null && (
                <Text style={[styles.load, overloaded && styles.overloaded]}>
                  {hoursLabel(day.task_min)} tasks · {hoursLabel(day.free_min)} free
                </Text>
              )}
            </View>

            {day.all_day.map((event) => (
              <Pressable key={event.id} onPress={() => onOpen('event', event)} style={styles.eventRow}>
                <View style={[styles.dot, { backgroundColor: colorFor(event.category) }]} />
                <Text style={styles.eventTime}>All day</Text>
                <Text style={styles.eventTitle} numberOfLines={1}>{event.title}</Text>
              </Pressable>
            ))}
            {day.timed.map((event) => (
              <Pressable key={event.id} onPress={() => onOpen('event', event)} style={styles.eventRow}>
                <View style={[styles.dot, { backgroundColor: colorFor(event.category) }]} />
                <Text style={styles.eventTime}>{formatTime(event.start_time)}</Text>
                <Text style={styles.eventTitle} numberOfLines={1}>{event.title}</Text>
              </Pressable>
            ))}

            {day.tasks.map((task) => (
              <View key={`${task.id}-${task.preview}`} style={task.preview && styles.preview}>
                <TaskRow
                  task={task}
                  dayStr={day.date}
                  onToggle={task.preview ? undefined : () => finish(task)}
                  onPress={() => onOpen('task', task)}
                />
              </View>
            ))}

            {empty && <Text style={styles.muted}>Nothing scheduled</Text>}
          </View>
        );
      })}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  flex: { flex: 1 },
  container: { padding: 16, gap: 12, paddingBottom: 96 },
  nav: { flexDirection: 'row', alignItems: 'center', gap: 14 },
  arrow: { fontSize: 28, color: theme.accent, fontWeight: '600', marginTop: -4 },
  range: { fontSize: 20, fontWeight: '800', color: theme.text },
  link: { fontSize: 16, color: theme.accent, fontWeight: '600' },
  error: { color: theme.danger },
  muted: { color: theme.muted },
  card: { backgroundColor: theme.card, borderRadius: 12, padding: 14, gap: 2 },
  past: { opacity: 0.5 },
  dayHeader: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'baseline', marginBottom: 6 },
  dayTitle: { fontSize: 13, fontWeight: '700', color: theme.muted, letterSpacing: 0.5 },
  today: { color: theme.accent },
  load: { fontSize: 13, color: theme.muted },
  overloaded: { color: theme.warning, fontWeight: '700' },
  eventRow: { flexDirection: 'row', alignItems: 'center', gap: 8, paddingVertical: 5 },
  dot: { width: 8, height: 8, borderRadius: 4 },
  eventTime: { width: 68, fontSize: 14, color: theme.muted },
  eventTitle: { flex: 1, fontSize: 15, color: theme.text },
  preview: { opacity: 0.45 },
});
