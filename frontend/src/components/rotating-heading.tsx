"use client";

import { useEffect, useState } from "react";

const headings = [
  "How can we help you?",
  "What policies are you looking for?",
  "What would you like to know?",
  "Need guidance on your studies?",
  "Let’s find the answers together.",
];

export function RotatingHeading({ paused }: { paused: boolean }) {
  const [active, setActive] = useState(0);

  useEffect(() => {
    if (paused) return;
    const motion = window.matchMedia("(prefers-reduced-motion: reduce)");
    let timer: number | undefined;
    function update() {
      window.clearInterval(timer);
      if (!motion.matches) {
        timer = window.setInterval(() => setActive(index => (index + 1) % headings.length), 7000);
      }
    }
    update();
    motion.addEventListener("change", update);
    return () => {
      window.clearInterval(timer);
      motion.removeEventListener("change", update);
    };
  }, [paused]);

  return (
    <h1 className="rotating-heading">
      <span className="sr-only">Ask Policy Desk about Imperial’s academic policies</span>
      {headings.map((heading, index) => (
        <span key={heading} className="heading-copy" data-active={active === index} aria-hidden="true">{heading}</span>
      ))}
    </h1>
  );
}
