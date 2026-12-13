import { useState } from 'react';
import {
  Alert, KeyboardAvoidingView, Modal, Pressable, ScrollView, StyleSheet, Switch, Text, TextInput, View,
} from 'react-native';
import DateTimePicker from '@react-native-community/datetimepicker';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import Chips from './Chips';
import * as api from '../api';
import { addDays, mondayIndex, parseDate, timeOn, toDateStr, toTimeStr, WEEKDAYS } from '../dates';
import { theme } from '../constants';

const REPEATS = ['none', 'daily', 'weekdays', 'weekly', 'monthly'];
const REPEAT_LABELS = { none: 'Never', daily: 'Daily', weekdays: 'Weekdays', weekly: 'Weekly', monthly: 'Monthly' };
const DURATIONS = [15, 30, 45, 60, 90, 120, 180];
const PRIORITIES = [1, 2, 3];
const PRIORITY_LABELS = { 1: 'Low', 2: 'Normal', 3: 'High' };
const DEFAULT_SERIES_DAYS = 105;

function nextHour(day) {
  const d = new Date(day);
  const now = new Date();
  d.setHours(now.getHours() + 1, 0, 0, 0);
  return d;
}

function askScope(title) {
  return new Promise((resolve) =>
    Alert.alert(title, 'This is a repeating event.', [
      { text: 'This event', onPress: () => resolve('this') },
      { text: 'This and following', onPress: () => resolve('following') },
      { text: 'All events', onPress: () => resolve('all') },
      { text: 'Cancel', style: 'cancel', onPress: () => resolve(null) },
    ])
  );
}

