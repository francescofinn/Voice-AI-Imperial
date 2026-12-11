import { BookOpen, ChevronDown } from "lucide-react";
import type { ReactNode } from "react";
import { PolicyDocumentLink } from "@/components/policy-document-link";
import { DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { answersConnected } from "@/lib/api-client";
import { computingProgrammeSpecification } from "@/lib/sources";

function FaqItem({ question, children }: { question: string; children: ReactNode }) {
  return (
    <details className="policy-faq-item">
      <summary>
        {question}
        <ChevronDown size={17} aria-hidden="true" />
      </summary>
      <div className="policy-faq-answer">{children}</div>
    </details>
  );
}

export function AboutPolicyDesk() {
  return (
    <DialogContent className="about-dialog policy-about-dialog">
      <DialogTitle>About Policy Desk</DialogTitle>
      <DialogDescription>A student-built prototype for exploring Imperial’s academic policies.</DialogDescription>
      <section className="policy-faq" aria-labelledby="policy-faq-title">
        <h2 id="policy-faq-title">Frequently asked questions</h2>
        <FaqItem question="Why Policy Desk instead of a general chatbot?">
          <p>Policy Desk is built around a controlled collection of reviewed Imperial documents. It uses the student’s degree programme and entry cohort to locate the relevant section and printed page in the applicable document. The service asks for missing programme or cohort details and identifies questions outside its reviewed coverage.</p>
        </FaqItem>
        <FaqItem question="Where does Policy Desk get its information?">
          <p>Policy Desk uses official Imperial College London policy documents, academic regulations and programme specifications. Supported answers draw on reviewed source records. You can inspect the original documents through available citations and the source library.</p>
        </FaqItem>
        <FaqItem question="How does Policy Desk verify its sources?">
          <div className="policy-faq-example">
            <h3>Worked example</h3>
            <p><strong>“Where are the resit rules for BEng Computing students who entered in 2026/27?”</strong></p>
            <p>The answer service identifies BEng Computing as the programme, 2026/27 as the entry cohort and resits as the topic. It matches those details to a reviewed source record for the Resits section on printed page 11 of the BEng Computing (G400) programme specification for 2026/27.</p>
            <PolicyDocumentLink className="inline-action" document={{
              title: "BEng Computing (G400) programme specification",
              url: computingProgrammeSpecification.url,
              metadata: "2026/27 · Resits · Printed page 11",
            }}>
              <BookOpen size={16} aria-hidden="true" /> Open the official specification (page 11)
            </PolicyDocumentLink>
          </div>
        </FaqItem>
        <FaqItem question="How is my voice data handled?">
          <p>The current voice demo simulates a session with the microphone off. It does not request microphone permission or collect, send or store microphone audio.</p>
        </FaqItem>
        <FaqItem question="Can I rely on Policy Desk for academic decisions?">
          <p>Policy Desk helps you find and understand Imperial’s academic policies. Confirm important decisions against the applicable regulations or with university staff for official advice.</p>
          <p>The pilot answer service locates the Resits and Progression sections for BEng Computing (G400) students who entered in 2026/27. Other programmes, entry cohorts and topics, including individual eligibility questions, are outside its current coverage.</p>
          <p>{answersConnected ? "Typed questions are sent to the configured Policy Desk service." : "Policy answers are unavailable in this preview."} Chats are held in this tab’s memory.</p>
        </FaqItem>
      </section>
    </DialogContent>
  );
}
