import { StyleSheet, Text, View } from 'react-native';
import { formatTime, minutesOf } from '../dates';
import { theme } from '../constants';

const clockOf = (isoDateTime) => isoDateTime.slice(11, 16);

function upcoming(day) {
  const events = day.timed.map((e) => ({ title: e.title, start: e.start_time.slice(0, 5), end: e.end_time.slice(0, 5) }));
  const blocks = (day.plan?.blocks ?? []).map((b) => ({
    title: b.parts > 1 ? `${b.title} (${b.part}/${b.parts})` : b.title,
    start: clockOf(b.start),
    end: clockOf(b.end),
    suggested: true,
  }));
  return [...events, ...blocks].sort((a, b) => minutesOf(a.start) - minutesOf(b.start));
}

function untilLabel(minutes) {
  if (minutes < 60) return `in ${minutes} min`;
  const hours = Math.floor(minutes / 60);
  const rest = minutes % 60;
  return `in ${hours}h${rest ? ` ${rest}m` : ''}`;
}

export default function NextUpCard({ day, now }) {
  const nowMinutes = now.getHours() * 60 + now.getMinutes();
  const next = upcoming(day).find((item) => minutesOf(item.end) > nowMinutes);

  return (
    <View style={styles.card}>
      {next ? (
        <>
          <Text style={styles.label}>
            {minutesOf(next.start) <= nowMinutes ? 'NOW' : `NEXT · ${untilLabel(minutesOf(next.start) - nowMinutes).toUpperCase()}`}
          </Text>
          <Text style={styles.title}>{next.title}</Text>
          <Text style={styles.time}>
            {formatTime(next.start)} – {formatTime(next.end)}
            {next.suggested ? ' · suggested' : ''}
          </Text>
        </>
      ) : (
        <Text style={styles.time}>Nothing else on your calendar today.</Text>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  card: { backgroundColor: theme.card, borderRadius: 12, padding: 16, gap: 2, borderLeftWidth: 4, borderLeftColor: theme.accent },
  label: { fontSize: 12, fontWeight: '700', color: theme.accent, letterSpacing: 0.5 },
  title: { fontSize: 20, fontWeight: '700', color: theme.text },
  time: { fontSize: 15, color: theme.muted },
});
