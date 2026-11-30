import { useCallback, useEffect, useRef, useState } from "react";
import { api, Alert, Language, post, State } from "./api";

export type Role = "elderly" | "caregiver" | "family";
export const practice =
  new URLSearchParams(location.search).get("practice") === "1";
export const LANGUAGES: { value: Language; label: string; locale: string }[] = [
  { value: "en", label: "English", locale: "en-IN" },
  { value: "ta", label: "தமிழ்", locale: "ta-IN" },
  { value: "hi", label: "हिन्दी", locale: "hi-IN" },
];
export function uid() {
  return (
    crypto.randomUUID?.() ||
    `local-${Date.now()}-${Math.random().toString(36).slice(2)}`
  );
}
export function sessionFor(role: Role) {
  const key = `sevili-${role}-${localStorage.getItem("sevili-account-" + role) || "guest"}-device`;
  try {
    let id = localStorage.getItem(key);
    if (!id) {
      id = uid();
      localStorage.setItem(key, id);
    }
    return id;
  } catch {
    return uid();
  }
}

export function useCare(role: Role) {
  const [state, setState] = useState<State | null>(null);
  const [connected, setConnected] = useState(false);
  const [error, setError] = useState("");
  const [session] = useState(() => sessionFor(role));
  const [notificationPermission, setNotificationPermission] = useState(
    "Notification" in window ? Notification.permission : "unsupported",
  );
  const notified = useRef(new Set<string>()),
    initialized = useRef(false),
    inFlight = useRef(false);
  const refresh = useCallback(async () => {
    if (inFlight.current) return;
    inFlight.current = true;
    try {
      const next = await api<State>("/state");
      setState(next);
      setConnected(true);
      if (role !== "elderly") {
        const eligible = next.alerts.filter(
          (a) =>
            a.status !== "acknowledged" &&
            (role === "caregiver" || a.status === "escalated"),
        );
        const unseen = eligible.filter(
          (a) => !notified.current.has(`${a.id}:${a.status}`),
        );
        if (
          initialized.current &&
          "Notification" in window &&
          Notification.permission === "granted"
        ) {
          for (const alert of unseen) {
            const title = alert.simulated
              ? "Practice · " + alert.title
              : alert.title;
            try {
              const registration =
                await navigator.serviceWorker?.getRegistration();
              if (registration)
                await registration.showNotification(title, {
                  body: "Open Sevili to review this care request.",
                  tag: alert.id,
                  icon: `/icons/${role}-192.png`,
                });
              else {
                const notice = new Notification(title, {
                  body: "Open Sevili to review this care request.",
                  tag: alert.id,
                });
                notice.onclick = () => {
                  window.focus();
                  notice.close();
                };
              }
            } catch {
              /* Keep live app updates working if this browser blocks system notifications. */
            }
          }
        }
        eligible.forEach((a) => notified.current.add(`${a.id}:${a.status}`));
        initialized.current = true;
        const receipts = eligible
          .filter((a) => !a.deliveries?.[role])
          .map((a) => a.id)
          .slice(0, 100);
        if (receipts.length)
          await post("/receipts", { role, alert_ids: receipts });
      }
    } catch {
      setConnected(false);
    } finally {
      inFlight.current = false;
    }
  }, [role]);
  useEffect(() => {
    let done = false,
      socket: WebSocket | null = null,
      retry: ReturnType<typeof setTimeout> | undefined;
    const connect = () => {
      socket = new WebSocket(
        `${location.protocol === "https:" ? "wss:" : "ws:"}//${location.host}/api/ws?role=${role}`,
      );
      socket.onmessage = () => void refresh();
      socket.onclose = () => {
        if (!done) retry = setTimeout(connect, 2500);
      };
      socket.onerror = () => socket?.close();
    };
    const presence = () =>
      void post("/presence", {
        role,
        session_id: session,
        active: !document.hidden,
      }).catch(() => {});
    void refresh();
    connect();
    presence();
    const poll = setInterval(refresh, 4000),
      heartbeat = setInterval(presence, 10000);
    const online = () => void refresh();
    window.addEventListener("online", online);
    document.addEventListener("visibilitychange", presence);
    return () => {
      done = true;
      socket?.close();
      clearTimeout(retry);
      clearInterval(poll);
      clearInterval(heartbeat);
      window.removeEventListener("online", online);
      document.removeEventListener("visibilitychange", presence);
      void post("/presence", {
        role,
        session_id: session,
        active: false,
      }).catch(() => {});
    };
  }, [refresh, role, session]);
  async function acknowledge(alert: Alert) {
    try {
      await post(`/alerts/${alert.id}/acknowledge`, { role });
      await refresh();
    } catch (e) {
      setError((e as Error).message);
    }
  }
  async function notify() {
    if (!("Notification" in window)) {
      setError(
        "This browser does not support app notifications. Care alerts still appear inside Sevili.",
      );
      return;
    }
    try {
      setNotificationPermission(await Notification.requestPermission());
    } catch {
      setError(
        "Notifications are unavailable. Keep the app open to see care alerts.",
      );
    }
  }
  return {
    state,
    connected,
    error,
    setError,
    session,
    refresh,
    acknowledge,
    notify,
    notificationPermission,
  };
}

