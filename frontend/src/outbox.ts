import { ApiError, post, Reply } from "./api";

export type ReportPayload = {
  text: string;
  session_id: string;
  language: string;
  role: string;
  request_id: string;
  practice: boolean;
};
export type QueuedReport = {
  id: string;
  created: number;
  payload: ReportPayload;
};
const TTL = 24 * 60 * 60 * 1000;
function database(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open("sevili-outbox", 1);
    request.onupgradeneeded = () =>
      request.result.createObjectStore("reports", { keyPath: "id" });
    request.onsuccess = () => resolve(request.result);
    request.onerror = () =>
      reject(new Error("Offline storage is unavailable on this device."));
  });
}
async function transact<T>(
  mode: IDBTransactionMode,
  action: (store: IDBObjectStore) => IDBRequest<T>,
): Promise<T> {
  const db = await database();
  return new Promise((resolve, reject) => {
    const tx = db.transaction("reports", mode);
    const request = action(tx.objectStore("reports"));
    let result: T;
    request.onsuccess = () => {
      result = request.result;
    };
    tx.oncomplete = () => {
      db.close();
      resolve(result);
    };
    tx.onerror = () => {
      db.close();
      reject(new Error("Unable to access offline care updates."));
    };
  });
}
export async function queuedReports(session: string) {
  const reports = await transact<QueuedReport[]>("readonly", (store) =>
    store.getAll(),
  );
  const expired = reports.filter((r) => Date.now() - r.created > TTL);
  for (const report of expired) await removeQueued(report.id);
  return reports
    .filter(
      (r) => r.payload.session_id === session && Date.now() - r.created <= TTL,
    )
    .sort((a, b) => a.created - b.created);
}
export async function removeQueued(id: string) {
  await transact("readwrite", (store) => store.delete(id));
}
export async function sendReport(
  payload: ReportPayload,
  allowOffline: boolean,
  confirming = false,
): Promise<Reply> {
  try {
    return await post<Reply>("/report", payload);
  } catch (error) {
    const connectionFailure =
      error instanceof TypeError ||
      (error instanceof ApiError && error.status >= 500);
    if (!connectionFailure || !allowOffline || confirming) throw error;
    const queue = await queuedReports(payload.session_id);
    if (queue.length >= 25)
      throw new Error(
        "Your offline queue is full. Reconnect or remove an update before saving another.",
      );
    await transact("readwrite", (store) =>
      store.put({ id: payload.request_id, created: Date.now(), payload }),
    );
    return {
      action: "queued",
      reply:
        "This update is saved on this device and has not reached your caregiver. It will be sent when the connection returns. For urgent help, contact someone nearby or local emergency services.",
    };
  }
}
