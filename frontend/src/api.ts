export type CareEvent = {
  id: string;
  created_at: string;
  category: string;
  source: string;
  title: string;
  detail: string;
  confirmed: boolean;
  simulated: boolean;
  confidence: number | null;
  metadata: Record<string, unknown>;
};
export type Alert = {
  id: string;
  event_id: string;
  created_at: string;
  title: string;
  detail: string;
  priority: string;
  status: string;
  acknowledged_at: string | null;
  escalated_at: string | null;
  simulated: boolean;
  deliveries?: Record<string, string>;
};
export type Language = "en" | "ta" | "hi";
export type Settings = {
  patient_name: string;
  caregiver_name: string;
  language: Language;
  cough_threshold: number;
  escalation_seconds: number;
  secondary_contact: string;
  retention_days: number;
};
export type Health = {
  status: string;
  models: { acoustic: string; speech: string };
  model_errors: Record<string, string>;
  whisper_model: string;
};
export type State = {
  events: CareEvent[];
  alerts: Alert[];
  settings: Settings;
  summary: {
    cough_windows_today: number;
    care_updates_today: number;
    baseline: number | null;
    baseline_days: number;
  };
  health: Health;
  monitoring: { active: boolean; sessions: number };
  presence: { elderly: boolean; caregiver: boolean; family: boolean };
};
export type Reply = {
  reply?: string;
  action: string;
  pending?: { text: string };
  session_id?: string;
  top_classes?: { label: string; score: number }[];
  label?: string | null;
};

export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
  ) {
    super(message);
  }
}

export async function api<T>(path: string, options?: RequestInit): Promise<T> {
  let simulateOffline = false;
  try {
    simulateOffline =
      new URLSearchParams(location.search).get("practice") === "1" &&
      sessionStorage.getItem("sevili-practice-offline") === "yes";
  } catch {
    /* no session storage */
  }
  if (simulateOffline)
    throw new TypeError("Practice mode: simulated care-server disconnection.");
  const role = ["elderly", "family"].includes(location.pathname.split("/")[1])
    ? location.pathname.split("/")[1]
    : "caregiver";
  const headers = new Headers(options?.headers);
  headers.set("X-Sevili-Role", role);
  headers.set("X-Sevili-Request", "1");
  const response = await fetch("/api" + path, {
    ...options,
    headers,
    credentials: "same-origin",
  });
  if (response.status === 401 && !path.startsWith("/auth/"))
    window.dispatchEvent(new Event("sevili-sign-in"));
  if (!response.ok) {
    let message = `Request failed (${response.status}).`;
    try {
      const body = await response.json();
      message =
        typeof body.detail === "string"
          ? body.detail
          : "Please check the information and try again.";
    } catch {
      /* keep useful HTTP status */
    }
    throw new ApiError(message, response.status);
  }
  return response.json() as Promise<T>;
}

export function post<T>(path: string, body: unknown) {
  return api<T>(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

export function audioForm(
  file: Blob,
  session: string,
  language: string,
  purpose = "report",
  practice = false,
) {
  const form = new FormData();
  form.append("file", file, file instanceof File ? file.name : "recording.wav");
  form.append("session_id", session);
  form.append("language", language);
  form.append("consent", "true");
  form.append("purpose", purpose);
  form.append("practice", String(practice));
  return form;
}

export function time(date: string) {
  return new Date(date).toLocaleTimeString([], {
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function wav(samples: Float32Array, sampleRate: number) {
  const ratio = sampleRate / 16000;
  const length = Math.floor(samples.length / ratio);
  const buffer = new ArrayBuffer(44 + length * 2);
  const view = new DataView(buffer);
  const write = (offset: number, value: string) =>
    [...value].forEach((c, i) => view.setUint8(offset + i, c.charCodeAt(0)));
  write(0, "RIFF");
  view.setUint32(4, 36 + length * 2, true);
  write(8, "WAVE");
  write(12, "fmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, 16000, true);
  view.setUint32(28, 32000, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  write(36, "data");
  view.setUint32(40, length * 2, true);
  for (let i = 0; i < length; i++) {
    const start = Math.floor(i * ratio),
      end = Math.min(samples.length, Math.floor((i + 1) * ratio));
    let value = 0;
    for (let j = start; j < end; j++) value += samples[j];
    value = Math.max(-1, Math.min(1, value / Math.max(1, end - start)));
    view.setInt16(44 + i * 2, value < 0 ? value * 32768 : value * 32767, true);
  }
  return new Blob([buffer], { type: "audio/wav" });
}
