import { useEffect, useState } from "react";
import {
  Activity,
  AudioLines,
  Bell,
  Check,
  CheckCheck,
  ChevronDown,
  ClipboardList,
  Clock3,
  HeartHandshake,
  LayoutDashboard,
  LoaderCircle,
  Menu,
  MessageCircle,
  Mic,
  Plus,
  Radio,
  Settings2,
  ShieldCheck,
  Smartphone,
  Sparkles,
  Square,
  Users,
  X,
} from "lucide-react";
import { api, Language, post, Reply, Settings } from "./api";
import { practice, speak, useCare } from "./care";
import {
  AlertCards,
  AppFooter,
  AppLinks,
  Badge,
  Brand,
  CareCircle,
  Connection,
  Empty,
  ExportButton,
  InstallApp,
  Notice,
  PracticeBanner,
  Timeline,
} from "./components";
import { useAudio } from "./useAudio";

type Tab = "overview" | "timeline" | "alerts" | "circle" | "settings";
const tabs = [
  { id: "overview", label: "Overview", icon: LayoutDashboard },
  { id: "timeline", label: "Care timeline", icon: Clock3 },
  { id: "alerts", label: "Care alerts", icon: Bell },
  { id: "circle", label: "Care circle", icon: Users },
  { id: "settings", label: "Care settings", icon: Settings2 },
] as const;

