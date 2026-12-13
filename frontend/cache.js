import AsyncStorage from '@react-native-async-storage/async-storage';

const key = (dateStr) => `day:${dateStr}`;

export async function loadDay(dateStr) {
  const text = await AsyncStorage.getItem(key(dateStr));
  return text ? JSON.parse(text) : null;
}

export async function saveDay(dateStr, data) {
  await AsyncStorage.setItem(key(dateStr), JSON.stringify(data));
}
