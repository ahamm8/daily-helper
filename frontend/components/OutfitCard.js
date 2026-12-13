import { Image, Pressable, StyleSheet, Text, View } from 'react-native';
import { COLOR_SWATCHES, theme } from '../constants';

export default function OutfitCard({ picks, onChange }) {
  return (
    <View style={styles.card}>
      {picks.map(({ item, reason }) => (
        <Pressable key={item.id} style={styles.pick} disabled={!onChange} onPress={() => onChange?.(item)}>
          {item.photo_url ? (
            <Image source={{ uri: item.photo_url }} style={styles.photo} />
          ) : (
            <View style={[styles.swatch, { backgroundColor: COLOR_SWATCHES[item.color] }]} />
          )}
          <View style={styles.text}>
            <Text style={styles.type}>{item.type.toUpperCase()}</Text>
            <Text style={styles.name}>{item.name}</Text>
            {reason ? <Text style={styles.reason}>{reason}</Text> : null}
          </View>
          {onChange && <Text style={styles.chevron}>▾</Text>}
        </Pressable>
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
  card: { backgroundColor: theme.card, borderRadius: 12, paddingHorizontal: 16 },
  pick: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    paddingVertical: 14,
    borderBottomWidth: StyleSheet.hairlineWidth,
    borderBottomColor: theme.border,
  },
  swatch: { width: 28, height: 28, borderRadius: 14, borderWidth: 1, borderColor: theme.border, alignSelf: 'flex-start', marginTop: 2 },
  photo: { width: 56, height: 56, borderRadius: 8 },
  text: { flex: 1, gap: 2 },
  type: { fontSize: 12, color: theme.muted, fontWeight: '600', letterSpacing: 0.5 },
  name: { fontSize: 18, color: theme.text, fontWeight: '600' },
  reason: { fontSize: 14, color: theme.muted },
  chevron: { fontSize: 18, color: theme.accent, paddingHorizontal: 4 },
});
