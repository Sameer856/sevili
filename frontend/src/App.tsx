import {
  AudioLines,
  Heart,
  HeartHandshake,
  Mic,
  Monitor,
  ShieldCheck,
  Smartphone,
  Users,
} from "lucide-react";
import CaregiverApp from "./CaregiverApp";
import ElderlyApp from "./ElderlyApp";
import FamilyApp from "./FamilyApp";
import { Brand } from "./components";
const apps = [
  {
    role: "elderly",
    name: "Sevili Companion",
    label: "FOR YOUR LOVED ONE",
    title: "A voice. A little reassurance.",
    description:
      "A focused mobile app with large controls, natural voice updates, gentle check-ins and a simple way to ask for help.",
    icon: Mic,
    features: [
      "Voice care updates",
      "Consented sound listening",
      "Caregiver responses",
    ],
    button: "Open elderly app",
  },
  {
    role: "caregiver",
    name: "Sevili Caregiver",
    label: "FOR PRIMARY CARE",
    title: "The details, brought together.",
    description:
      "A dedicated dashboard for care records, acoustic observations, assistance requests, handover notes and follow-up.",
    icon: Monitor,
    features: [
      "Live care timeline",
      "Alert acknowledgement",
      "Care-circle settings",
    ],
    button: "Open caregiver dashboard",
  },
  {
    role: "family",
    name: "Sevili Family",
    label: "FOR FAMILY & SECONDARY CONTACTS",
    title: "Closer, even from a distance.",
    description:
      "A separate mobile app for shared daily updates, family check-ins, and requests that need secondary attention.",
    icon: Users,
    features: [
      "A simple daily picture",
      "Check-in requests",
      "Escalated care alerts",
    ],
    button: "Open family app",
  },
];
export default function App() {
  const role = location.pathname.split("/").filter(Boolean)[0];
  if (role === "elderly") return <ElderlyApp />;
  if (role === "caregiver") return <CaregiverApp />;
  if (role === "family") return <FamilyApp />;
  return (
    <div className="launch-app">
      <header className="launch-header">
        <Brand />
        <span>
          <ShieldCheck size={18} />
          One trusted care circle
        </span>
      </header>
      <main className="launch-main">
        <div className="launch-intro">
          <span className="launch-kicker">
            <AudioLines size={18} />
            EVERY SOUND MATTERS
          </span>
          <h1>
            A little closer.
            <br />
            In every role<span>.</span>
          </h1>
          <p>
            Sevili brings listening, understanding and human care together.
            <br />
            Choose the app that fits your place in the circle.
          </p>
        </div>
        <div className="role-cards">
          {apps.map((app) => (
            <article className={`role-card ${app.role}`} key={app.role}>
              <div className="role-card-top">
                <span className="role-icon">
                  <app.icon size={28} />
                </span>
                <span className="role-name">{app.name}</span>
              </div>
              <span className="eyebrow">{app.label}</span>
              <h2>{app.title}</h2>
              <p>{app.description}</p>
              <ul>
                {app.features.map((feature) => (
                  <li key={feature}>
                    <span />
                    {feature}
                  </li>
                ))}
              </ul>
              <a className="button primary" href={`/${app.role}/`}>
                {app.button}
              </a>
              <small>
                {app.role === "caregiver" ? (
                  <Monitor size={14} />
                ) : (
                  <Smartphone size={14} />
                )}{" "}
                {app.role === "caregiver"
                  ? "Desktop dashboard + mobile app"
                  : "Installable mobile web app"}
              </small>
            </article>
          ))}
        </div>
        <section className="launch-how">
          <span>
            <HeartHandshake size={30} />
          </span>
          <div>
            <h2>Different experiences. Shared understanding.</h2>
            <p>
              A spoken update in the companion appears in the caregiver
              timeline. A caregiver acknowledgement comes back to your loved
              one. Unresolved care requests reach the family app. Each app has
              its own home-screen identity, connected to the same server.
            </p>
          </div>
          <Heart size={40} />
        </section>
        <footer className="launch-footer">
          <span>Built for people. Connected by care.</span>
          <p>
            This is a demo, so there is no authentication. Open any app
            without a login or password. Microphone and installation features require HTTPS or
            localhost.
          </p>
        </footer>
      </main>
    </div>
  );
}