export default function PlanSheet({ kind: initialKind, item, defaultDate, onClose, onSaved }) {
  const [kind, setKind] = useState(initialKind);
  const [title, setTitle] = useState(item?.title ?? '');
  const [category, setCategory] = useState(item?.category ?? '');
  const [notes, setNotes] = useState(item?.notes ?? '');
  const [repeat, setRepeat] = useState(item?.repeat ?? 'none');
  const baseDate = item?.date ? parseDate(item.date) : item?.due_date ? parseDate(item.due_date) : defaultDate;
  const [weekdays, setWeekdays] = useState(item?.weekdays?.length ? item.weekdays : [mondayIndex(baseDate)]);

  const [date, setDate] = useState(baseDate);
  const [allDay, setAllDay] = useState(item?.all_day ?? false);
  const [start, setStart] = useState(item?.start_time ? timeOn(baseDate, item.start_time) : nextHour(baseDate));
  const [end, setEnd] = useState(
    item?.end_time ? timeOn(baseDate, item.end_time) : new Date(nextHour(baseDate).getTime() + 60 * 60000)
  );
  const [until, setUntil] = useState(
    item?.until ? parseDate(item.until) : item && item.repeat !== 'none' ? null : addDays(baseDate, DEFAULT_SERIES_DAYS)
  );

  const [hasDue, setHasDue] = useState(item ? Boolean(item.due_date) : true);
  const [hasTime, setHasTime] = useState(Boolean(item?.due_time && !item.due_time.startsWith('23:59')));
  const [dueTime, setDueTime] = useState(item?.due_time ? timeOn(baseDate, item.due_time) : timeOn(baseDate, '17:00'));
  const [duration, setDuration] = useState(item?.duration_min ?? 30);
  const [priority, setPriority] = useState(item?.priority ?? 2);
  const [saving, setSaving] = useState(false);

  const insets = useSafeAreaInsets();
  const canSave = Boolean(title.trim()) && !saving;
  const isEvent = kind === 'event';
  const isSeries = Boolean(item?.series_id);
  const canRepeat = isEvent || hasDue;

  function changeStart(d) {
    setStart(d);
    if (toTimeStr(end) <= toTimeStr(d)) setEnd(new Date(d.getTime() + 60 * 60000));
  }

  function eventBody() {
    return {
      title: title.trim(),
      date: toDateStr(date),
      all_day: allDay,
      start_time: allDay ? null : toTimeStr(start),
      end_time: allDay ? null : toTimeStr(end),
      category: category.trim(),
      notes,
      repeat,
      weekdays: repeat === 'weekly' ? weekdays : [],
      until: repeat === 'none' || !until ? null : toDateStr(until),
      task_id: item?.task_id ?? null,
    };
  }

  function taskBody() {
    const effectiveRepeat = hasDue ? repeat : 'none';
    return {
      title: title.trim(),
      due_date: hasDue ? toDateStr(date) : null,
      due_time: hasDue && hasTime ? toTimeStr(dueTime) : null,
      duration_min: duration,
      priority,
      category: category.trim(),
      notes,
      repeat: effectiveRepeat,
      weekdays: effectiveRepeat === 'weekly' ? weekdays : [],
    };
  }

  async function run(action) {
    setSaving(true);
    try {
      await action();
      onSaved();
    } catch (e) {
      Alert.alert('Could not save', e.message);
    } finally {
      setSaving(false);
    }
  }

  async function save() {
    if (isEvent) {
      const body = eventBody();
      if (!item) return run(() => api.addEvent(body));
      const scope = isSeries ? await askScope('Save changes to') : 'this';
      if (scope) run(() => api.updateEvent(item.id, body, scope));
    } else {
      const body = taskBody();
      run(() => (item ? api.updateTask(item.id, body) : api.addTask(body)));
    }
  }

  function finish() {
    run(() => api.completeTask(item.id));
  }

  async function remove() {
    if (isEvent) {
      const scope = isSeries ? await askScope('Delete') : 'this';
      if (scope) run(() => api.deleteEvent(item.id, scope));
    } else {
      run(() => api.deleteTask(item.id));
    }
  }

  return (
    <Modal visible animationType="slide" presentationStyle="pageSheet" onRequestClose={onClose}>
      <KeyboardAvoidingView behavior="padding" style={styles.flex}>
        <View style={styles.header}>
          <Pressable onPress={onClose}><Text style={styles.headerButton}>Cancel</Text></Pressable>
          <Text style={styles.headerTitle}>{item ? 'Edit' : 'New'} {kind}</Text>
          <View style={styles.headerSpacer} />
        </View>

        <ScrollView contentContainerStyle={styles.body} keyboardShouldPersistTaps="handled">
          {!item && <Chips options={['event', 'task']} value={kind} onChange={setKind} renderLabel={(k) => (k === 'event' ? 'Event' : 'Task')} />}

          <TextInput placeholderTextColor={theme.muted} keyboardAppearance="dark" style={styles.titleInput} placeholder="Title" value={title} onChangeText={setTitle} autoFocus={!item} />

          {isEvent ? (
            <View style={styles.card}>
              <PickerRow label="Date" value={date} mode="date" onChange={setDate} />
              <SwitchRow label="All day" value={allDay} onChange={setAllDay} />
              {!allDay && <PickerRow label="Starts" value={start} mode="time" onChange={changeStart} />}
              {!allDay && <PickerRow label="Ends" value={end} mode="time" onChange={setEnd} />}
            </View>
          ) : (
            <View style={styles.card}>
              <SwitchRow label="Due date" value={hasDue} onChange={setHasDue} />
              {hasDue && <PickerRow label="Due" value={date} mode="date" onChange={setDate} />}
              {hasDue && <SwitchRow label="Specific time" value={hasTime} onChange={setHasTime} />}
              {hasDue && hasTime && <PickerRow label="Time" value={dueTime} mode="time" onChange={setDueTime} />}
              {hasDue && !hasTime && <Text style={styles.hint}>Due by 11:59 PM</Text>}
            </View>
          )}

          {canRepeat && (
            <View style={styles.card}>
              <Text style={styles.label}>Repeat</Text>
              {repeat === 'custom' ? (
                <Text style={styles.hint}>Custom repeat. Change the pattern in Google Calendar.</Text>
              ) : (
                <Chips options={REPEATS} value={repeat} onChange={setRepeat} renderLabel={(r) => REPEAT_LABELS[r]} />
              )}
              {repeat === 'weekly' && (
                <Chips options={[0, 1, 2, 3, 4, 5, 6]} value={weekdays} onChange={setWeekdays} multi renderLabel={(d) => WEEKDAYS[d]} />
              )}
              {isEvent && repeat !== 'none' && until && <PickerRow label="Ends on" value={until} mode="date" onChange={setUntil} />}
              {isEvent && repeat !== 'none' && !until && <Text style={styles.hint}>Never ends (set in Google Calendar)</Text>}
            </View>
          )}

          {!isEvent && (
            <View style={styles.card}>
              <Text style={styles.label}>How long?</Text>
              <Chips options={DURATIONS} value={duration} onChange={setDuration} renderLabel={(m) => (m < 60 ? `${m}m` : `${m / 60}h`)} />
              <Text style={styles.label}>Priority</Text>
              <Chips options={PRIORITIES} value={priority} onChange={setPriority} renderLabel={(p) => PRIORITY_LABELS[p]} />
            </View>
          )}

          <View style={styles.card}>
            <TextInput placeholderTextColor={theme.muted} keyboardAppearance="dark" style={styles.input} placeholder="Category (e.g. class, work, gym)" value={category} onChangeText={setCategory} autoCapitalize="none" />
            <TextInput placeholderTextColor={theme.muted} keyboardAppearance="dark" style={[styles.input, styles.notes]} placeholder="Notes" value={notes} onChangeText={setNotes} multiline />
          </View>

          {item && !isEvent && (
            <Pressable onPress={finish} style={styles.deleteButton} disabled={saving}>
              <Text style={styles.finishText}>{item.repeat === 'none' ? 'Mark done' : 'Mark done (moves to next due date)'}</Text>
            </Pressable>
          )}

          {item && (
            <Pressable onPress={remove} style={styles.deleteButton} disabled={saving}>
              <Text style={styles.deleteText}>Delete {kind}</Text>
            </Pressable>
          )}
        </ScrollView>

        <View style={[styles.footer, { paddingBottom: Math.max(insets.bottom, 12) }]}>
          <Pressable onPress={save} disabled={!canSave} style={[styles.saveButton, !canSave && styles.disabled]}>
            <Text style={styles.saveText}>{saving ? 'Saving…' : 'Save'}</Text>
          </Pressable>
        </View>
      </KeyboardAvoidingView>
    </Modal>
  );
}

