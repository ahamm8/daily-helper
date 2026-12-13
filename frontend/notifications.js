import * as Notifications from 'expo-notifications';
import * as api from './api';

Notifications.setNotificationHandler({
  handleNotification: async () => ({
    shouldShowBanner: true,
    shouldShowList: true,
    shouldPlaySound: false,
    shouldSetBadge: false,
  }),
});

const ALLOWED = [Notifications.IosAuthorizationStatus.AUTHORIZED, Notifications.IosAuthorizationStatus.PROVISIONAL];

async function hasPermission() {
  let settings = await Notifications.getPermissionsAsync();
  if (settings.ios?.status === Notifications.IosAuthorizationStatus.NOT_DETERMINED) {
    settings = await Notifications.requestPermissionsAsync();
  }
  return ALLOWED.includes(settings.ios?.status);
}

export async function syncMorningNotifications() {
  const { enabled, briefs } = await api.getBriefs();
  await Notifications.cancelAllScheduledNotificationsAsync();
  if (!enabled) return 'off';
  if (!(await hasPermission())) return 'denied';
  const now = Date.now();
  let count = 0;
  for (const brief of briefs) {
    const date = new Date(brief.send_at);
    if (date.getTime() <= now) continue;
    await Notifications.scheduleNotificationAsync({
      content: { title: brief.title, body: brief.body },
      trigger: { type: Notifications.SchedulableTriggerInputTypes.DATE, date },
    });
    count += 1;
  }
  return count > 0 ? 'scheduled' : 'none';
}
