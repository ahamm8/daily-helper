import { Pressable, StyleSheet, Text, View } from 'react-native';
import { formatTime, minutesOf } from '../dates';
import { theme } from '../constants';

const HOUR_HEIGHT = 56;
const DEFAULT_START_HOUR = 6;
const LABEL_WIDTH = 52;
const CATEGORY_COLORS = ['#2f6fed', '#1aa179', '#e8590c', '#9c36b5', '#d6336c', '#0c8599', '#5c940d'];

export function colorFor(category) {
  if (!category) return theme.accent;
  let sum = 0;
  for (const ch of category.toLowerCase()) sum += ch.charCodeAt(0);
  return CATEGORY_COLORS[sum % CATEGORY_COLORS.length];
}

function layoutColumns(events) {
  const columnEnds = [];
  const placed = events.map((event) => {
    const start = minutesOf(event.start_time);
    const end = minutesOf(event.end_time);
    let column = columnEnds.findIndex((columnEnd) => columnEnd <= start);
    if (column === -1) {
      column = columnEnds.length;
      columnEnds.push(end);
    } else {
      columnEnds[column] = end;
    }
    return { event, start, end, column };
  });
  return { placed, columnCount: Math.max(1, columnEnds.length) };
}

const clockOf = (isoDateTime) => isoDateTime.slice(11, 16);

export default function DayTimeline({ events, planned = [], isToday, onPressEvent }) {
  const earliest = [...events.map((e) => e.start_time), ...planned.map((b) => clockOf(b.start))].map((t) =>
    Math.floor(minutesOf(t) / 60)
  );
  const startHour = Math.min(DEFAULT_START_HOUR, ...earliest);
  const hours = Array.from({ length: 24 - startHour }, (_, i) => startHour + i);
  const top = (minutes) => ((minutes - startHour * 60) / 60) * HOUR_HEIGHT;
  const { placed, columnCount } = layoutColumns(events);
  const now = new Date();
  const nowMinutes = now.getHours() * 60 + now.getMinutes();

  return (
    <View style={{ height: hours.length * HOUR_HEIGHT }}>
      {hours.map((hour) => (
        <View key={hour} style={[styles.hourRow, { top: top(hour * 60) }]}>
          <Text style={styles.hourLabel}>{formatTime(`${hour}:00`)}</Text>
          <View style={styles.hourLine} />
        </View>
      ))}
      <View style={styles.eventsArea}>
        {placed.map(({ event, start, end, column }) => (
          <Pressable
            key={event.id}
            onPress={() => onPressEvent(event)}
            style={[
              styles.event,
              {
                top: top(start),
                height: Math.max(top(end) - top(start) - 2, 22),
                left: `${(column / columnCount) * 100}%`,
                width: `${100 / columnCount}%`,
                backgroundColor: colorFor(event.category),
              },
            ]}
          >
            <Text numberOfLines={1} style={styles.eventTitle}>{event.title}</Text>
            <Text numberOfLines={1} style={styles.eventTime}>
              {formatTime(event.start_time)} – {formatTime(event.end_time)}
            </Text>
          </Pressable>
        ))}
        {planned.map((block) => {
          const start = minutesOf(clockOf(block.start));
          const end = minutesOf(clockOf(block.end));
          return (
            <View
              key={`${block.task_id}-${block.part}`}
              style={[styles.planned, { top: top(start), height: Math.max(top(end) - top(start) - 2, 22) }]}
            >
              <Text numberOfLines={1} style={styles.plannedTitle}>
                {block.title}{block.parts > 1 ? ` (${block.part}/${block.parts})` : ''}
              </Text>
              <Text numberOfLines={1} style={styles.plannedTime}>
                {formatTime(clockOf(block.start))} – {formatTime(clockOf(block.end))} · suggested
              </Text>
            </View>
          );
        })}
        {isToday && nowMinutes >= startHour * 60 && <View style={[styles.nowLine, { top: top(nowMinutes) }]} />}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  hourRow: { position: 'absolute', left: 0, right: 0, flexDirection: 'row', alignItems: 'flex-start' },
  hourLabel: { width: LABEL_WIDTH, fontSize: 11, color: theme.muted, marginTop: -7 },
  hourLine: { flex: 1, height: StyleSheet.hairlineWidth, backgroundColor: theme.border },
  eventsArea: { position: 'absolute', top: 0, bottom: 0, left: LABEL_WIDTH, right: 4 },
  event: { position: 'absolute', borderRadius: 6, paddingHorizontal: 6, paddingVertical: 3, borderWidth: 1, borderColor: '#fff' },
  eventTitle: { color: '#fff', fontWeight: '700', fontSize: 13 },
  eventTime: { color: '#fff', fontSize: 11, opacity: 0.9 },
  planned: {
    position: 'absolute',
    left: 0,
    right: 0,
    borderRadius: 6,
    borderWidth: 1.5,
    borderStyle: 'dashed',
    borderColor: theme.accent,
    backgroundColor: '#eef3fe',
    paddingHorizontal: 6,
    paddingVertical: 3,
  },
  plannedTitle: { color: theme.accent, fontWeight: '700', fontSize: 13 },
  plannedTime: { color: theme.accent, fontSize: 11 },
  nowLine: { position: 'absolute', left: -4, right: 0, height: 2, backgroundColor: '#e03131' },
});