export default function CaregiverApp() {
  const care = useCare("caregiver");
  const state = care.state;
  const [tab, setTab] = useState<Tab>("overview"),
    [menu, setMenu] = useState(false),
    [filter, setFilter] = useState("all");
  const [note, setNote] = useState(""),
    [notice, setNotice] = useState(""),
    [busy, setBusy] = useState(false),
    [question, setQuestion] = useState(""),
    [answer, setAnswer] = useState(""),
    [consent, setConsent] = useState(false),
    [showPractice, setShowPractice] = useState(false);
  const [language] = useState<Language>("en");
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [tab]);
  const voice = useAudio(care.session, language, () => {}, care.setError, {
    purpose: "query",
    practice,
  });
  const active = state?.alerts.filter((a) => a.status !== "acknowledged") || [];
  const events =
    state?.events.filter(
      (e) =>
        filter === "all" ||
        (filter === "real"
          ? !e.simulated
          : filter === "demo"
            ? e.simulated
            : e.category === filter),
    ) || [];
  function choose(next: Tab) {
    setTab(next);
    setMenu(false);
  }
  async function query(value = question) {
    if (!value.trim()) return;
    setBusy(true);
    try {
      const result = await post<{ answer: string; event_ids: string[] }>(
        "/query",
        { text: value },
      );
      setAnswer(result.answer);
      setQuestion(value);
      speak(result.answer, "en", setNotice);
    } catch (e) {
      care.setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function saveNote() {
    setBusy(true);
    try {
      await post("/notes", { role: "caregiver", text: note, practice });
      setNote("");
      setNotice("Care note shared with the care circle.");
      await care.refresh();
    } catch (e) {
      care.setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function checkin() {
    setBusy(true);
    try {
      await post("/checkins", { role: "caregiver", practice });
      setNotice(
        "Check-in requested. It will appear in the elderly companion app.",
      );
      await care.refresh();
    } catch (e) {
      care.setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function demo(scenario: string) {
    setBusy(true);
    try {
      const result = await post<Reply>("/demo", {
        scenario,
        session_id: care.session,
        language: "en",
      });
      if (scenario === "medication" && result.session_id)
        await post("/report", {
          text: "yes",
          session_id: result.session_id,
          practice: true,
        });
      setNotice("Labelled practice records added to the shared timeline.");
      await care.refresh();
    } catch (e) {
      care.setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  const overview = (
    <>
      <div className="page-heading">
        <div>
          <div className="eyebrow">YOUR CAREGIVER WORKSPACE</div>
          <h1>
            A clearer picture of care<span>.</span>
          </h1>
          <p>
            Daily updates, meaningful observations, and the people who make care
            possible.
          </p>
        </div>
        <button
          className="button secondary"
          onClick={() => setShowPractice(!showPractice)}
        >
          <Sparkles size={17} />
          Practice journeys
        </button>
      </div>
      <div className="caregiver-hero">
        <section className="card patient-card">
          <div className="patient-top">
            <span className="patient-avatar">
              <HeartHandshake size={36} />
            </span>
            <div>
              <span className="eyebrow">CARING FOR</span>
              <h2>{state?.settings.patient_name || "Amma"}</h2>
              <p>Your loved one’s connected care space.</p>
            </div>
            <button
              className="icon-button"
              aria-label="Edit care profile"
              onClick={() => choose("settings")}
            >
              <Settings2 size={20} />
            </button>
          </div>
          <div className="patient-monitor">
            <Radio size={22} />
            <div>
              <strong>
                {state?.monitoring.active
                  ? "Listening session active"
                  : "Listening is paused"}
              </strong>
              <small>
                {state?.monitoring.active
                  ? "A foreground companion is sending observations."
                  : "The elderly app can start a consented listening session."}
              </small>
            </div>
            <Badge tone={state?.monitoring.active ? "green" : ""}>
              {state?.monitoring.active ? "Active" : "Inactive"}
            </Badge>
          </div>
          <a
            className="patient-link"
            href="/elderly/"
            target="_blank"
            rel="noreferrer"
          >
            <Smartphone size={18} />
            Open the elderly companion
            <Plus size={17} />
          </a>
        </section>
        <section className="care-promo">
          <div>
            <span className="eyebrow">A DIFFERENT SPACE FOR EVERY PERSON</span>
            <h2>
              One care circle.
              <br />
              Three connected experiences.
            </h2>
            <p>
              Let your loved one speak naturally. Keep the details here.
              <br />
              Share the moments that matter with family.
            </p>
            <button className="button light" onClick={() => choose("circle")}>
              <Users size={18} />
              Connect your care circle
            </button>
          </div>
          <span className="promo-symbol">
            <AudioLines size={62} />
          </span>
        </section>
      </div>
      <div className="stat-grid">
        <Stat
          icon={<AudioLines />}
          label="Cough observations"
          value={state?.summary.cough_windows_today || 0}
          note="Detected audio windows today · UTC"
        />
        <Stat
          icon={<ClipboardList />}
          label="Care updates"
          value={state?.summary.care_updates_today || 0}
          note="Confirmed reports today · UTC"
        />
        <Stat
          icon={<Bell />}
          label="Needs attention"
          value={active.filter((a) => !a.simulated).length}
          note="Open alerts · excludes practice"
        />
        <Stat
          icon={<Activity />}
          label="Personal cough baseline"
          value={state?.summary.baseline ?? "—"}
          note={
            state?.summary.baseline == null
              ? `${state?.summary.baseline_days || 0}/3 historical days to establish`
              : "Average observations per recorded day"
          }
        />
      </div>
      <div className="dashboard-columns">
        <div className="section-stack">
          <section className="card">
            <div className="section-heading">
              <div>
                <h2>Moments that matter</h2>
                <p>A shared story of everyday care.</p>
              </div>
              <button
                className="text-button"
                onClick={() => choose("timeline")}
              >
                View timeline
              </button>
            </div>
            <Timeline events={state?.events.slice(0, 5) || []} compact />
          </section>
          <section className="card care-note">
            <div className="section-heading">
              <h2>Leave a care note</h2>
              <MessageCircle size={21} />
            </div>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                void saveNote();
              }}
            >
              <label className="sr-only" htmlFor="caregiver-note">
                Caregiver note
              </label>
              <textarea
                id="caregiver-note"
                value={note}
                onChange={(e) => setNote(e.target.value)}
                maxLength={2000}
                rows={3}
                placeholder="Share an observation or handover update…"
              />
              <div>
                <span>Visible in the elderly and family apps.</span>
                <button
                  className="button primary"
                  disabled={busy || !note.trim()}
                >
                  <Plus size={17} />
                  Share care note
                </button>
              </div>
            </form>
          </section>
        </div>
        <div className="section-stack">
          <section className="card">
            <div className="section-heading">
              <h2>A little attention</h2>
              <Badge tone="amber">{active.length}</Badge>
            </div>
            {active.length ? (
              <>
                <AlertCards
                  alerts={active.slice(0, 2)}
                  onAcknowledge={care.acknowledge}
                />
                <button
                  className="button secondary panel-button"
                  onClick={() => choose("alerts")}
                >
                  Review all alerts
                </button>
              </>
            ) : (
              <Empty
                icon={<CheckCheck size={27} />}
                title="No open alerts"
                text="Requests needing a human check-in will appear here."
              />
            )}
          </section>
          <section className="card grounded-query">
            <div className="section-heading">
              <h2>Ask about recorded care</h2>
              <Sparkles size={21} />
            </div>
            <div className="query-content">
              <p>
                Ask about today’s cough observations, medicine reports, or
                meals.
              </p>
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  void query();
                }}
              >
                <label className="sr-only" htmlFor="care-question">
                  Question about care records
                </label>
                <input
                  id="care-question"
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                  placeholder="How many cough observations today?"
                  maxLength={1000}
                />
                <div className="button-row">
                  <button
                    className="button primary"
                    disabled={busy || !question.trim()}
                  >
                    Ask Sevili
                  </button>
                  <button
                    type="button"
                    className="button secondary"
                    disabled={
                      !consent ||
                      busy ||
                      voice.processing ||
                      state?.health.models.speech !== "ready"
                    }
                    onClick={() =>
                      voice.recording
                        ? voice.stopVoice()
                        : void voice.startVoice((value) => void query(value))
                    }
                  >
                    {voice.processing ? (
                      <LoaderCircle className="spin" size={17} />
                    ) : voice.recording ? (
                      <Square size={17} />
                    ) : (
                      <Mic size={17} />
                    )}{" "}
                    {voice.recording ? "Finish" : "Ask by voice"}
                  </button>
                </div>
              </form>
              <label className="consent">
                <input
                  type="checkbox"
                  checked={consent}
                  onChange={(e) => setConsent(e.target.checked)}
                />
                <span>
                  Allow audio processing on this care server for voice questions.
                </span>
              </label>
              {answer && (
                <div className="grounded-answer" role="status">
                  {answer}
                  <small>
                    Grounded in real recorded events · demo records excluded.
                  </small>
                </div>
              )}
            </div>
          </section>
          <button
            className="button secondary"
            disabled={busy}
            onClick={() => void checkin()}
          >
            <MessageCircle size={18} />
            Request a voice check-in
          </button>
        </div>
      </div>
    </>
  );
  return (
    <div className="caregiver-shell">
      <aside className={`sidebar ${menu ? "open" : ""}`}>
        <Brand role="caregiver" />
        <div className="workspace-label">PRIMARY CARE</div>
        <nav aria-label="Caregiver navigation">
          {tabs.map((item) => (
            <button
              className={`nav-item ${tab === item.id ? "selected" : ""}`}
              key={item.id}
              onClick={() => choose(item.id)}
            >
              <item.icon size={21} />
              {item.label}
              {item.id === "alerts" && active.length > 0 && (
                <span className="nav-count">{active.length}</span>
              )}
            </button>
          ))}
        </nav>
        <div className="sidebar-note">
          <HeartHandshake size={27} />
          <h3>
            Care that starts
            <br />
            with listening.
          </h3>
          <p>
            The elderly app stays simple. This workspace brings the details
            together.
          </p>
          <a href="/family/" target="_blank" rel="noreferrer">
            Open the family app
          </a>
        </div>
        <div className="sidebar-bottom">
          <InstallApp role="caregiver" />
          <a className="text-button" href="/">
            Choose another app
          </a>
          <div className="profile">
            <span className="avatar">
              {(state?.settings.caregiver_name || "C")[0]}
            </span>
            <div>
              <strong>{state?.settings.caregiver_name || "Caregiver"}</strong>
              <small>Primary caregiver</small>
            </div>
            <ShieldCheck size={18} />
          </div>
        </div>
      </aside>
      {menu && (
        <button
          className="sidebar-backdrop"
          aria-label="Close navigation"
          onClick={() => setMenu(false)}
        />
      )}
      <div className="main-shell">
        <header className="topbar">
          <div className="breadcrumb">
            <button
              className="icon-button mobile-menu"
              aria-label="Open caregiver navigation"
              onClick={() => setMenu(true)}
            >
              <Menu size={23} />
            </button>
            <span>Caregiver workspace</span>
            <small>/</small>
            <strong>{tabs.find((t) => t.id === tab)?.label}</strong>
          </div>
          <div className="topbar-actions">
            <Connection connected={care.connected} />
            <button
              className="icon-button"
              aria-label="Open care alerts"
              onClick={() => choose("alerts")}
            >
              <Bell size={21} />
            </button>
            <span className="avatar small">
              {(state?.settings.caregiver_name || "C")[0]}
            </span>
          </div>
        </header>
        {practice && <PracticeBanner />}
        <main className="dashboard-main">
          {care.error && (
            <Notice error onClose={() => care.setError("")}>
              {care.error}
            </Notice>
          )}
          {notice && <Notice onClose={() => setNotice("")}>{notice}</Notice>}
          {!care.connected && (
            <Notice error>
              The care server is unavailable. New alerts and updates cannot be
              received until connection returns.
            </Notice>
          )}
          {showPractice && (
            <section className="practice-panel card">
              <div>
                <h2>Practice the connected workflows</h2>
                <p>
                  These actions create labelled Demo records across all three
                  apps.
                </p>
              </div>
              <div className="button-row">
                <button
                  className="button secondary"
                  disabled={busy}
                  onClick={() => void demo("medication")}
                >
                  Medication journey
                </button>
                <button
                  className="button secondary"
                  disabled={busy}
                  onClick={() => void demo("cough")}
                >
                  Cough check-in
                </button>
                <button
                  className="button secondary"
                  disabled={busy}
                  onClick={() => void demo("help")}
                >
                  Assistance alert
                </button>
                <button
                  className="icon-button"
                  aria-label="Close practice journeys"
                  onClick={() => setShowPractice(false)}
                >
                  <X size={20} />
                </button>
              </div>
            </section>
          )}
          {tab === "overview" && overview}
          {tab === "timeline" && (
            <>
              <div className="page-heading">
                <div>
                  <div className="eyebrow">THE EVERYDAY, CONNECTED</div>
                  <h1>
                    A shared story of care<span>.</span>
                  </h1>
                  <p>Observed sounds, spoken reports, and human context.</p>
                </div>
                <ExportButton />
              </div>
              <section className="card">
                <div className="section-heading">
                  <h2>
                    Care timeline <Badge>{events.length}</Badge>
                  </h2>
                  <label className="select-wrap">
                    <span className="sr-only">Filter care timeline</span>
                    <select
                      value={filter}
                      onChange={(e) => setFilter(e.target.value)}
                    >
                      <option value="all">All moments</option>
                      <option value="real">Real records</option>
                      <option value="demo">Practice records</option>
                      <option value="medication">Medication</option>
                      <option value="cough">Cough sounds</option>
                      <option value="care_note">Care notes</option>
                    </select>
                    <ChevronDown size={17} />
                  </label>
                </div>
                <Timeline events={events} />
              </section>
            </>
          )}
          {tab === "alerts" && (
            <>
              <div className="page-heading">
                <div>
                  <div className="eyebrow">HUMAN CARE, WHEN IT MATTERS</div>
                  <h1>
                    A little attention goes a long way<span>.</span>
                  </h1>
                  <p>
                    Review the request, check on your loved one, and
                    acknowledge.
                  </p>
                </div>
                <Badge tone="amber">{active.length} open</Badge>
              </div>
              <Notice>
                Alerts are delivered to the connected caregiver app.
                Unacknowledged alerts escalate to the family app after{" "}
                {state?.settings.escalation_seconds || 120} seconds. App
                delivery is not human acknowledgement; no SMS, email or
                emergency dispatch is connected.
              </Notice>
              <div className="notifications-bar">
                <Bell size={21} />
                <div>
                  <strong>App notifications</strong>
                  <p>
                    Optional system notifications while this app is running.
                    Status: {care.notificationPermission}.
                  </p>
                </div>
                <button
                  className="button secondary"
                  onClick={() => void care.notify()}
                  disabled={care.notificationPermission === "granted"}
                >
                  {care.notificationPermission === "granted"
                    ? "Enabled"
                    : "Enable notifications"}
                </button>
              </div>
              {state?.alerts.length ? (
                <AlertCards
                  alerts={state.alerts}
                  onAcknowledge={care.acknowledge}
                />
              ) : (
                <section className="card">
                  <Empty
                    icon={<CheckCheck size={30} />}
                    title="No care alerts"
                    text="Assistance requests and review observations will appear here."
                  />
                </section>
              )}
            </>
          )}
          {tab === "circle" && (
            <>
              <div className="page-heading">
                <div>
                  <div className="eyebrow">
                    DIFFERENT ROLES. SHARED UNDERSTANDING.
                  </div>
                  <h1>
                    Your circle of care<span>.</span>
                  </h1>
                  <p>
                    One companion for your loved one, one workspace for care,
                    one connection for family.
                  </p>
                </div>
              </div>
              <div className="settings-grid">
                <CareCircle state={state} />
                <AppLinks />
              </div>
              <section className="card connection-explainer">
                <h2>How the apps work together</h2>
                <p>
                  The elderly companion shares confirmed reports and assistance
                  requests. This workspace receives alerts and records care
                  actions. Family sees shared updates, can request check-ins,
                  and becomes the secondary responder when an alert escalates.
                </p>
                <p>
                  These are separate installed web-app experiences connected to
                  one trusted household server. There are no account logins or
                  clinical integrations in this prototype.
                </p>
              </section>
            </>
          )}
          {tab === "settings" && state && (
            <>
              <div className="page-heading">
                <div>
                  <div className="eyebrow">CARE, ON YOUR TERMS</div>
                  <h1>
                    Make Sevili feel like home<span>.</span>
                  </h1>
                  <p>Your care circle, preferences, and local intelligence.</p>
                </div>
              </div>
              <div className="settings-grid">
                <SettingsForm
                  initial={state.settings}
                  onSave={async (value) => {
                    await api("/settings", {
                      method: "PUT",
                      headers: { "Content-Type": "application/json" },
                      body: JSON.stringify(value),
                    });
                    await care.refresh();
                    setNotice("Care preferences saved across your apps.");
                  }}
                  onError={care.setError}
                />
                <div className="section-stack">
                  <section className="card model-card">
                    <div className="section-heading">
                      <h2>Local intelligence</h2>
                      <Sparkles size={22} />
                    </div>
                    {[
                      [
                        "Acoustic detection",
                        "YAMNet",
                        state.health.models.acoustic,
                      ],
                      [
                        "Speech recognition",
                        `Whisper ${state.health.whisper_model}`,
                        state.health.models.speech,
                      ],
                      ["Care conversations", "Grounded rules", "ready"],
                    ].map(([label, model, status]) => (
                      <div className="model-row" key={label}>
                        <div>
                          <strong>{label}</strong>
                          <small>{model}</small>
                        </div>
                        <Badge tone={status === "ready" ? "green" : "amber"}>
                          {status}
                        </Badge>
                      </div>
                    ))}
                    {Object.values(state.health.model_errors).map((error) => (
                      <p className="model-error" key={error}>
                        {error}
                      </p>
                    ))}
                    <p className="fine-print">
                      No paid API keys. Language accuracy and false-alert rates
                      still require real-speaker and real-environment
                      validation.
                    </p>
                  </section>
                  <section className="privacy-card">
                    <ShieldCheck size={27} />
                    <div>
                      <h2>A trusted household prototype</h2>
                      <p>
                        Anyone with access to this server can reach care data.
                        Separate role interfaces are not authentication. Use
                        synthetic data on public demos.
                      </p>
                      <p>
                        Raw audio is discarded after processing. Saved care
                        records are retained for {state.settings.retention_days}{" "}
                        days.
                      </p>
                    </div>
                  </section>
                </div>
              </div>
            </>
          )}
          <AppFooter />
        </main>
      </div>
    </div>
  );
}

function Stat({
  icon,
  label,
  value,
  note,
}: {
  icon: React.ReactNode;
  label: string;
  value: string | number;
  note: string;
}) {
  return (
    <section className="card stat-card">
      <div>
        <span className="stat-icon">{icon}</span>
        <h2>{label}</h2>
      </div>
      <strong>{value}</strong>
      <p>{note}</p>
    </section>
  );
}
function SettingsForm({
  initial,
  onSave,
  onError,
}: {
  initial: Settings;
  onSave: (settings: Settings) => Promise<void>;
  onError: (error: string) => void;
}) {
  const [value, setValue] = useState(initial),
    [saving, setSaving] = useState(false);
  const change = (key: keyof Settings, next: string | number) =>
    setValue((v) => ({ ...v, [key]: next }));
  return (
    <form
      className="card settings-form"
      onSubmit={(e) => {
        e.preventDefault();
        setSaving(true);
        void onSave(value)
          .catch((e) => onError(e.message))
          .finally(() => setSaving(false));
      }}
    >
      <div className="section-heading">
        <h2>Your care circle</h2>
        <HeartHandshake size={22} />
      </div>
      <div className="form-fields">
        <label>
          Loved one’s name
          <input
            required
            maxLength={60}
            value={value.patient_name}
            onChange={(e) => change("patient_name", e.target.value)}
          />
        </label>
        <label>
          Primary caregiver name
          <input
            required
            maxLength={60}
            value={value.caregiver_name}
            onChange={(e) => change("caregiver_name", e.target.value)}
          />
        </label>
        <label>
          Family / secondary contact name
          <input
            required
            maxLength={80}
            value={value.secondary_contact}
            onChange={(e) => change("secondary_contact", e.target.value)}
          />
        </label>
        <label>
          Default companion language
          <select
            value={value.language}
            onChange={(e) => change("language", e.target.value)}
          >
            <option value="en">English</option>
            <option value="ta">தமிழ்</option>
            <option value="hi">हिन्दी</option>
          </select>
        </label>
        <label>
          Cough windows before a check-in
          <input
            type="number"
            min={2}
            max={20}
            required
            value={value.cough_threshold}
            onChange={(e) => change("cough_threshold", Number(e.target.value))}
          />
          <small>
            Within five minutes; an observation rule, not a clinical threshold.
          </small>
        </label>
        <label>
          Family escalation delay (seconds)
          <input
            type="number"
            min={10}
            max={3600}
            required
            value={value.escalation_seconds}
            onChange={(e) =>
              change("escalation_seconds", Number(e.target.value))
            }
          />
        </label>
        <label>
          Care record retention (days)
          <input
            type="number"
            min={1}
            max={365}
            required
            value={value.retention_days}
            onChange={(e) => change("retention_days", Number(e.target.value))}
          />
        </label>
      </div>
      <button className="button primary" disabled={saving}>
        {saving ? (
          <LoaderCircle size={18} className="spin" />
        ) : (
          <Check size={18} />
        )}
        Save care preferences
      </button>
    </form>
  );
}
