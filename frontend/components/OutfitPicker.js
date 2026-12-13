import { useEffect, useState } from 'react';
import { Alert, Modal, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import Chips from './Chips';
import * as api from '../api';
import { TYPES, theme } from '../constants';

export default function OutfitPicker({ initial, onClose, onSaved }) {
  const insets = useSafeAreaInsets();
  const [items, setItems] = useState(null);
  const [chosen, setChosen] = useState(initial);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    api.getItems().then(setItems, (e) => Alert.alert('Could not load wardrobe', e.message));
  }, []);

  function choose(type, id) {
    setChosen((c) => ({ ...c, [type]: c[type] === id ? null : id }));
  }

  async function save() {
    setSaving(true);
    try {
      await api.wearItems(Object.values(chosen).filter(Boolean));
      onSaved();
    } catch (e) {
      Alert.alert('Could not save', e.message);
      setSaving(false);
    }
  }

  const count = Object.values(chosen).filter(Boolean).length;
  const names = Object.fromEntries((items ?? []).map((i) => [i.id, i.name]));

  return (
    <Modal visible animationType="slide" presentationStyle="pageSheet" onRequestClose={onClose}>
      <View style={styles.flex}>
        <View style={styles.header}>
          <Pressable onPress={onClose} hitSlop={10}>
            <Text style={styles.cancel}>Cancel</Text>
          </Pressable>
          <Text style={styles.heading}>Pick my outfit</Text>
          <View style={styles.spacer} />
        </View>
        <ScrollView contentContainerStyle={styles.body}>
          {!items && <Text style={styles.muted}>Loading…</Text>}
          {items &&
            TYPES.map((type) => {
              const clean = items.filter((i) => i.type === type && i.clean);
              return (
                <View key={type} style={styles.card}>
                  <Text style={styles.type}>{type.toUpperCase()}</Text>
                  {clean.length === 0 ? (
                    <Text style={styles.muted}>Nothing clean</Text>
                  ) : (
                    <Chips
                      options={clean.map((i) => i.id)}
                      value={chosen[type] ?? null}
                      onChange={(id) => choose(type, id)}
                      renderLabel={(id) => names[id]}
                    />
                  )}
                </View>
              );
            })}
          <Text style={styles.muted}>Tap a selected item again to skip that slot.</Text>
        </ScrollView>
        <View style={[styles.footer, { paddingBottom: Math.max(insets.bottom, 12) }]}>
          <Pressable
            onPress={save}
            disabled={count === 0 || saving}
            style={[styles.saveButton, (count === 0 || saving) && styles.disabled]}
          >
            <Text style={styles.saveText}>Wear this</Text>
          </Pressable>
        </View>
      </View>
    </Modal>
  );
}

const styles = StyleSheet.create({
  flex: { flex: 1, backgroundColor: theme.bg },
  header: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', padding: 16 },
  heading: { fontSize: 17, fontWeight: '700', color: theme.text },
  cancel: { fontSize: 16, color: theme.accent },
  spacer: { width: 50 },
  body: { padding: 16, gap: 12 },
  card: { backgroundColor: theme.card, borderRadius: 12, padding: 14, gap: 8 },
  type: { fontSize: 12, fontWeight: '700', color: theme.muted, letterSpacing: 0.5 },
  muted: { color: theme.muted },
  footer: { paddingHorizontal: 16, paddingTop: 12, borderTopWidth: StyleSheet.hairlineWidth, borderColor: theme.border },
  saveButton: { backgroundColor: theme.accent, borderRadius: 12, paddingVertical: 15, alignItems: 'center' },
  saveText: { color: '#fff', fontSize: 17, fontWeight: '700' },
  disabled: { opacity: 0.4 },
});
