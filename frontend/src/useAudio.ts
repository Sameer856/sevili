import { useEffect, useRef, useState } from "react";
import { api, audioForm, post, Reply, wav } from "./api";

export function useAudio(
  session: string,
  language: string,
  onReply: (reply: Reply) => void,
  onError: (message: string) => void,
  options: { purpose?: string; practice?: boolean } = {},
) {
  const [monitoring, setMonitoring] = useState(false);
  const [recording, setRecording] = useState(false);
  const [processing, setProcessing] = useState(false);
  const [level, setLevel] = useState(0);
  const [observation, setObservation] = useState("No audio analysed yet");
  const monitor = useRef<{
    stream: MediaStream;
    context: AudioContext;
    node: AudioWorkletNode;
    heartbeat: ReturnType<typeof setInterval>;
  } | null>(null);
  const voice = useRef<{
    stream: MediaStream;
    recorder: MediaRecorder;
    timer: ReturnType<typeof setTimeout>;
  } | null>(null);
  const generation = useRef(0);
  const alive = useRef(true);
  const latest = useRef({ onReply, onError, language, options });
  latest.current = { onReply, onError, language, options };

  function stopMonitoring() {
    generation.current++;
    const current = monitor.current;
    monitor.current = null;
    if (current) {
      clearInterval(current.heartbeat);
      current.node.disconnect();
      current.stream.getTracks().forEach((track) => track.stop());
      void current.context.close();
      void post("/monitoring", { session_id: session, active: false }).catch(
        () => {},
      );
    }
    setMonitoring(false);
    setLevel(0);
  }

  async function startMonitoring() {
    if (voice.current) return;
    const gen = ++generation.current;
    let stream: MediaStream | undefined;
    let context: AudioContext | undefined;
    try {
      if (!window.isSecureContext || !navigator.mediaDevices)
        throw new Error(
          "Microphone access needs localhost or HTTPS. You can upload an audio file instead.",
        );
      stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
        },
      });
      context = new AudioContext();
      await context.audioWorklet.addModule("/recorder-worklet.js");
      await context.resume();
      if (generation.current !== gen || !alive.current) {
        stream.getTracks().forEach((t) => t.stop());
        await context.close();
        return;
      }
      const node = new AudioWorkletNode(context, "sevili-recorder");
      const source = context.createMediaStreamSource(stream);
      const mute = context.createGain();
      mute.gain.value = 0;
      source.connect(node);
      node.connect(mute);
      mute.connect(context.destination);
      let chunks: Float32Array[] = [],
        total = 0,
        busy = false;
      const sampleRate = context.sampleRate;
      node.port.onmessage = async (event: MessageEvent<Float32Array>) => {
        if (generation.current !== gen) return;
        const data = event.data;
        const rms = Math.sqrt(
          data.reduce((sum, value) => sum + value * value, 0) / data.length,
        );
        // Update the meter at about 10Hz, not at every audio render quantum.
        if (total % Math.floor(sampleRate / 10) < data.length)
          setLevel(Math.min(1, rms * 8));
        chunks.push(data);
        total += data.length;
        if (total < sampleRate * 4) return;
        const samples = new Float32Array(total);
        let offset = 0;
        chunks.forEach((chunk) => {
          samples.set(chunk, offset);
          offset += chunk.length;
        });
        chunks = [];
        total = 0;
        if (busy) return; // Do not build an unbounded inference queue on a slow CPU.
        busy = true;
        try {
          const result = await api<Reply>("/audio/classify", {
            method: "POST",
            body: audioForm(
              wav(samples, sampleRate),
              session,
              latest.current.language,
              latest.current.options.purpose,
              latest.current.options.practice,
            ),
          });
          if (generation.current !== gen) return;
          setObservation(
            result.top_classes
              ?.map((item) => `${item.label} ${Math.round(item.score * 100)}%`)
              .slice(0, 2)
              .join(" · ") || "Audio analysed",
          );
          if (result.reply) latest.current.onReply(result);
        } catch (error) {
          if (generation.current === gen) {
            stopMonitoring();
            latest.current.onError((error as Error).message);
          }
        } finally {
          busy = false;
        }
      };
      const heartbeat = setInterval(() => {
        void post("/monitoring", { session_id: session, active: true }).catch(
          () => {
            stopMonitoring();
            latest.current.onError(
              "Connection lost. Monitoring has stopped; please reconnect.",
            );
          },
        );
      }, 5000);
      monitor.current = { stream, context, node, heartbeat };
      stream.getAudioTracks()[0].onended = () => {
        stopMonitoring();
        latest.current.onError(
          "Microphone access ended. Monitoring has stopped.",
        );
      };
      context.onstatechange = () => {
        if (context?.state === "suspended" && monitor.current) {
          stopMonitoring();
          latest.current.onError(
            "Audio was interrupted. Monitoring has stopped.",
          );
        }
      };
      await post("/monitoring", { session_id: session, active: true });
      setMonitoring(true);
    } catch (error) {
      stream?.getTracks().forEach((track) => track.stop());
      if (context && context.state !== "closed") void context.close();
      stopMonitoring();
      latest.current.onError((error as Error).message);
    }
  }

  async function startVoice(onTranscript: (text: string) => void) {
    stopMonitoring();
    let stream: MediaStream | undefined;
    try {
      if (!navigator.mediaDevices || !window.isSecureContext)
        throw new Error(
          "Use localhost or HTTPS for microphone access, or upload a recording.",
        );
      stream = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: true, noiseSuppression: true },
      });
      if (!alive.current) {
        stream.getTracks().forEach((track) => track.stop());
        return;
      }
      const recorder = new MediaRecorder(stream);
      const chunks: Blob[] = [];
      recorder.ondataavailable = (event) => {
        if (event.data.size) chunks.push(event.data);
      };
      recorder.onstop = async () => {
        stream!.getTracks().forEach((track) => track.stop());
        if (voice.current) clearTimeout(voice.current.timer);
        voice.current = null;
        if (!alive.current) return;
        setRecording(false);
        setProcessing(true);
        try {
          const result = await api<{ text: string; care_response?: Reply }>(
            "/audio/transcribe",
            {
              method: "POST",
              body: audioForm(
                new Blob(chunks, { type: recorder.mimeType }),
                session,
                latest.current.language,
                latest.current.options.purpose,
                latest.current.options.practice,
              ),
            },
          );
          if (alive.current) {
            if (result.care_response)
              latest.current.onReply(result.care_response);
            else onTranscript(result.text);
          }
        } catch (error) {
          if (alive.current) latest.current.onError((error as Error).message);
        } finally {
          if (alive.current) setProcessing(false);
        }
      };
      recorder.start();
      const timer = setTimeout(() => {
        if (recorder.state === "recording") recorder.stop();
      }, 20000);
      voice.current = { stream, recorder, timer };
      setRecording(true);
    } catch (error) {
      stream?.getTracks().forEach((track) => track.stop());
      latest.current.onError((error as Error).message);
    }
  }

  function stopVoice() {
    if (voice.current?.recorder.state === "recording")
      voice.current.recorder.stop();
  }

  function cancelVoice() {
    const current = voice.current;
    if (current) {
      clearTimeout(current.timer);
      current.recorder.onstop = null;
      if (current.recorder.state === "recording") current.recorder.stop();
      current.stream.getTracks().forEach((track) => track.stop());
      voice.current = null;
    }
    setRecording(false);
  }

  useEffect(() => {
    alive.current = true;
    const visibility = () => {
      if (document.hidden) {
        stopMonitoring();
        stopVoice();
      }
    };
    window.addEventListener("pagehide", stopMonitoring);
    document.addEventListener("visibilitychange", visibility);
    return () => {
      alive.current = false;
      stopMonitoring();
      const current = voice.current;
      if (current) {
        clearTimeout(current.timer);
        current.recorder.onstop = null;
        if (current.recorder.state === "recording") current.recorder.stop();
        current.stream.getTracks().forEach((track) => track.stop());
        voice.current = null;
      }
      window.removeEventListener("pagehide", stopMonitoring);
      document.removeEventListener("visibilitychange", visibility);
    };
  }, [session]); // session is stable for this tab
  return {
    monitoring,
    recording,
    processing,
    level,
    observation,
    startMonitoring,
    stopMonitoring,
    startVoice,
    stopVoice,
    cancelVoice,
  };
}
