import { StyleSheet, Text, View } from 'react-native';
import { COLOR_SWATCHES, theme } from '../constants';

export default function OutfitCard({ picks }) {
  return (
    <View style={styles.card}>
      {picks.map(({ item, reason }) => (
        <View key={item.id} style={styles.pick}>
          <View style={[styles.swatch, { backgroundColor: COLOR_SWATCHES[item.color] }]} />
          <View style={styles.text}>
            <Text style={styles.type}>{item.type.toUpperCase()}</Text>
            <Text style={styles.name}>{item.name}</Text>
            {reason ? <Text style={styles.reason}>{reason}</Text> : null}
          </View>
        </View>
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
  card: { backgroundColor: theme.card, borderRadius: 12, paddingHorizontal: 16 },
  pick: {
    flexDirection: 'row',
    gap: 12,
    paddingVertical: 14,
    borderBottomWidth: StyleSheet.hairlineWidth,
    borderBottomColor: theme.border,
  },
  swatch: { width: 28, height: 28, borderRadius: 14, borderWidth: 1, borderColor: theme.border, marginTop: 2 },
  text: { flex: 1, gap: 2 },
  type: { fontSize: 12, color: theme.muted, fontWeight: '600', letterSpacing: 0.5 },
  name: { fontSize: 18, color: theme.text, fontWeight: '600' },
  reason: { fontSize: 14, color: theme.muted },
});
