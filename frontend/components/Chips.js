import { Pressable, StyleSheet, Text, View } from 'react-native';
import { theme } from '../constants';

export default function Chips({ options, value, onChange, renderLabel = String, multi = false }) {
  function press(option) {
    if (!multi) return onChange(option);
    onChange(value.includes(option) ? value.filter((v) => v !== option) : [...value, option]);
  }

  return (
    <View style={styles.row}>
      {options.map((option) => {
        const selected = multi ? value.includes(option) : option === value;
        return (
          <Pressable
            key={String(option)}
            onPress={() => press(option)}
            style={[styles.chip, selected && styles.selected]}
          >
            <Text style={[styles.label, selected && styles.selectedLabel]}>{renderLabel(option)}</Text>
          </Pressable>
        );
      })}
    </View>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  chip: {
    paddingVertical: 8,
    paddingHorizontal: 14,
    borderRadius: 18,
    borderWidth: 1,
    borderColor: theme.border,
    backgroundColor: theme.card,
  },
  selected: { backgroundColor: theme.accent, borderColor: theme.accent },
  label: { color: theme.text, fontSize: 15 },
  selectedLabel: { color: '#fff', fontWeight: '600' },
});
