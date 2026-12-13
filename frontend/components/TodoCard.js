import { useCallback, useEffect, useState } from 'react';
import { Alert, Pressable, StyleSheet, Text, TextInput, View } from 'react-native';
import DateTimePicker from '@react-native-community/datetimepicker';
import Chips from './Chips';
import TaskRow from './TaskRow';
import * as api from '../api';
import { addDays, toDateStr } from '../dates';
import { theme } from '../constants';

const DUE_OPTIONS = ['none', 'today', 'tomorrow', 'pick'];
const DUE_LABELS = { none: 'No date', today: 'Today', tomorrow: 'Tomorrow', pick: 'Pick date' };
const LENGTHS = [15, 30, 60, 120];
const lengthLabel = (m) => (m < 60 ? `${m}m` : `${m / 60}h`);

const TASK_FIELDS = ['title', 'due_date', 'due_time', 'duration_min', 'priority', 'category', 'notes', 'repeat', 'weekdays'];

export default function TodoCard({ refreshKey }) {
  const [tasks, setTasks] = useState(null);
  const [finished, setFinished] = useState({});
  const [error, setError] = useState(null);
  const [title, setTitle] = useState('');
  const [due, setDue] = useState('today');
  const [picked, setPicked] = useState(addDays(new Date(), 2));
  const [length, setLength] = useState(30);
  const [adding, setAdding] = useState(false);

  const load = useCallback(async () => {
    try {
      const day = await api.getDay(toDateStr(new Date()));
      setTasks(day.tasks);
      setError(null);
    } catch (e) {
      setError(e.message);
    }
  }, []);

  useEffect(() => {
    setFinished({});
    load();
  }, [load, refreshKey]);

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

  function dueDate() {
    if (due === 'today') return toDateStr(new Date());
    if (due === 'tomorrow') return toDateStr(addDays(new Date(), 1));
    if (due === 'pick') return toDateStr(picked);
    return null;
  }

  async function add() {
    setAdding(true);
    try {
      await api.addTask({ title: title.trim(), due_date: dueDate(), duration_min: length });
      setTitle('');
      load();
    } catch (e) {
      Alert.alert('Could not add', e.message);
    } finally {
      setAdding(false);
    }
  }

  const today = toDateStr(new Date());

  return (
    <View style={styles.card}>
      <Text style={styles.heading}>To do</Text>
      {error && <Text style={styles.error}>{error}</Text>}
      {tasks && tasks.length === 0 && <Text style={styles.muted}>Nothing due. Add something below.</Text>}
      {tasks?.map((task) => (
        <TaskRow key={task.id} task={task} dayStr={today} done={!!finished[task.id]} onToggle={() => toggle(task)} />
      ))}

      <View style={styles.form}>
        <TextInput
          style={styles.input}
          placeholder="Add a task"
          value={title}
          onChangeText={setTitle}
          returnKeyType="done"
          onSubmitEditing={() => title.trim() && add()}
        />
        <Chips options={DUE_OPTIONS} value={due} onChange={setDue} renderLabel={(d) => DUE_LABELS[d]} />
        {due === 'pick' && (
          <View style={styles.row}>
            <Text style={styles.label}>Due</Text>
            <DateTimePicker
              value={picked}
              mode="date"
              display="compact"
              minimumDate={new Date()}
              onValueChange={(_, d) => setPicked(d)}
            />
          </View>
        )}
        <Chips options={LENGTHS} value={length} onChange={setLength} renderLabel={lengthLabel} />
        <Pressable
          style={[styles.button, (!title.trim() || adding) && styles.disabled]}
          disabled={!title.trim() || adding}
          onPress={add}
        >
          <Text style={styles.buttonText}>Add task</Text>
        </Pressable>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  card: { backgroundColor: theme.card, borderRadius: 12, padding: 16, gap: 4 },
  heading: { fontSize: 18, fontWeight: '700', color: theme.text, marginBottom: 4 },
  muted: { color: theme.muted },
  error: { color: '#d33' },
  form: { gap: 10, marginTop: 10, paddingTop: 12, borderTopWidth: StyleSheet.hairlineWidth, borderColor: theme.border },
  input: { borderWidth: 1, borderColor: theme.border, borderRadius: 10, padding: 12, fontSize: 16, color: theme.text },
  row: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  label: { fontSize: 16, color: theme.text },
  button: { backgroundColor: theme.accent, borderRadius: 10, paddingVertical: 12, alignItems: 'center' },
  buttonText: { color: '#fff', fontSize: 16, fontWeight: '700' },
  disabled: { opacity: 0.4 },
});
