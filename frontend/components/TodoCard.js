import { useEffect, useState } from 'react';
import { Alert, Pressable, StyleSheet, Text, View } from 'react-native';
import TaskRow from './TaskRow';
import * as api from '../api';
import { toDateStr } from '../dates';
import { theme } from '../constants';

const TASK_FIELDS = ['title', 'due_date', 'due_time', 'duration_min', 'priority', 'category', 'notes', 'repeat', 'weekdays'];

export default function TodoCard({ tasks, onAdd, onOpen }) {
  const [finished, setFinished] = useState({});

  useEffect(() => setFinished({}), [tasks]);

  async function toggle(task) {
    try {
      if (finished[task.id]) {
        if (task.repeat === 'none') await api.reopenTask(task.id);
        else await api.updateTask(task.id, Object.fromEntries(TASK_FIELDS.map((f) => [f, task[f]])));
        setFinished(({ [task.id]: _, ...rest }) => rest);
      } else {
        await api.completeTask(task.id);
        setFinished((f) => ({ ...f, [task.id]: true }));
      }
    } catch (e) {
      Alert.alert('Could not update', e.message);
    }
  }

  return (
    <View style={styles.card}>
      <View style={styles.header}>
        <Text style={styles.heading}>To do</Text>
        <Pressable onPress={onAdd} hitSlop={10}>
          <Text style={styles.add}>+ Add</Text>
        </Pressable>
      </View>
      {tasks.length === 0 && <Text style={styles.muted}>Nothing to do. Nice.</Text>}
      {tasks.map((task) => (
        <TaskRow
          key={task.id}
          task={task}
          dayStr={toDateStr(new Date())}
          done={!!finished[task.id]}
          onToggle={() => toggle(task)}
          onPress={() => onOpen(task)}
        />
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
  card: { backgroundColor: theme.card, borderRadius: 12, padding: 16, gap: 2 },
  header: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'baseline', marginBottom: 4 },
  heading: { fontSize: 18, fontWeight: '700', color: theme.text },
  add: { fontSize: 16, fontWeight: '600', color: theme.accent },
  muted: { color: theme.muted },
});
