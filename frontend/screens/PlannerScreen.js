import { useCallback, useEffect, useRef, useState } from 'react';
import { Alert, Pressable, RefreshControl, ScrollView, StyleSheet, Text, View } from 'react-native';
import Chips from '../components/Chips';
import DayTimeline, { colorFor } from '../components/DayTimeline';
import PlanSheet from '../components/PlanSheet';
import TaskRow from '../components/TaskRow';
import WeekStrip from '../components/WeekStrip';
import WeekView from '../components/WeekView';
import * as api from '../api';
import { loadDay, saveDay } from '../cache';
import { formatLongDate, toDateStr } from '../dates';
import { theme } from '../constants';

export default function PlannerScreen() {
  const [selected, setSelected] = useState(new Date());
  const [day, setDay] = useState(null);
  const [loading, setLoading] = useState(false);
  const [offline, setOffline] = useState(false);
  const [sheet, setSheet] = useState(null);
  const [mode, setMode] = useState('day');
  const [weekKey, setWeekKey] = useState(0);

  const dayStr = toDateStr(selected);
  const shownDay = useRef(dayStr);
  shownDay.current = dayStr;
  const isToday = dayStr === toDateStr(new Date());

  const load = useCallback(async (refresh = false) => {
    setLoading(true);
    const cached = await loadDay(dayStr);
    if (cached && shownDay.current === dayStr) setDay(cached);
    try {
      const fresh = await api.getDay(dayStr, refresh);
      await saveDay(dayStr, fresh);
      if (shownDay.current !== dayStr) return;
      setDay(fresh);
      setOffline(false);
    } catch (e) {
      if (shownDay.current !== dayStr) return;
      setOffline(true);
      if (!cached) setDay(null);
    } finally {
      setLoading(false);
    }
  }, [dayStr]);

  useEffect(() => {
    setDay(null);
    load();
  }, [load]);

  async function toggleTask(task) {
    try {
      await api.completeTask(task.id);
      load();
    } catch (e) {
      Alert.alert('Could not update', e.message);
    }
  }

  async function lockIn() {
    try {
      await api.lockPlan(dayStr);
      load();
    } catch (e) {
      Alert.alert('Could not lock in', e.message);
    }
  }

  function closeSheet(saved) {
    setSheet(null);
    if (!saved) return;
    if (mode === 'week') setWeekKey((k) => k + 1);
    else load();
  }

  return (
    <View style={styles.flex}>
      <View style={styles.modeBar}>
        <Chips options={['day', 'week']} value={mode} onChange={setMode} renderLabel={(m) => (m === 'day' ? 'Day' : 'Week')} />
      </View>
      {mode === 'week' ? (
        <WeekView reloadKey={weekKey} onOpen={(kind, item) => setSheet({ kind, item })} />
      ) : (
        <ScrollView
          contentContainerStyle={styles.container}
          refreshControl={<RefreshControl tintColor={theme.muted} refreshing={loading && day !== null} onRefresh={() => load(true)} />}
        >
          <View style={styles.header}>
            <Text style={styles.title}>{formatLongDate(selected)}</Text>
            {!isToday && (
              <Pressable onPress={() => setSelected(new Date())}>
                <Text style={styles.link}>Today</Text>
              </Pressable>
            )}
          </View>
          <WeekStrip selected={selected} onSelect={setSelected} />

          {offline && (
            <Text style={styles.banner}>
              {day ? "Can't reach the server. Showing your saved copy." : "Can't reach the server. Pull down to retry."}
            </Text>
          )}
          {!day && loading && <Text style={styles.muted}>Loading… the first open can take up to a minute while the server wakes up.</Text>}

          {day && (
            <>
              {day.all_day.map((event) => (
                <Pressable
                  key={event.id}
                  onPress={() => setSheet({ kind: 'event', item: event })}
                  style={[styles.allDay, { backgroundColor: colorFor(event.category) }]}
                >
                  <Text style={styles.allDayText}>{event.title}</Text>
                </Pressable>
              ))}

              <View style={styles.card}>
                <Text style={styles.sectionTitle}>To do</Text>
                {day.tasks.length === 0 && <Text style={styles.muted}>Nothing due.</Text>}
                {day.tasks.map((task) => (
                  <TaskRow
                    key={task.id}
                    task={task}
                    dayStr={dayStr}
                    onToggle={() => toggleTask(task)}
                    onPress={() => setSheet({ kind: 'task', item: task })}
                  />
                ))}
              </View>

              {day.plan && (day.plan.blocks.length > 0 || day.plan.unplanned.length > 0) && (
                <View style={styles.card}>
                  <View style={styles.planHeader}>
                    <Text style={styles.sectionTitle}>Suggested plan</Text>
                    {day.plan.blocks.length > 0 && (
                      <Pressable onPress={lockIn}>
                        <Text style={styles.link}>Lock in</Text>
                      </Pressable>
                    )}
                  </View>
                  <Text style={styles.muted}>
                    {day.plan.blocks.length} block{day.plan.blocks.length === 1 ? '' : 's'} on the timeline (dashed).
                  </Text>
                  {day.plan.unplanned.map((u) => (
                    <Text key={u.task_id} style={styles.unplanned}>
                      Not planned: {u.title} ({u.minutes} min), {u.reason}
                    </Text>
                  ))}
                </View>
              )}

              <View style={styles.card}>
                <DayTimeline
                  events={day.timed}
                  planned={day.plan?.blocks ?? []}
                  isToday={isToday}
                  onPressEvent={(event) => setSheet({ kind: 'event', item: event })}
                />
              </View>
            </>
          )}
        </ScrollView>
      )}

      <Pressable style={styles.fab} onPress={() => setSheet({ kind: 'event', item: null })}>
        <Text style={styles.fabText}>+</Text>
      </Pressable>

      {sheet && (
        <PlanSheet
          key={sheet.item?.id ?? 'new'}
          kind={sheet.kind}
          item={sheet.item}
          defaultDate={selected}
          onClose={() => closeSheet(false)}
          onSaved={() => closeSheet(true)}
        />
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  flex: { flex: 1 },
  modeBar: { paddingHorizontal: 16, paddingTop: 12 },
  container: { padding: 16, gap: 14, paddingBottom: 96 },
  header: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'baseline' },
  title: { fontSize: 24, fontWeight: '800', color: theme.text, flexShrink: 1 },
  link: { fontSize: 16, color: theme.accent, fontWeight: '600' },
  banner: { backgroundColor: theme.noteBg, color: theme.noteText, padding: 10, borderRadius: 8 },
  muted: { color: theme.muted },
  allDay: { borderRadius: 8, paddingVertical: 8, paddingHorizontal: 12 },
  allDayText: { color: '#fff', fontWeight: '700' },
  card: { backgroundColor: theme.card, borderRadius: 12, padding: 14 },
  planHeader: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'baseline' },
  unplanned: { color: theme.warning, marginTop: 6 },
  sectionTitle: { fontSize: 17, fontWeight: '700', color: theme.text, marginBottom: 4 },
  fab: {
    position: 'absolute',
    right: 20,
    bottom: 20,
    width: 58,
    height: 58,
    borderRadius: 29,
    backgroundColor: theme.accent,
    alignItems: 'center',
    justifyContent: 'center',
    shadowColor: '#000',
    shadowOpacity: 0.2,
    shadowRadius: 6,
    shadowOffset: { width: 0, height: 3 },
  },
  fabText: { color: '#fff', fontSize: 32, marginTop: -3 },
});