function PickerRow({ label, value, mode, onChange }) {
  return (
    <View style={styles.row}>
      <Text style={styles.rowLabel}>{label}</Text>
      <DateTimePicker
        themeVariant="dark"
        value={value}
        mode={mode}
        display="compact"
        minuteInterval={5}
        onValueChange={(_, picked) => onChange(picked)}
      />
    </View>
  );
}

function SwitchRow({ label, value, onChange }) {
  return (
    <View style={styles.row}>
      <Text style={styles.rowLabel}>{label}</Text>
      <Switch value={value} onValueChange={onChange} />
    </View>
  );
}

const styles = StyleSheet.create({
  flex: { flex: 1, backgroundColor: theme.bg },
  header: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    padding: 16,
    borderBottomWidth: StyleSheet.hairlineWidth,
    borderBottomColor: theme.border,
    backgroundColor: theme.card,
  },
  headerTitle: { fontSize: 17, fontWeight: '600', color: theme.text, textTransform: 'capitalize' },
  headerButton: { fontSize: 17, color: theme.accent },
  headerSpacer: { width: 56 },
  disabled: { opacity: 0.4 },
  body: { padding: 16, gap: 14, paddingBottom: 48 },
  titleInput: { fontSize: 22, fontWeight: '600', color: theme.text, backgroundColor: theme.card, borderRadius: 12, padding: 14 },
  card: { backgroundColor: theme.card, borderRadius: 12, padding: 14, gap: 10 },
  row: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', minHeight: 36 },
  rowLabel: { fontSize: 16, color: theme.text },
  label: { fontSize: 14, color: theme.muted },
  hint: { fontSize: 13, color: theme.muted },
  input: { borderWidth: 1, borderColor: theme.border, borderRadius: 8, padding: 10, fontSize: 16, color: theme.text },
  notes: { minHeight: 70, textAlignVertical: 'top' },
  deleteButton: { alignItems: 'center', padding: 14, backgroundColor: theme.card, borderRadius: 12 },
  deleteText: { color: theme.danger, fontSize: 16, fontWeight: '600' },
  finishText: { color: theme.success, fontSize: 16, fontWeight: '600' },
  footer: {
    paddingHorizontal: 16,
    paddingTop: 12,
    backgroundColor: theme.card,
    borderTopWidth: StyleSheet.hairlineWidth,
    borderTopColor: theme.border,
  },
  saveButton: { backgroundColor: theme.accent, borderRadius: 12, paddingVertical: 15, alignItems: 'center' },
  saveText: { color: '#fff', fontSize: 17, fontWeight: '700' },
});
