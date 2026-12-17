// Normalize browser-specific recordings to mono PCM at the API sample rate.
const sampleRate = 16000;
export const durationSeconds = 60;

export async function recordingWav(blob: Blob): Promise<Blob> {
  const context = new OfflineAudioContext(1, 1, sampleRate);
  const audio = await context.decodeAudioData(await blob.arrayBuffer());
  const frames = Math.min(audio.length, sampleRate * durationSeconds);
  const channels = Array.from({ length: audio.numberOfChannels }, (_, i) => audio.getChannelData(i));

  // RIFF header for uncompressed 16-bit, little-endian mono samples.
  const buffer = new ArrayBuffer(44 + frames * 2);
  const view = new DataView(buffer);
  function label(offset: number, value: string) {
    for (let i = 0; i < value.length; i++) view.setUint8(offset + i, value.charCodeAt(i));
  }
  label(0, "RIFF");
  view.setUint32(4, buffer.byteLength - 8, true);
  label(8, "WAVEfmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  label(36, "data");
  view.setUint32(40, frames * 2, true);
  for (let i = 0; i < frames; i++) {
    let sample = 0;
    for (const channel of channels) sample += channel[i];
    sample = Math.max(-1, Math.min(1, sample / channels.length));
    view.setInt16(44 + 2 * i, Math.round(sample * 32767), true);
  }
  return new Blob([buffer], { type: "audio/wav" });
}
