import { useEffect, useRef, useState } from "react";
import {
  AudioLines,
  Bell,
  Check,
  CheckCheck,
  Clock3,
  HeartHandshake,
  Home,
  LoaderCircle,
  MessageCircle,
  Mic,
  Radio,
  Settings2,
  Square,
  Trash2,
  Upload,
  Volume2,
  VolumeX,
  WifiOff,
  X,
} from "lucide-react";
import { api, audioForm, CareEvent, Language, post, Reply } from "./api";
import { practice, speak, uid, useCare } from "./care";
import {
  AppFooter,
  Brand,
  Connection,
  InstallApp,
  LanguageSelect,
  Notice,
  PracticeBanner,
  Timeline,
} from "./components";
import {
  queuedReports,
  QueuedReport,
  removeQueued,
  sendReport,
} from "./outbox";
import { useAudio } from "./useAudio";

const WORDS = {
  en: {
    hello: "Hello",
    title: "How are you feeling today?",
    intro:
      "I’m here to listen. Tell me about your day, your medicine, or how you feel.",
    talk: "Tap to speak",
    stop: "Finish speaking",
    help: "I need help",
    yes: "Yes, save it",
    no: "No, cancel",
    consent:
      "I agree to process my audio on this Sevili server. Recordings are discarded after processing; care records are saved.",
    listening: "Listen for care sounds",
    medicine: "Medicine update",
    meal: "Meal update",
    water: "Water update",
    okay: "I’m feeling okay",
    reply: "Reply by voice",
  },
  ta: {
    hello: "வணக்கம்",
    title: "இன்று எப்படி உணர்கிறீர்கள்?",
    intro:
      "நான் கேட்கிறேன். உங்கள் நாள், மருந்து அல்லது உடல்நிலை பற்றிச் சொல்லுங்கள்.",
    talk: "பேசத் தொடங்குங்கள்",
    stop: "பேசி முடித்துவிட்டேன்",
    help: "உதவி வேண்டும்",
    yes: "ஆமாம், சேமி",
    no: "இல்லை, ரத்து செய்",
    consent:
      "எனது ஒலியை இந்த செவிலி சர்வரில் செயலாக்க ஒப்புக்கொள்கிறேன். ஒலி பின்னர் நீக்கப்படும்; பராமரிப்பு பதிவுகள் சேமிக்கப்படும்.",
    listening: "பராமரிப்பு ஒலிகளைக் கேளுங்கள்",
    medicine: "மருந்து பதிவு",
    meal: "உணவு பதிவு",
    water: "தண்ணீர் பதிவு",
    okay: "நன்றாக உணர்கிறேன்",
    reply: "குரலில் பதில் சொல்லுங்கள்",
  },
  hi: {
    hello: "नमस्ते",
    title: "आज आप कैसा महसूस कर रहे हैं?",
    intro: "मैं सुन रहा हूँ। अपने दिन, दवा या तबीयत के बारे में बताएं।",
    talk: "बोलने के लिए दबाएं",
    stop: "बात पूरी हुई",
    help: "मुझे मदद चाहिए",
    yes: "हाँ, दर्ज करें",
    no: "नहीं, रद्द करें",
    consent:
      "मैं इस सेविली सर्वर पर अपना ऑडियो प्रोसेस करने की सहमति देता हूँ। ऑडियो बाद में मिटा दिया जाता है; देखभाल रिकॉर्ड सहेजे जाते हैं।",
    listening: "देखभाल की आवाज़ें सुनें",
    medicine: "दवा की जानकारी",
    meal: "खाने की जानकारी",
    water: "पानी की जानकारी",
    okay: "मैं ठीक महसूस कर रहा हूँ",
    reply: "बोलकर जवाब दें",
  },
};
type Conversation = { role: "assistant" | "user"; text: string };
function readOfflinePreference() {
  try {
    return localStorage.getItem("sevili-offline-consent") === "yes";
  } catch {
    return false;
  }
}

