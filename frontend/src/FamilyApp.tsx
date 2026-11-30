import { useEffect, useState } from "react";
import {
  Activity,
  Bell,
  CheckCheck,
  Clock3,
  Heart,
  HeartHandshake,
  Home,
  MessageCircle,
  Plus,
  Radio,
  Users,
} from "lucide-react";
import { post, time } from "./api";
import { practice, useCare } from "./care";
import {
  AlertCards,
  AppFooter,
  AppLinks,
  Badge,
  Brand,
  CareCircle,
  Connection,
  Empty,
  InstallApp,
  Notice,
  PracticeBanner,
  Timeline,
} from "./components";

export default function FamilyApp() {
  const care = useCare("family"),
    state = care.state;
  const [tab, setTab] = useState<"today" | "updates" | "circle">("today"),
    [note, setNote] = useState(""),
    [notice, setNotice] = useState(""),
    [busy, setBusy] = useState(false);
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [tab]);
  const escalated = state?.alerts.filter((a) => a.status === "escalated") || [];
  const primary = state?.alerts.filter((a) => a.status === "pending") || [];
  const updates =
    state?.events.filter((e) =>
      [
        "medication",
        "meal",
        "hydration",
        "symptom",
        "wellbeing",
        "care_note",
        "care_response",
      ].includes(e.category),
    ) || [];
  const medicine = updates.find(
      (e) => e.category === "medication" && !e.simulated,
    ),
    meal = updates.find((e) => e.category === "meal" && !e.simulated);
  async function checkin() {
    setBusy(true);
    try {
      await post("/checkins", { role: "family", practice });
      setNotice(
        "Your check-in request is ready in the elderly companion. Their reply will appear here.",
      );
      await care.refresh();
    } catch (e) {
      care.setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function saveNote() {
    setBusy(true);
    try {
      await post("/notes", { role: "family", text: note, practice });
      setNote("");
      setNotice("Your family update is shared with the care circle.");
      await care.refresh();
    } catch (e) {
      care.setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="mobile-app family-app">
      <header className="mobile-header">
        <Brand role="family" />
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
            Connection unavailable. New care updates cannot reach this app until
            the connection returns.
          </Notice>
        )}
        {tab === "today" && (
          <>
            <div className="mobile-page-title">
              <span className="eyebrow">CLOSE, EVEN WHEN YOU’RE APART</span>
              <h1>
                A little closer to {state?.settings.patient_name || "Amma"}
                <span>.</span>
              </h1>
              <p>
                A simple view of the day, and a place for you in the care
                circle.
              </p>
            </div>
            <section className="family-hero">
              <span className="family-heart">
                <Heart size={38} />
              </span>
              <h2>Care is a shared feeling.</h2>
              <p>
                Everyday updates from your loved one and caregiver, in one
                place.
              </p>
              <button
                className="button light"
                disabled={busy || !care.connected}
                onClick={() => void checkin()}
              >
                <MessageCircle size={19} />
                Ask for a check-in
              </button>
              <small>
                {state?.presence?.elderly
                  ? "Companion app is open"
                  : "The request will wait for the companion app to reconnect."}
              </small>
            </section>
            {escalated.length > 0 && (
              <section className="family-escalation">
                <div className="section-heading">
                  <div>
                    <span className="eyebrow">YOUR ATTENTION IS NEEDED</span>
                    <h2>A care request has escalated.</h2>
                  </div>
                  <Bell size={24} />
                </div>
                <p>
                  The primary caregiver has not acknowledged within the
                  configured interval. Please check on your loved one and
                  coordinate with the caregiver.
                </p>
                <AlertCards
                  alerts={escalated}
                  role="family"
                  onAcknowledge={care.acknowledge}
                />
              </section>
            )}
            <div className="family-stats">
              <section className="card">
                <Activity size={23} />
                <strong>{state?.summary.care_updates_today || 0}</strong>
                <span>Care updates today</span>
                <small>Confirmed reports · UTC · no demos</small>
              </section>
              <section className="card">
                <Radio size={23} />
                <strong>
                  {state?.monitoring.active ? "Active" : "Paused"}
                </strong>
                <span>Listening session</span>
                <small>Reflects the companion’s microphone state</small>
              </section>
            </div>
            <section className="card family-day">
              <div className="section-heading">
                <h2>A glimpse of the day</h2>
                <HeartHandshake size={22} />
              </div>
              <div className="day-item">
                <span className="day-icon">M</span>
                <div>
                  <strong>Latest medicine report</strong>
                  <p>
                    {medicine
                      ? medicine.detail
                      : "No confirmed medicine report yet."}
                  </p>
                  {medicine && (
                    <small>
                      {new Date(medicine.created_at).toLocaleDateString()} ·{" "}
                      {time(medicine.created_at)} · Self-reported
                    </small>
                  )}
                </div>
              </div>
              <div className="day-item">
                <span className="day-icon meal">F</span>
                <div>
                  <strong>Latest meal report</strong>
                  <p>{meal ? meal.detail : "No confirmed meal report yet."}</p>
                  {meal && (
                    <small>
                      {new Date(meal.created_at).toLocaleDateString()} ·{" "}
                      {time(meal.created_at)}
                    </small>
                  )}
                </div>
              </div>
              <p className="fine-print">
                A missing update is a gap in the record, not proof that care was
                missed.
              </p>
            </section>
            {primary.length > 0 && (
              <section className="card primary-status">
                <Bell size={22} />
                <div>
                  <h2>
                    {primary.length} request{primary.length > 1 ? "s" : ""} with
                    the caregiver
                  </h2>
                  <p>
                    Primary care is handling these pending requests. This app
                    will show escalation if they remain unacknowledged.
                  </p>
                  <Badge tone="amber">Pending acknowledgement</Badge>
                </div>
              </section>
            )}
            <section className="card">
              <div className="section-heading">
                <h2>Shared moments</h2>
                <button
                  className="text-button"
                  onClick={() => setTab("updates")}
                >
                  All updates
                </button>
              </div>
              <Timeline events={updates.slice(0, 4)} compact />
            </section>
            <div className="family-install">
              <InstallApp role="family" />
            </div>
          </>
        )}
        {tab === "updates" && (
          <>
            <div className="mobile-page-title">
              <span className="eyebrow">EVERYDAY MOMENTS, SHARED</span>
              <h1>Your family’s care story.</h1>
              <p>
                Reports, observations and the human responses that connect them.
              </p>
            </div>
            <section className="card">
              <Timeline events={updates} />
            </section>
            <section className="card care-note">
              <div className="section-heading">
                <h2>Leave a family update</h2>
                <MessageCircle size={22} />
              </div>
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  void saveNote();
                }}
              >
                <label className="sr-only" htmlFor="family-note">
                  Family update
                </label>
                <textarea
                  id="family-note"
                  value={note}
                  onChange={(e) => setNote(e.target.value)}
                  maxLength={2000}
                  rows={3}
                  placeholder="Share a check-in or observation with the care circle…"
                />
                <button
                  className="button primary"
                  disabled={busy || !note.trim()}
                >
                  <Plus size={18} />
                  Share family update
                </button>
              </form>
            </section>
            {state?.alerts.some((a) => a.status === "acknowledged") && (
              <section className="card">
                <div className="section-heading">
                  <h2>Acknowledged care requests</h2>
                  <CheckCheck size={22} />
                </div>
                <AlertCards
                  alerts={state.alerts
                    .filter((a) => a.status === "acknowledged")
                    .slice(0, 5)}
                  role="family"
                  onAcknowledge={care.acknowledge}
                />
              </section>
            )}
          </>
        )}
        {tab === "circle" && (
          <>
            <div className="mobile-page-title">
              <span className="eyebrow">HERE FOR EACH OTHER</span>
              <h1>Your place in the circle.</h1>
              <p>
                Family is the secondary contact, with a shared view of care and
                a clear escalation role.
              </p>
            </div>
            <CareCircle state={state} />
            <section className="card preference-card">
              <h2>Family alert notifications</h2>
              <p>
                Optional system notifications for new escalated alerts while
                this app is running. Status: {care.notificationPermission}.
              </p>
              <button
                className="button secondary"
                disabled={care.notificationPermission === "granted"}
                onClick={() => void care.notify()}
              >
                <Bell size={18} />
                {care.notificationPermission === "granted"
                  ? "Notifications enabled"
                  : "Enable notifications"}
              </button>
              <p className="fine-print">
                No SMS, email or closed-app push delivery is connected. Keep
                this app open for live care updates.
              </p>
            </section>
            <AppLinks />
            <section className="card preference-card">
              <h2>Install your family app</h2>
              <InstallApp role="family" />
            </section>
          </>
        )}
        {!state && care.connected && (
          <Empty
            icon={<Heart size={25} />}
            title="Your care circle is loading"
            text="Care updates will appear shortly."
          />
        )}
        <AppFooter />
      </main>
      <nav className="mobile-tabs" aria-label="Family navigation">
        <button
          className={tab === "today" ? "selected" : ""}
          onClick={() => setTab("today")}
        >
          <Home size={22} />
          Today
        </button>
        <button
          className={tab === "updates" ? "selected" : ""}
          onClick={() => setTab("updates")}
        >
          <Clock3 size={22} />
          Updates
        </button>
        <button
          className={tab === "circle" ? "selected" : ""}
          onClick={() => setTab("circle")}
        >
          <Users size={22} />
          Care circle
        </button>
      </nav>
    </div>
  );
}
