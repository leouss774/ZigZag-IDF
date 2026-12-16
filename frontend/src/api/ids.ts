import { randomUUID } from 'expo-crypto';

/** Client-generated swipe event ID, so a retried request is applied only once. */
export function newEventId(): string {
  return randomUUID();
}
