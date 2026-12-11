import { answersConnected } from "@/lib/api-client";

export function VoicePrivacyCopy() {
  return <p>The current voice demo simulates a session with the microphone off. It does not request microphone permission or collect, send or store microphone audio.</p>;
}

export function ChatPrivacyCopy() {
  return <p>{answersConnected ? "Typed questions are sent to the configured Policy Desk service." : "Policy answers are unavailable in this preview."} Chats are held in this tab’s memory.</p>;
}
