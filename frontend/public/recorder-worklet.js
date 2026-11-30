// Audio never leaves this tab until an explicitly consented API request.
class SeviliRecorder extends AudioWorkletProcessor {
  process(inputs) {
    const channel = inputs[0]?.[0];
    if (channel) this.port.postMessage(channel.slice());
    return true;
  }
}
registerProcessor("sevili-recorder", SeviliRecorder);
