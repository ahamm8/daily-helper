import { useState } from 'react';
import { Pressable, StyleSheet, Switch, Text, TextInput, View } from 'react-native';
import Chips from './Chips';
import { COLORS, TYPES, theme } from '../constants';

const LEVELS_1_TO_5 = [1, 2, 3, 4, 5];

export default function ItemForm({ item, onSubmit, onCancel, onDelete }) {
  const [name, setName] = useState(item?.name ?? '');
  const [type, setType] = useState(item?.type ?? 'top');
  const [color, setColor] = useState(item?.color ?? 'black');
  const [warmth, setWarmth] = useState(item?.warmth ?? 3);
  const [formality, setFormality] = useState(item?.formality ?? 2);
  const [rainOk, setRainOk] = useState(item?.rain_ok ?? false);

  async function submit() {
    const saved = await onSubmit({ name: name.trim(), type, color, warmth, formality, rain_ok: rainOk });
    if (saved && !item) setName('');
  }

  return (
    <View style={styles.card}>
      <Text style={styles.title}>{item ? 'Edit item' : 'Add item'}</Text>
      <TextInput
        style={styles.input}
        placeholder="Name (e.g. Gray hoodie)"
        value={name}
        onChangeText={setName}
        returnKeyType="done"
      />
      <Field label="Type"><Chips options={TYPES} value={type} onChange={setType} /></Field>
      <Field label="Color"><Chips options={COLORS} value={color} onChange={setColor} /></Field>
      <Field label="Warmth (1 = light, 5 = heavy)">
        <Chips options={LEVELS_1_TO_5} value={warmth} onChange={setWarmth} />
      </Field>
      <Field label="Formality (1 = lounge, 5 = suit)">
        <Chips options={LEVELS_1_TO_5} value={formality} onChange={setFormality} />
      </Field>
      <View style={styles.switchRow}>
        <Text style={styles.label}>OK in rain</Text>
        <Switch value={rainOk} onValueChange={setRainOk} />
      </View>

      <View style={styles.buttons}>
        <Button label={item ? 'Save' : 'Add'} onPress={submit} disabled={!name.trim()} primary />
        {item && <Button label="Cancel" onPress={onCancel} />}
        {item && <Button label="Delete" onPress={onDelete} danger />}
      </View>
    </View>
  );
}

function Field({ label, children }) {
  return (
    <View style={styles.field}>
      <Text style={styles.label}>{label}</Text>
      {children}
    </View>
  );
}

function Button({ label, onPress, disabled, primary, danger }) {
  return (
    <Pressable
      onPress={onPress}
      disabled={disabled}
      style={[styles.button, primary && styles.primary, disabled && styles.disabled]}
    >
      <Text style={[styles.buttonText, primary && styles.primaryText, danger && styles.dangerText]}>
        {label}
      </Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  card: { backgroundColor: theme.card, borderRadius: 12, padding: 16, margin: 16, gap: 12 },
  title: { fontSize: 20, fontWeight: '700', color: theme.text },
  input: {
    borderWidth: 1,
    borderColor: theme.border,
    borderRadius: 8,
    padding: 12,
    fontSize: 16,
  },
  field: { gap: 6 },
  label: { fontSize: 14, color: theme.muted },
  switchRow: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  buttons: { flexDirection: 'row', gap: 10 },
  button: {
    flex: 1,
    alignItems: 'center',
    paddingVertical: 12,
    borderRadius: 10,
    borderWidth: 1,
    borderColor: theme.border,
  },
  primary: { backgroundColor: theme.accent, borderColor: theme.accent },
  disabled: { opacity: 0.4 },
  buttonText: { fontSize: 16, color: theme.text, fontWeight: '600' },
  primaryText: { color: '#fff' },
  dangerText: { color: '#d33' },
});
