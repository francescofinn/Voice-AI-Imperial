import type { Answer, QuestionTurn } from "./conversation";

export type VoiceActivity = "ready" | "listening" | "processing";
export type VoiceTurn = QuestionTurn & { answer: Answer };

export type VoiceEvent =
  | { kind: "activity"; activity: VoiceActivity }
  | { kind: "answer"; turn: VoiceTurn }
  | { kind: "verified-audio"; turnId: string; clip: Blob }
  | { kind: "interrupt" }
  | { kind: "closed" };

type NegotiatedSession = {
  answer: RTCSessionDescriptionInit & { type: "answer" };
  // The wire adapter owns the opaque session ID, authentication and event validation.
  subscribe: (onEvent: (event: VoiceEvent) => void) => () => void;
  end: () => Promise<void>;
};

export type VoiceAdapter = {
  rtcConfiguration?: RTCConfiguration;
  negotiate: (offer: RTCSessionDescriptionInit, signal: AbortSignal) => Promise<NegotiatedSession>;
  // Optional: a verifier may buffer incoming media and correlate it with the server's events.
  // Only a verified-audio event may release a clip to the player.
  acceptRemoteAudio?: (track: MediaStreamTrack, signal: AbortSignal) => void;
};

export type VoiceState =
  | { phase: "permission" | "connecting"; microphone: false }
  | { phase: VoiceActivity; microphone: true }
  | { phase: "error"; microphone: false; message: string };

type VoiceCallbacks = {
  onState: (state: VoiceState) => void;
  onEvent: (event: VoiceEvent) => void;
};

function gatherIce(peer: RTCPeerConnection, signal: AbortSignal): Promise<void> {
  if (peer.iceGatheringState === "complete") return Promise.resolve();
  return new Promise((resolve, reject) => {
    function cleanup() {
      peer.removeEventListener("icegatheringstatechange", onChange);
      signal.removeEventListener("abort", onAbort);
    }
    function onChange() {
      if (peer.iceGatheringState !== "complete") return;
      cleanup();
      resolve();
    }
    function onAbort() {
      cleanup();
      reject(signal.reason);
    }
    peer.addEventListener("icegatheringstatechange", onChange);
    signal.addEventListener("abort", onAbort, { once: true });
    if (signal.aborted) onAbort();
  });
}

export function startVoiceSession(adapter: VoiceAdapter, callbacks: VoiceCallbacks): () => void {
  const controller = new AbortController();
  const { signal } = controller;
  let microphone: MediaStream | undefined;
  let peer: RTCPeerConnection | undefined;
  let session: NegotiatedSession | undefined;
  let unsubscribe: (() => void) | undefined;
  let timer: ReturnType<typeof setTimeout> | undefined;
  let activity: VoiceActivity = "ready";

  function stop() {
    if (signal.aborted) return;
    controller.abort();
    clearTimeout(timer);
    microphone?.getTracks().forEach(track => track.stop());
    peer?.close();
    unsubscribe?.();
    // An adapter should bound its teardown request and let server expiry cover unreachable clients.
    void session?.end().catch(() => undefined);
  }

  function fail(message: string) {
    if (signal.aborted) return;
    stop();
    callbacks.onState({ phase: "error", microphone: false, message });
  }

  function updateConnection() {
    if (signal.aborted) return;
    if (peer?.connectionState === "connected") {
      clearTimeout(timer);
      microphone?.getAudioTracks().forEach(track => { track.enabled = true; });
      callbacks.onState({ phase: activity, microphone: true });
    }
    if (peer?.connectionState === "failed" || peer?.connectionState === "disconnected" || peer?.connectionState === "closed") {
      fail("The voice connection ended. Start another session to reconnect.");
    }
  }

  async function connect() {
    if (!window.isSecureContext || !navigator.mediaDevices?.getUserMedia || !window.RTCPeerConnection) {
      fail("Live voice needs a browser with WebRTC and a secure connection.");
      return;
    }

    callbacks.onState({ phase: "permission", microphone: false });
    try {
      microphone = await navigator.mediaDevices.getUserMedia({ audio: true, video: false });
    } catch (error) {
      const name = error instanceof DOMException ? error.name : "";
      fail(name === "NotAllowedError" || name === "SecurityError"
        ? "Microphone access was denied. Check your browser microphone permissions."
        : "The browser could not open a microphone. Check that one is available.");
      return;
    }

    if (signal.aborted) {
      microphone.getTracks().forEach(track => track.stop());
      return;
    }

    callbacks.onState({ phase: "connecting", microphone: false });
    timer = setTimeout(() => fail("The voice connection timed out. Try again."), 25000);
    const [track] = microphone.getAudioTracks();
    if (!track) {
      fail("The browser did not provide a microphone audio track.");
      return;
    }

    try {
      peer = new RTCPeerConnection(adapter.rtcConfiguration);
      peer.onconnectionstatechange = updateConnection;
      peer.ontrack = event => {
        if (!signal.aborted && event.track.kind === "audio") {
          try {
            adapter.acceptRemoteAudio?.(event.track, signal);
          } catch {
            fail("The voice response could not be verified. The session ended.");
          }
        }
      };
      track.enabled = false;
      track.addEventListener("ended", () => fail("The microphone stopped. Reconnect it and start another session."), { once: true });
      peer.addTransceiver(track, { direction: "sendrecv", streams: [microphone] });
      await peer.setLocalDescription(await peer.createOffer());
      await gatherIce(peer, signal);
      signal.throwIfAborted();

      const offer = peer.localDescription;
      if (!offer || offer.type !== "offer") {
        fail("The browser could not prepare a voice connection.");
        return;
      }
      const opened = await adapter.negotiate({ type: offer.type, sdp: offer.sdp }, signal);
      if (signal.aborted) {
        await opened.end();
        return;
      }
      session = opened;
      const cleanup = session.subscribe(event => {
        if (signal.aborted) return;
        if (event.kind === "closed") {
          fail("The voice service ended this session. You can start another one.");
        } else if (event.kind === "activity") {
          activity = event.activity;
          if (peer?.connectionState === "connected") callbacks.onState({ phase: activity, microphone: true });
        } else {
          callbacks.onEvent(event);
        }
      });
      if (signal.aborted) {
        cleanup();
        return;
      }
      unsubscribe = cleanup;
      await peer.setRemoteDescription(session.answer);
    } catch {
      fail("Could not establish a live voice session. Check your connection and try again.");
    }
  }

  void connect();
  return stop;
}
