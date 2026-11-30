import { useState, type ReactNode } from "react";
import {
  Activity,
  AudioLines,
  Bell,
  Check,
  CheckCheck,
  ChevronDown,
  Clock3,
  Download,
  HeartHandshake,
  MessageCircle,
  Pill,
  Radio,
  ShieldCheck,
  Smartphone,
  Utensils,
  X,
} from "lucide-react";
import { Alert, CareEvent, Language, State, time } from "./api";
import { LANGUAGES, Role, useInstall } from "./care";

export function Brand({ role }: { role?: Role }) {
  return (
    <a className="brand" href="/">
      <span className="brand-mark">
        <AudioLines size={27} />
      </span>
      <span>
        sevili<span className="brand-dot">.</span>
        <small>
          {role
            ? {
                elderly: "YOUR VOICE COMPANION",
                caregiver: "CAREGIVER WORKSPACE",
                family: "YOUR FAMILY CONNECTION",
              }[role]
            : "EVERY SOUND MATTERS"}
        </small>
      </span>
    </a>
  );
}
export function Badge({
  children,
  tone = "",
}: {
  children: ReactNode;
  tone?: string;
}) {
  return <span className={`badge ${tone}`}>{children}</span>;
}
export function Connection({ connected }: { connected: boolean }) {
  return (
    <span className={`connection ${connected ? "online" : ""}`}>
      <span />
      {connected ? "Connected" : "Offline"}
    </span>
  );
}
export function Notice({
  children,
  onClose,
  error = false,
}: {
  children: ReactNode;
  onClose?: () => void;
  error?: boolean;
}) {
  return (
    <div
      className={`notice ${error ? "error" : "neutral"}`}
      role={error ? "alert" : "status"}
    >
      <span>{children}</span>
      {onClose && (
        <button
          className="icon-button"
          aria-label="Dismiss notice"
          onClick={onClose}
        >
          <X size={18} />
        </button>
      )}
    </div>
  );
}
export function LanguageSelect({
  value,
  onChange,
}: {
  value: Language;
  onChange: (value: Language) => void;
}) {
  return (
    <label className="select-wrap">
      <span className="sr-only">Conversation language</span>
      <select
        value={value}
        onChange={(e) => onChange(e.target.value as Language)}
      >
        {LANGUAGES.map((l) => (
          <option key={l.value} value={l.value}>
            {l.label}
          </option>
        ))}
      </select>
      <ChevronDown size={16} />
    </label>
  );
}
export function InstallApp({ role }: { role: Role }) {
  const app = useInstall(role);
  return (
    <>
      <button
        className="button secondary"
        onClick={() => void app.install()}
        disabled={app.installed}
      >
        <Smartphone size={17} />
        {app.installed ? "App installed" : "Install this app"}
      </button>
      {app.notice && (
        <Notice onClose={() => app.setNotice("")}>{app.notice}</Notice>
      )}
    </>
  );
}
export function PracticeBanner() {
  return (
    <div className="practice-banner">
      <ShieldCheck size={17} />
      Practice mode · all reports from this app are labelled Demo. Real audio
      still uses the actual models.
    </div>
  );
}
export function EventIcon({ category }: { category: string }) {
  const Icon =
    (
      {
        medication: Pill,
        meal: Utensils,
        cough: AudioLines,
        care_note: MessageCircle,
        care_response: CheckCheck,
        assistance: HeartHandshake,
        checkin: MessageCircle,
        wellbeing: Activity,
      } as Record<string, typeof Pill>
    )[category] || Radio;
  return <Icon size={19} />;
}
export function Timeline({
  events,
  compact = false,
}: {
  events: CareEvent[];
  compact?: boolean;
}) {
  return events.length ? (
    <div className={`timeline-list ${compact ? "compact" : ""}`}>
      {events.map((event) => (
        <article className="timeline-row" key={event.id}>
          <span className={`event-icon ${event.category}`}>
            <EventIcon category={event.category} />
          </span>
          <div className="event-content">
            <div className="event-heading">
              <h3>{event.title}</h3>
              {event.simulated && <Badge tone="demo">Demo</Badge>}
            </div>
            <p>{event.detail}</p>
            <div className="event-meta">
              <span>{event.source.replaceAll("_", " ")}</span>
              <span>
                {event.confirmed
                  ? "Confirmed report"
                  : "Unconfirmed observation"}
              </span>
              {event.confidence !== null && (
                <span>Model score {Math.round(event.confidence * 100)}%</span>
              )}
            </div>
          </div>
          <time dateTime={event.created_at}>
            {time(event.created_at)}
            <small>
              {new Date(event.created_at).toLocaleDateString([], {
                month: "short",
                day: "numeric",
              })}
            </small>
          </time>
        </article>
      ))}
    </div>
  ) : (
    <Empty
      icon={<Clock3 size={28} />}
      title="A care story starts here."
      text="Voice updates and care observations will appear as they happen."
    />
  );
}
export function Empty({
  icon,
  title,
  text,
}: {
  icon: ReactNode;
  title: string;
  text: string;
}) {
  return (
    <div className="empty">
      <span className="empty-icon">{icon}</span>
      <h3>{title}</h3>
      <p>{text}</p>
    </div>
  );
}
export function AlertCards({
  alerts,
  onAcknowledge,
  role = "caregiver",
}: {
  alerts: Alert[];
  onAcknowledge: (alert: Alert) => Promise<void>;
  role?: Role;
}) {
  const [busy, setBusy] = useState<string | null>(null);
  return (
    <div className="alert-list">
      {alerts.map((alert) => (
        <article
          key={alert.id}
          className={`alert-card ${alert.status === "acknowledged" ? "resolved" : ""}`}
        >
          <div className="alert-card-top">
            <span className="alert-symbol">
              {alert.status === "acknowledged" ? (
                <CheckCheck size={22} />
              ) : (
                <Bell size={22} />
              )}
            </span>
            <div>
              <h3>{alert.title}</h3>
              <small>
                {time(alert.created_at)} ·{" "}
                {new Date(alert.created_at).toLocaleDateString()}
              </small>
            </div>
            <Badge tone={alert.status === "acknowledged" ? "green" : "amber"}>
              {alert.status}
            </Badge>
          </div>
          {alert.simulated && <Badge tone="demo">Demo record</Badge>}
          <p>{alert.detail}</p>
          <div className="delivery-line">
            {alert.deliveries?.caregiver
              ? "Reached caregiver app"
              : "Waiting for caregiver app"}
            {alert.status === "escalated" && (
              <>
                {" "}
                ·{" "}
                {alert.deliveries?.family
                  ? "Reached family app"
                  : "Waiting for family app"}
              </>
            )}
          </div>
          <footer>
            <span>
              {alert.status === "escalated"
                ? "Secondary contact review"
                : "Primary caregiver review"}
            </span>
            {alert.status !== "acknowledged" &&
            (role === "caregiver" || alert.status === "escalated") ? (
              <button
                className="button secondary"
                disabled={busy === alert.id}
                onClick={() => {
                  setBusy(alert.id);
                  void onAcknowledge(alert).finally(() => setBusy(null));
                }}
              >
                <Check size={16} />
                {busy === alert.id ? "Saving…" : "Acknowledge"}
              </button>
            ) : alert.status === "acknowledged" ? (
              <span className="acknowledged">
                <CheckCheck size={16} />
                Acknowledged
              </span>
            ) : (
              <small>Caregiver is the primary responder</small>
            )}
          </footer>
        </article>
      ))}
    </div>
  );
}
export function CareCircle({ state }: { state: State | null }) {
  const roles = ["elderly", "caregiver", "family"] as const;
  return (
    <section className="card circle-card">
      <div className="section-heading">
        <h2>Your care circle</h2>
        <HeartHandshake size={21} />
      </div>
      {roles.map((role) => (
        <div className="circle-member" key={role}>
          <span className={`member-avatar ${role}`}>
            {role === "elderly" ? "A" : role === "caregiver" ? "C" : "F"}
          </span>
          <div>
            <strong>
              {role === "elderly"
                ? state?.settings.patient_name || "Your loved one"
                : role === "caregiver"
                  ? state?.settings.caregiver_name || "Caregiver"
                  : state?.settings.secondary_contact || "Family contact"}
            </strong>
            <small>
              {role === "elderly"
                ? "Voice companion"
                : role === "caregiver"
                  ? "Primary care"
                  : "Family / secondary contact"}
            </small>
          </div>
          <Badge tone={state?.presence?.[role] ? "green" : ""}>
            {state?.presence?.[role] ? "App open" : "App away"}
          </Badge>
        </div>
      ))}
      <p className="fine-print">
        App presence reflects a recent device heartbeat, not human availability.
      </p>
    </section>
  );
}
export function AppLinks() {
  const [copied, setCopied] = useState("");
  return (
    <section className="card app-links">
      <div className="section-heading">
        <h2>Open the right app</h2>
        <Smartphone size={20} />
      </div>
      {(["elderly", "caregiver", "family"] as const).map((role) => (
        <div className="app-link-row" key={role}>
          <div>
            <strong>
              {role === "elderly"
                ? "Elderly companion"
                : role === "caregiver"
                  ? "Caregiver dashboard"
                  : "Family companion"}
            </strong>
            <code>/{role}/</code>
          </div>
          <a
            className="text-button"
            target="_blank"
            rel="noreferrer"
            href={`/${role}/`}
          >
            Open app
          </a>
          <button
            className="text-button"
            onClick={() => {
              void navigator.clipboard
                ?.writeText(`${location.origin}/${role}/`)
                .then(() => setCopied(role))
                .catch(() => setCopied(""));
            }}
          >
            {copied === role ? "Copied" : "Copy link"}
          </button>
        </div>
      ))}
      <p className="fine-print">
        All three apps connect to this one care circle. On a separate phone, use
        this server’s HTTPS address; “localhost” refers to the phone itself.
        Sign in with the account assigned to each app. The household owner
        manages invitations and access.
      </p>
    </section>
  );
}
export function AppFooter() {
  return (
    <footer className="page-footer">
      <AudioLines size={16} />
      <span>Every sound matters. Every person matters.</span>
      <small>Care-support prototype · Trusted household use</small>
    </footer>
  );
}
export function ExportButton() {
  return (
    <a
      className="button secondary"
      href="/api/export"
      download="sevili-care-records.json"
    >
      <Download size={16} />
      Export care records
    </a>
  );
}
