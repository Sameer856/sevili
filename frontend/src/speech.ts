import type { Language } from "./api";

type NativeSpeech = { postMessage: (body: { action: string; text?: string; language?: string }) => Promise<unknown> };
function nativeSpeech(): NativeSpeech | undefined {
  return (window as unknown as { webkit?: { messageHandlers?: { seviliSpeech?: NativeSpeech } } }).webkit?.messageHandlers?.seviliSpeech;
}
export function stopSpeech() {
  window.speechSynthesis?.cancel();
  const native = nativeSpeech();
  if (native) void native.postMessage({ action: "cancel" }).catch(() => {});
}

export function speak(
  text: string,
  language: Language,
  onNotice: (message: string) => void,
) {
  const native = nativeSpeech();
  if (native) {
    void native.postMessage({ action: "speak", text, language }).catch(() => onNotice("A local spoken reply is unavailable. The response is displayed below."));
    return;
  }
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
  utterance.lang = ({en: "en-IN", ta: "ta-IN", hi: "hi-IN"})[language];
  utterance.rate = 0.9;
  speechSynthesis.speak(utterance);
}