export default function ElderlyApp() {
  const care = useCare("elderly");
  const [tab, setTab] = useState<"home" | "updates" | "preferences">("home");
  const [language, setLanguage] = useState<Language>("en");
  const [consent, setConsent] = useState(false),
    [voiceOn, setVoiceOn] = useState(true),
    [busy, setBusy] = useState(false),
    [pending, setPending] = useState(false);
  const [notice, setNotice] = useState(""),
    [text, setText] = useState("");
  const [messages, setMessages] = useState<Conversation[]>([]);
  const [offlineConsent, setOfflineConsent] = useState(readOfflinePreference);
  const [offlineTest, setOfflineTest] = useState(() => {
    try {
      return sessionStorage.getItem("sevili-practice-offline") === "yes";
    } catch {
      return false;
    }
  });
  const [outbox, setOutbox] = useState<QueuedReport[]>([]);
  const languageSet = useRef(false),
    pendingRef = useRef(false),
    syncing = useRef(false),
    restored = useRef(false),
    thread = useRef<HTMLDivElement>(null);
  const copy = WORDS[language];
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [tab]);
  const state = care.state;
  const session = (practice ? "practice-" : "") + care.session;
  const lastReply = [...messages]
    .reverse()
    .find((m) => m.role === "assistant")?.text;
  const checkin = state?.events.find(
    (e) =>
      e.category === "checkin" &&
      !state.events.some(
        (answer) =>
          answer.category === "wellbeing" &&
          answer.metadata.checkin_id === e.id,
      ),
  );
  const helpAlert = state?.alerts.find((a) =>
    state.events.some(
      (e) =>
        e.id === a.event_id &&
        (e.category === "assistance" || e.category === "wellbeing"),
    ),
  );
  const acknowledgement =
    helpAlert &&
    state?.events.find(
      (e) =>
        e.category === "care_response" && e.metadata.alert_id === helpAlert.id,
    );
  function receive(reply: Reply) {
    setPending(reply.action === "confirm");
    pendingRef.current = reply.action === "confirm";
    if (reply.reply) {
      setMessages((m) => [...m, { role: "assistant", text: reply.reply! }]);
      if (voiceOn) speak(reply.reply, language, setNotice);
    }
    void care.refresh();
  }
  const audio = useAudio(
    session,
    language,
    (result) => {
      audio.stopMonitoring();
      setTab("home");
      receive(result);
    },
    care.setError,
    { practice },
  );
  useEffect(() => {
    if (state && !languageSet.current) {
      setLanguage(state.settings.language);
      languageSet.current = true;
    }
  }, [state]);
  useEffect(() => {
    document.documentElement.lang = language;
  }, [language]);
  useEffect(() => {
    thread.current?.scrollTo({
      top: thread.current.scrollHeight,
      behavior: "smooth",
    });
  }, [messages]);
  useEffect(() => () => window.speechSynthesis?.cancel(), []);
  useEffect(() => {
    if (!care.connected || restored.current) return;
    restored.current = true;
    void api<{ pending: { kind: string; text?: string } | null }>(
      `/sessions/${session}/pending`,
    )
      .then((result) => {
        if (result.pending?.kind === "confirmation" && result.pending.text) {
          setPending(true);
          pendingRef.current = true;
          setMessages((m) => [
            ...m,
            {
              role: "assistant",
              text: `Your update “${result.pending!.text}” is waiting for confirmation. Say yes to save or no to cancel.`,
            },
          ]);
        } else if (result.pending?.kind === "followup")
          setMessages((m) => [
            ...m,
            {
              role: "assistant",
              text: "A cough check-in is waiting. How are you feeling, and when did the cough start?",
            },
          ]);
      })
      .catch(() => {});
  }, [care.connected, session]);
  useEffect(() => {
    let disposed = false;
    const sync = async () => {
      if (syncing.current) return;
      syncing.current = true;
      try {
        const queue = await queuedReports(session);
        if (!disposed) setOutbox(queue);
        if (!care.connected || !offlineConsent || pendingRef.current) return;
        for (const report of queue) {
          if (disposed || pendingRef.current) break;
          const reply = await post<Reply>("/report", report.payload);
          await removeQueued(report.id);
          if (!disposed) {
            setMessages((m) => [
              ...m,
              { role: "user", text: report.payload.text },
            ]);
            receive(reply);
            setNotice(
              "Your offline update reached the care server. Confirm routine updates before they become care records.",
            );
            setOutbox(await queuedReports(session));
          }
        }
      } catch {
        /* Keep queued reports on this device until a later connection attempt. */
      } finally {
        syncing.current = false;
      }
    };
    void sync();
    const timer = setInterval(sync, 7000);
    window.addEventListener("online", sync);
    return () => {
      disposed = true;
      clearInterval(timer);
      window.removeEventListener("online", sync);
    };
  }, [care.connected, offlineConsent, session, pending]);
  async function submit(value = text) {
    if (!value.trim() || busy) return;
    audio.stopMonitoring();
    window.speechSynthesis?.cancel();
    setBusy(true);
    care.setError("");
    setText("");
    setMessages((m) => [...m, { role: "user", text: value }]);
    try {
      const reply = await sendReport(
        {
          text: value.trim(),
          session_id: session,
          language,
          role: "elderly",
          request_id: uid(),
          practice,
        },
        offlineConsent,
        pending,
      );
      receive(reply);
      if (reply.action === "queued") setOutbox(await queuedReports(session));
    } catch (e) {
      care.setError((e as Error).message);
      setText(value);
    } finally {
      setBusy(false);
    }
  }
  function startVoice() {
    window.speechSynthesis?.cancel();
    void audio.startVoice((value) => void submit(value));
  }
  async function answerCheckin(event: CareEvent, value: string) {
    setBusy(true);
    try {
      await post("/checkins/respond", { checkin_id: event.id, text: value });
      setMessages((m) => [
        ...m,
        { role: "user", text: value },
        {
          role: "assistant",
          text:
            language === "ta"
              ? "உங்கள் பதில் பதிவு செய்யப்பட்டது."
              : language === "hi"
                ? "आपका जवाब दर्ज कर दिया।"
                : "Your reply has been shared with your care circle.",
        },
      ]);
      await care.refresh();
    } catch (e) {
      care.setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function upload(
    file: File | undefined,
    kind: "classify" | "transcribe",
  ) {
    if (!file) return;
    if (!consent) {
      care.setError("Please agree to audio processing first.");
      return;
    }
    if (file.size > 12 * 1024 * 1024) {
      care.setError("Choose an audio file of 12 MB or less.");
      return;
    }
    setBusy(true);
    try {
      if (kind === "transcribe") {
        const result = await api<{ text: string; care_response?: Reply }>(
          "/audio/transcribe",
          {
            method: "POST",
            body: audioForm(file, session, language, "report", practice),
          },
        );
        if (result.care_response) {
          setMessages((m) => [...m, { role: "user", text: result.text }]);
          receive(result.care_response);
        } else {
          setBusy(false);
          await submit(result.text);
        }
      } else {
        const result = await api<Reply>("/audio/classify", {
          method: "POST",
          body: audioForm(file, session, language, "report", practice),
        });
        if (result.reply) receive(result);
        setNotice(
          result.label
            ? `An unconfirmed ${result.label} sound was observed.`
            : "Audio analysed. No care sound exceeded the detection threshold.",
        );
        await care.refresh();
      }
    } catch (e) {
      care.setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  const speechReady = care.connected && state?.health.models.speech === "ready";
  const acousticReady =
    care.connected && state?.health.models.acoustic === "ready";
  return (
    <div className="mobile-app elder-app">
      <header className="mobile-header">
        <Brand role="elderly" />
        <Connection connected={care.connected} />
      </header>
      {practice && <PracticeBanner />}
      <main className="mobile-main">
        {care.error && (
          <Notice error onClose={() => care.setError("")}>
            {care.error}
          </Notice>
        )}
        {notice && <Notice onClose={() => setNotice("")}>{notice}</Notice>}
        {!care.connected && (
          <Notice error>
            The care server is unavailable. Caregiver alerts cannot be delivered
            right now.{" "}
            {offlineConsent
              ? "Permitted text updates can be queued on this device."
              : "You can enable offline text updates in Preferences."}
          </Notice>
        )}
        {tab === "home" && (
          <>
            <div className="mobile-greeting">
              <div>
                <div className="eyebrow">YOUR EVERYDAY CARE COMPANION</div>
                <h1>
                  {copy.hello}, {state?.settings.patient_name || "Amma"}
                  <span>.</span>
                </h1>
              </div>
              <LanguageSelect value={language} onChange={setLanguage} />
            </div>
            {helpAlert && (
              <section
                className={`help-status ${helpAlert.status === "acknowledged" ? "resolved" : ""}`}
                aria-live="polite"
              >
                <span>
                  {helpAlert.status === "acknowledged" ? (
                    <CheckCheck size={25} />
                  ) : (
                    <Bell size={25} />
                  )}
                </span>
                <div>
                  <strong>
                    {helpAlert.status === "acknowledged"
                      ? "Your alert was acknowledged"
                      : helpAlert.deliveries?.caregiver
                        ? "Your alert reached the caregiver app"
                        : helpAlert.status === "escalated"
                          ? "Your alert needs family attention"
                          : "Your assistance alert is pending"}
                  </strong>
                  <p>
                    {acknowledgement
                      ? String(acknowledgement.metadata.actor) +
                        " acknowledged your request."
                      : helpAlert.deliveries?.family
                        ? "The family app also received the alert."
                        : "Acknowledgement does not mean assistance has arrived. For urgent help, contact someone nearby or local emergency services."}
                  </p>
                  {helpAlert.simulated && <small>Practice alert</small>}
                </div>
              </section>
            )}
            {checkin && (
              <section className="checkin-card">
                <MessageCircle size={25} />
                <div>
                  <h2>Someone is checking in.</h2>
                  <p>{checkin.detail}</p>
                  {checkin.simulated && <small>Practice check-in</small>}
                  <div className="button-row">
                    <button
                      className="button primary"
                      disabled={busy}
                      onClick={() => void answerCheckin(checkin, copy.okay)}
                    >
                      <Check size={17} />
                      {copy.okay}
                    </button>
                    <button
                      className="button secondary"
                      disabled={
                        !consent ||
                        !speechReady ||
                        audio.recording ||
                        audio.processing ||
                        busy
                      }
                      onClick={() => {
                        window.speechSynthesis?.cancel();
                        void audio.startVoice(
                          (value) => void answerCheckin(checkin, value),
                        );
                      }}
                    >
                      <Mic size={17} />
                      {copy.reply}
                    </button>
                  </div>
                </div>
              </section>
            )}
            <section className="elder-voice card">
              <div className="voice-topline">
                <span>
                  <Radio size={16} />
                  {audio.monitoring
                    ? "Listening session active"
                    : "Listening is paused"}
                </span>
                <button
                  className="icon-button"
                  aria-label={
                    voiceOn ? "Mute spoken replies" : "Enable spoken replies"
                  }
                  onClick={() => {
                    setVoiceOn(!voiceOn);
                    window.speechSynthesis?.cancel();
                  }}
                >
                  {voiceOn ? <Volume2 size={22} /> : <VolumeX size={22} />}
                </button>
              </div>
              <div
                className={`voice-orb ${audio.monitoring || audio.recording ? "active" : ""}`}
                style={{ "--level": audio.level } as React.CSSProperties}
              >
                <div />
                <div />
                <span>
                  <AudioLines size={54} />
                </span>
              </div>
              <h2 lang={language}>{copy.title}</h2>
              <p className="voice-intro" lang={language}>
                {copy.intro}
              </p>
              <button
                className={`large-mic ${audio.recording ? "recording" : ""}`}
                disabled={
                  busy ||
                  audio.processing ||
                  !consent ||
                  (!audio.recording && !speechReady)
                }
                onClick={() =>
                  audio.recording ? audio.stopVoice() : startVoice()
                }
              >
                {audio.processing ? (
                  <LoaderCircle size={28} className="spin" />
                ) : audio.recording ? (
                  <Square size={27} />
                ) : (
                  <Mic size={30} />
                )}
                <span>
                  {audio.processing
                    ? "Understanding your words…"
                    : audio.recording
                      ? copy.stop
                      : copy.talk}
                </span>
              </button>
              <small className="voice-helper">
                {audio.recording
                  ? "Recording · up to 20 seconds"
                  : "Routine updates are read back before saving."}
              </small>
              {!consent && (
                <label className="consent elder-consent">
                  <input
                    type="checkbox"
                    checked={consent}
                    onChange={(e) => setConsent(e.target.checked)}
                  />
                  <span lang={language}>{copy.consent}</span>
                </label>
              )}
              {state && care.connected && !speechReady && (
                <p className="model-notice">
                  Speech model: {state.health.models.speech}. You can type an
                  update below.
                </p>
              )}
            </section>
            {(messages.length > 0 || pending) && (
              <section
                className="elder-conversation card"
                aria-label="Your conversation"
              >
                <div className="section-heading">
                  <h2>Sevili is listening</h2>
                  <button
                    className="icon-button"
                    aria-label="Read the last response aloud"
                    onClick={() =>
                      lastReply && speak(lastReply, language, setNotice)
                    }
                  >
                    <Volume2 size={20} />
                  </button>
                </div>
                <div className="message-thread" ref={thread} aria-live="polite">
                  {messages.map((message, i) => (
                    <div className={`message ${message.role}`} key={i}>
                      <small>
                        {message.role === "assistant" ? "SEVILI" : "YOU"}
                      </small>
                      <p>{message.text}</p>
                    </div>
                  ))}
                </div>
                {pending && (
                  <div className="confirmation-actions">
                    <button
                      className="button primary"
                      disabled={busy}
                      onClick={() =>
                        void submit(
                          language === "ta"
                            ? "ஆமாம்"
                            : language === "hi"
                              ? "हाँ"
                              : "yes",
                        )
                      }
                    >
                      <Check size={20} />
                      {copy.yes}
                    </button>
                    <button
                      className="button secondary"
                      disabled={busy}
                      onClick={() =>
                        void submit(
                          language === "ta"
                            ? "இல்லை"
                            : language === "hi"
                              ? "नहीं"
                              : "no",
                        )
                      }
                    >
                      <X size={19} />
                      {copy.no}
                    </button>
                  </div>
                )}
              </section>
            )}
            <div className="care-shortcuts">
              <button
                onClick={() => {
                  setText(
                    language === "ta"
                      ? "மாத்திரை "
                      : language === "hi"
                        ? "दवा "
                        : "Medicine update: ",
                  );
                  setNotice(
                    "Tell Sevili the exact update by voice, or complete the text below.",
                  );
                }}
              >
                <span>◷</span>
                {copy.medicine}
              </button>
              <button
                onClick={() => {
                  setText(
                    language === "ta"
                      ? "உணவு "
                      : language === "hi"
                        ? "खाना "
                        : "Meal update: ",
                  );
                  setNotice(
                    "Tell Sevili about your meal by voice, or complete the text below.",
                  );
                }}
              >
                <span>◌</span>
                {copy.meal}
              </button>
              <button
                onClick={() => {
                  setText(
                    language === "ta"
                      ? "தண்ணீர் "
                      : language === "hi"
                        ? "पानी "
                        : "Water update: ",
                  );
                  setNotice(
                    "Tell Sevili about your water intake by voice, or complete the text below.",
                  );
                }}
              >
                <span>◡</span>
                {copy.water}
              </button>
            </div>
            <details className="type-update card" open={!!text}>
              <summary>
                <MessageCircle size={18} />
                Prefer to type or correct an update?
              </summary>
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  void submit();
                }}
              >
                <label className="sr-only" htmlFor="elder-update">
                  Your care update
                </label>
                <textarea
                  id="elder-update"
                  value={text}
                  onChange={(e) => setText(e.target.value)}
                  maxLength={2000}
                  rows={3}
                  placeholder="Tell Sevili about your day…"
                />
                <button
                  className="button primary"
                  disabled={busy || !text.trim()}
                >
                  Share my update
                </button>
              </form>
            </details>
            <section className="passive-card card">
              <div>
                <span className="soft-icon">
                  <Radio size={24} />
                </span>
                <div>
                  <h2>{copy.listening}</h2>
                  <p>Cough sounds can prompt a gentle check-in.</p>
                </div>
                <button
                  className={`toggle ${audio.monitoring ? "on" : ""}`}
                  role="switch"
                  aria-checked={audio.monitoring}
                  aria-label="Passive sound monitoring"
                  disabled={
                    !consent ||
                    !acousticReady ||
                    audio.recording ||
                    audio.processing ||
                    busy
                  }
                  onClick={() => {
                    if (audio.monitoring) audio.stopMonitoring();
                    else {
                      window.speechSynthesis?.cancel();
                      void audio.startMonitoring();
                    }
                  }}
                >
                  <span />
                </button>
              </div>
              <small>{audio.observation}</small>
              <p className="fine-print">
                Keep this app visible. Monitoring pauses when the app is hidden
                or interrupted. This is not continuous background protection.
              </p>
            </section>
            {outbox.length > 0 && (
              <section className="card outbox-card">
                <h2>
                  <WifiOff size={21} />
                  {outbox.length} update{outbox.length > 1 ? "s" : ""} waiting
                  on this device
                </h2>
                <p>
                  These have not reached your caregiver. They are sent while
                  this app is open after the connection returns, and routine
                  reports still need confirmation.
                </p>
                {outbox.map((report) => (
                  <div className="queued-update" key={report.id}>
                    <span>
                      {report.payload.text}
                      <small>{new Date(report.created).toLocaleString()}</small>
                    </span>
                    <button
                      className="icon-button"
                      aria-label={`Remove queued update ${report.payload.text}`}
                      onClick={() =>
                        void removeQueued(report.id).then(async () =>
                          setOutbox(await queuedReports(session)),
                        )
                      }
                    >
                      <Trash2 size={18} />
                    </button>
                  </div>
                ))}
              </section>
            )}
            <button
              className="elder-help"
              disabled={busy}
              onClick={() => void submit(copy.help)}
            >
              <HeartHandshake size={27} />
              {copy.help}
              <Bell size={23} />
            </button>
            <p className="help-explainer">
              Creates an alert in your care circle. For urgent help, contact
              someone nearby or local emergency services.
            </p>
          </>
        )}
        {tab === "updates" && (
          <>
            <div className="mobile-page-title">
              <span className="eyebrow">SHARED WITH YOUR CARE CIRCLE</span>
              <h1>Your day, remembered.</h1>
              <p>Your updates and your family’s replies, together.</p>
            </div>
            <section className="card">
              <Timeline
                events={
                  state?.events.filter((e) =>
                    [
                      "medication",
                      "meal",
                      "hydration",
                      "wellbeing",
                      "care_response",
                      "care_note",
                      "symptom",
                    ].includes(e.category),
                  ) || []
                }
              />
            </section>
          </>
        )}
        {tab === "preferences" && (
          <>
            <div className="mobile-page-title">
              <span className="eyebrow">MAKE YOURSELF AT HOME</span>
              <h1>Your companion.</h1>
            </div>
            <section className="card preference-card">
              <h2>Voice and listening</h2>
              <LanguageSelect value={language} onChange={setLanguage} />
              <label className="consent">
                <input
                  type="checkbox"
                  checked={consent}
                  onChange={(e) => {
                    setConsent(e.target.checked);
                    if (!e.target.checked) {
                      audio.stopMonitoring();
                      audio.cancelVoice();
                    }
                  }}
                />
                <span>{copy.consent}</span>
              </label>
              <button
                className="button secondary"
                onClick={() => {
                  setVoiceOn(!voiceOn);
                  window.speechSynthesis?.cancel();
                }}
              >
                {voiceOn ? <Volume2 size={18} /> : <VolumeX size={18} />}Spoken
                replies {voiceOn ? "on" : "off"}
              </button>
            </section>
            <section className="card preference-card">
              <h2>Offline text updates</h2>
              {practice && (
                <label className="consent">
                  <input
                    type="checkbox"
                    checked={offlineTest}
                    onChange={(e) => {
                      setOfflineTest(e.target.checked);
                      try {
                        sessionStorage.setItem(
                          "sevili-practice-offline",
                          e.target.checked ? "yes" : "no",
                        );
                      } catch {}
                      void care.refresh();
                    }}
                  />
                  <span>
                    Practice: simulate a disconnected care server in this app
                    only.
                  </span>
                </label>
              )}
              <label className="consent">
                <input
                  type="checkbox"
                  checked={offlineConsent}
                  onChange={(e) => {
                    setOfflineConsent(e.target.checked);
                    try {
                      localStorage.setItem(
                        "sevili-offline-consent",
                        e.target.checked ? "yes" : "no",
                      );
                    } catch {
                      /* session-only preference */
                    }
                  }}
                />
                <span>
                  I allow pending text care updates to be stored on this device
                  for up to 24 hours and sent when this app reconnects. Raw
                  audio is not stored.
                </span>
              </label>
              <p className="fine-print">
                Up to 25 updates. Voice recognition requires the care server.
                Offline assistance requests are not delivered until
                reconnection.
              </p>
            </section>
            <section className="card preference-card">
              <h2>Add your companion to your phone</h2>
              <p>
                Install this app for its own home-screen icon and a focused
                mobile experience.
              </p>
              <InstallApp role="elderly" />
            </section>
            <section className="card preference-card">
              <h2>Try an audio recording</h2>
              <p>
                Use a speech or sound recording when a microphone is
                unavailable. Maximum 12 MB; first 30 seconds.
              </p>
              <div className="button-row">
                {(["transcribe", "classify"] as const).map((kind) => (
                  <label className="button secondary upload" key={kind}>
                    <Upload size={17} />
                    {kind === "transcribe" ? "Upload speech" : "Analyse sounds"}
                    <input
                      type="file"
                      accept="audio/*"
                      disabled={busy}
                      onChange={(e) => {
                        void upload(e.target.files?.[0], kind);
                        e.target.value = "";
                      }}
                    />
                  </label>
                ))}
              </div>
            </section>
            <a className="text-button" href="/">
              Choose another Sevili app
            </a>
          </>
        )}
        <AppFooter />
      </main>
      <nav className="mobile-tabs" aria-label="Companion navigation">
        <button
          className="help-tab"
          disabled={busy}
          onClick={() => {
            audio.cancelVoice();
            void submit(copy.help);
          }}
        >
          <HeartHandshake size={24} />
          {language === "ta" ? "உதவி" : language === "hi" ? "मदद" : "Help"}
        </button>
        <button
          className={tab === "home" ? "selected" : ""}
          onClick={() => setTab("home")}
        >
          <Home size={22} />
          Home
        </button>
        <button
          className={tab === "updates" ? "selected" : ""}
          onClick={() => setTab("updates")}
        >
          <Clock3 size={22} />
          My updates
        </button>
        <button
          className={tab === "preferences" ? "selected" : ""}
          onClick={() => setTab("preferences")}
        >
          <Settings2 size={22} />
          Preferences
        </button>
      </nav>
    </div>
  );
}
