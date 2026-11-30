import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App";
import Auth from "./Auth";
import "./styles.css";
import "./roles.css";

const role = location.pathname.split("/").filter(Boolean)[0];
if (
  ["elderly", "caregiver", "family"].includes(role) &&
  !document.querySelector('link[rel="manifest"]')
) {
  const manifest = document.createElement("link");
  manifest.rel = "manifest";
  manifest.href = `/${role}/manifest.webmanifest`;
  document.head.append(manifest);
}
const nativeIOS = (window as unknown as { webkit?: { messageHandlers?: { seviliSpeech?: unknown } } }).webkit?.messageHandlers?.seviliSpeech;
if (import.meta.env.PROD && "serviceWorker" in navigator && !nativeIOS) {
  window.addEventListener("load", () => {
    void navigator.serviceWorker.register("/sw.js").catch(() => {});
  });
}

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    {["elderly", "caregiver", "family"].includes(role) ? (
      <Auth>
        <App />
      </Auth>
    ) : (
      <App />
    )}
  </React.StrictMode>,
);