export function speak(
  text: string,
  language: Language,
  onNotice: (message: string) => void,
) {
  if (!("speechSynthesis" in window)) {
    onNotice(
      "Spoken replies are unavailable on this device. The response is displayed below.",
    );
    return;
  }
  speechSynthesis.cancel();
  const voices = speechSynthesis.getVoices().filter((v) => v.localService);
  const voice = voices.find((v) => v.lang.startsWith(language));
  if (!voice) {
    onNotice(
      "Install a local system voice for this language to hear spoken replies. The response is displayed below.",
    );
    return;
  }
  const utterance = new SpeechSynthesisUtterance(text);
  utterance.voice = voice;
  utterance.lang = LANGUAGES.find((l) => l.value === language)!.locale;
  utterance.rate = 0.9;
  speechSynthesis.speak(utterance);
}

export function useInstall(role: Role) {
  const [prompt, setPrompt] = useState<{
    prompt: () => Promise<void>;
    userChoice: Promise<{ outcome: string }>;
  } | null>(null);
  const [notice, setNotice] = useState("");
  const [installed, setInstalled] = useState(
    matchMedia("(display-mode: standalone)").matches,
  );
  useEffect(() => {
    const names = {
      elderly: "Sevili Companion",
      caregiver: "Sevili Caregiver",
      family: "Sevili Family",
    };
    document.title = names[role];
    document.documentElement.lang = "en";
    let manifest = document.querySelector<HTMLLinkElement>(
      'link[rel="manifest"]',
    );
    if (!manifest) {
      manifest = document.createElement("link");
      manifest.rel = "manifest";
      document.head.append(manifest);
    }
    manifest.href = `/${role}/manifest.webmanifest`;
    document
      .querySelector('link[rel="apple-touch-icon"]')
      ?.setAttribute("href", `/icons/${role}-192.png`);
    const receive = (event: Event) => {
      event.preventDefault();
      setPrompt(event as unknown as typeof prompt);
    };
    const completed = () => {
      setInstalled(true);
      setPrompt(null);
    };
    window.addEventListener("beforeinstallprompt", receive);
    window.addEventListener("appinstalled", completed);
    return () => {
      window.removeEventListener("beforeinstallprompt", receive);
      window.removeEventListener("appinstalled", completed);
    };
  }, [role]);
  async function install() {
    if (prompt) {
      await prompt.prompt();
      await prompt.userChoice;
      setPrompt(null);
    } else
      setNotice(
        "On iPhone/iPad: open this app in Safari, use Share, then Add to Home Screen. On Android: use the browser menu and Install app or Add to Home screen. Microphone use requires HTTPS or localhost.",
      );
  }
  return { install, installed, notice, setNotice };
}
