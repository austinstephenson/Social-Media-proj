import type { DrawingMessage } from "./protocol";

export type ChatMessage = DrawingMessage & {
  peerId: string;
  outgoing: boolean;
  delivery: "sending" | "delivered" | "unconfirmed";
};

export const HISTORY_LIMIT = 100;
let database: Promise<IDBDatabase> | undefined;

function openHistory(): Promise<IDBDatabase> {
  if (!database) {
    database = new Promise<IDBDatabase>((resolve, reject) => {
      const request = indexedDB.open("sketchat-history", 1);
      request.onupgradeneeded = () => {
        request.result.createObjectStore("order");
        request.result.createObjectStore("messages");
      };
      request.onsuccess = () => resolve(request.result);
      request.onerror = () => reject(request.error);
    }).catch(error => {
      database = undefined;
      throw error;
    });
  }
  return database;
}

function completed(transaction: IDBTransaction): Promise<void> {
  return new Promise((resolve, reject) => {
    transaction.oncomplete = () => resolve();
    transaction.onabort = () => reject(transaction.error ?? new Error("History transaction aborted."));
  });
}

export async function readHistory(owner: string, peer: string): Promise<ChatMessage[]> {
  const db = await openHistory();
  const transaction = db.transaction(["order", "messages"]);
  const messages: ChatMessage[] = [];
  const order = transaction.objectStore("order").get([owner, peer]);
  order.onsuccess = () => {
    for (const key of order.result ?? []) {
      const request = transaction.objectStore("messages").get([owner, peer, key]);
      request.onsuccess = () => messages.push(request.result);
    }
  };
  await completed(transaction);
  return messages;
}

// Keep the small arrival-order list and the individual drawings consistent in one transaction.
export async function saveHistory(owner: string, message: ChatMessage, updateOnly = false) {
  const db = await openHistory();
  const transaction = db.transaction(["order", "messages"], "readwrite");
  const orders = transaction.objectStore("order");
  const messages = transaction.objectStore("messages");
  const pair = [owner, message.peerId];
  const key = (message.outgoing ? "out:" : "in:") + message.id;
  const request = orders.get(pair);
  request.onsuccess = () => {
    const keys: string[] = request.result ?? [];
    if (!keys.includes(key)) {
      if (updateOnly) return;
      keys.push(key);
      if (keys.length > HISTORY_LIMIT) messages.delete([...pair, keys.shift()!]);
      orders.put(keys, pair);
    }
    // After a reload there is no live transfer left to acknowledge a pending send.
    const stored = message.delivery === "sending" ? { ...message, delivery: "unconfirmed" } : message;
    messages.put(stored, [...pair, key]);
  };
  await completed(transaction);
}
