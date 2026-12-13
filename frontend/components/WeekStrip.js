import { Pressable, StyleSheet, Text, View } from 'react-native';
import { addDays, startOfWeek, toDateStr, WEEKDAYS } from '../dates';
import { theme } from '../constants';

export default function WeekStrip({ selected, onSelect }) {
  const monday = startOfWeek(selected);
  const days = [0, 1, 2, 3, 4, 5, 6].map((i) => addDays(monday, i));
  const todayStr = toDateStr(new Date());
  const selectedStr = toDateStr(selected);

  return (
    <View style={styles.row}>
      <Pressable onPress={() => onSelect(addDays(selected, -7))} style={styles.arrow}>
        <Text style={styles.arrowText}>‹</Text>
      </Pressable>
      {days.map((day, i) => {
        const dayStr = toDateStr(day);
        const isSelected = dayStr === selectedStr;
        return (
          <Pressable key={dayStr} onPress={() => onSelect(day)} style={[styles.day, isSelected && styles.selected]}>
            <Text style={[styles.weekday, isSelected && styles.selectedText]}>{WEEKDAYS[i][0]}</Text>
            <Text style={[styles.date, isSelected && styles.selectedText, dayStr === todayStr && !isSelected && styles.today]}>
              {day.getDate()}
            </Text>
          </Pressable>
        );
      })}
      <Pressable onPress={() => onSelect(addDays(selected, 7))} style={styles.arrow}>
        <Text style={styles.arrowText}>›</Text>
      </Pressable>
    </View>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', alignItems: 'center', gap: 2 },
  arrow: { paddingHorizontal: 6, paddingVertical: 8 },
  arrowText: { fontSize: 26, color: theme.accent },
  day: { flex: 1, alignItems: 'center', paddingVertical: 6, borderRadius: 10 },
  selected: { backgroundColor: theme.accent },
  weekday: { fontSize: 12, color: theme.muted },
  date: { fontSize: 17, fontWeight: '600', color: theme.text },
  selectedText: { color: '#fff' },
  today: { color: theme.accent },
});
