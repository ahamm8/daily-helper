import { useEffect, useState } from 'react';
import { Alert, FlatList, Image, Pressable, StyleSheet, Text, View } from 'react-native';
import ItemForm from '../components/ItemForm';
import * as api from '../api';
import { COLOR_SWATCHES, theme } from '../constants';

export default function WardrobeScreen() {
  const [items, setItems] = useState([]);
  const [editing, setEditing] = useState(null);
  const [error, setError] = useState(null);

  async function load() {
    try {
      setItems(await api.getItems());
      setError(null);
    } catch (e) {
      setError(e.message);
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function save(fields, photo) {
    let saved;
    try {
      saved = editing
        ? await api.updateItem(editing.id, { ...fields, last_worn: editing.last_worn, clean: editing.clean })
        : await api.addItem(fields);
    } catch (e) {
      Alert.alert('Could not save', e.message);
      return false;
    }
    try {
      if (photo.change === 'new') await api.uploadPhoto(saved.id, photo.uri);
      if (photo.change === 'remove') await api.deletePhoto(saved.id);
    } catch (e) {
      Alert.alert('Saved, but the photo did not update', e.message);
    }
    setEditing(null);
    await load();
    return true;
  }

  function confirmDelete() {
    Alert.alert('Delete item?', editing.name, [
      { text: 'Cancel', style: 'cancel' },
      {
        text: 'Delete',
        style: 'destructive',
        onPress: async () => {
          try {
            await api.deleteItem(editing.id);
            setEditing(null);
            await load();
          } catch (e) {
            Alert.alert('Could not delete', e.message);
          }
        },
      },
    ]);
  }

  async function laundry() {
    try {
      await api.doLaundry();
      await load();
    } catch (e) {
      Alert.alert('Could not update', e.message);
    }
  }

  const dirtyCount = items.filter((i) => !i.clean).length;

  const header = (
    <View>
      <ItemForm
        key={editing?.id ?? 'new'}
        item={editing}
        onSubmit={save}
        onCancel={() => setEditing(null)}
        onDelete={confirmDelete}
      />
      {error && <Text style={styles.error}>{error}</Text>}
      <View style={styles.listHeader}>
        <Text style={styles.heading}>Wardrobe ({items.length})</Text>
        <Pressable onPress={laundry} disabled={dirtyCount === 0}>
          <Text style={[styles.laundry, dirtyCount === 0 && styles.muted]}>
            Did laundry{dirtyCount ? ` (${dirtyCount})` : ''}
          </Text>
        </Pressable>
      </View>
    </View>
  );

  return (
    <FlatList
      data={items}
      keyExtractor={(item) => String(item.id)}
      ListHeaderComponent={header}
      keyboardShouldPersistTaps="handled"
      renderItem={({ item }) => <ItemRow item={item} onPress={() => setEditing(item)} />}
      ListEmptyComponent={!error && <Text style={styles.empty}>No items yet. Add your first one above.</Text>}
    />
  );
}

function ItemRow({ item, onPress }) {
  const details = [item.type, `warmth ${item.warmth}`, `formality ${item.formality}`];
  if (item.rain_ok) details.push('rain-ok');
  if (!item.clean) details.push('in laundry');
  return (
    <Pressable style={styles.row} onPress={onPress}>
      {item.photo_url ? (
        <Image source={{ uri: item.photo_url }} style={styles.thumb} />
      ) : (
        <View style={[styles.swatch, { backgroundColor: COLOR_SWATCHES[item.color] }]} />
      )}
      <View style={styles.rowText}>
        <Text style={styles.name}>{item.name}</Text>
        <Text style={styles.muted}>{details.join(' · ')}</Text>
      </View>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  listHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingHorizontal: 16,
    paddingBottom: 8,
  },
  heading: { fontSize: 18, fontWeight: '700', color: theme.text },
  laundry: { fontSize: 16, color: theme.accent, fontWeight: '600' },
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    backgroundColor: theme.card,
    paddingVertical: 12,
    paddingHorizontal: 16,
    borderBottomWidth: StyleSheet.hairlineWidth,
    borderBottomColor: theme.border,
  },
  swatch: { width: 22, height: 22, borderRadius: 11, borderWidth: 1, borderColor: theme.border, marginHorizontal: 11 },
  thumb: { width: 44, height: 44, borderRadius: 8 },
  rowText: { flex: 1 },
  name: { fontSize: 16, color: theme.text },
  muted: { color: theme.muted },
  empty: { textAlign: 'center', color: theme.muted, padding: 24 },
  error: { color: theme.danger, paddingHorizontal: 16, paddingBottom: 8 },
});
