import { Pressable, StyleSheet, Text, View } from 'react-native';
import { formatShortDate, formatTime, parseDate } from '../dates';
import { theme } from '../constants';

const PRIORITY_LABELS = { 1: 'Low', 2: null, 3: 'High' };

function dueLabel(task, dayStr) {
  if (!task.due_date) return 'Anytime';
  const time = task.due_time.startsWith('23:59') ? null : formatTime(task.due_time);
  const day = task.due_date === dayStr ? null : formatShortDate(parseDate(task.due_date));
  return ['Due', day, time].filter(Boolean).join(' ') || 'Due today';
}

export default function TaskRow({ task, dayStr, done = false, onToggle, onPress }) {
  const details = [dueLabel(task, dayStr), `${task.duration_min} min`];
  if (PRIORITY_LABELS[task.priority]) details.push(PRIORITY_LABELS[task.priority]);
  if (task.repeat !== 'none') details.push('↻');

  return (
    <Pressable style={styles.row} onPress={onPress}>
      <Pressable onPress={onToggle} hitSlop={10} style={[styles.checkbox, done && styles.checked]}>
        {done && <Text style={styles.check}>✓</Text>}
      </Pressable>
      <View style={styles.text}>
        <Text style={[styles.title, done && styles.doneTitle]}>{task.title}</Text>
        <Text style={[styles.details, task.overdue && styles.overdue]}>
          {task.overdue ? 'Overdue · ' : ''}{details.join(' · ')}
        </Text>
      </View>
      {task.priority === 3 && <View style={styles.highDot} />}
    </Pressable>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', alignItems: 'center', gap: 12, paddingVertical: 10 },
  checkbox: { width: 24, height: 24, borderRadius: 12, borderWidth: 2, borderColor: theme.accent, alignItems: 'center', justifyContent: 'center' },
  checked: { backgroundColor: theme.accent },
  check: { color: '#fff', fontSize: 14, fontWeight: '800' },
  doneTitle: { color: theme.muted, textDecorationLine: 'line-through' },
  text: { flex: 1 },
  title: { fontSize: 16, color: theme.text },
  details: { fontSize: 13, color: theme.muted },
  overdue: { color: theme.danger },
  highDot: { width: 8, height: 8, borderRadius: 4, backgroundColor: theme.danger },
});
