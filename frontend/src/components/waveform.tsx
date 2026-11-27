"use client";

import { useEffect, useRef } from "react";

/** Illustrates a simulated signal. The animation has no audio input. */
export function Waveform({ active }: { active: boolean }) {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const canvas = ref.current;
    if (!canvas) return;
    const context = canvas.getContext("2d");
    if (!context) return;
    const motion = window.matchMedia("(prefers-reduced-motion: reduce)");
    let frame = 0;
    let width = 0;
    let height = 0;
    const start = performance.now();

    function draw(now: number) {
      if (!context || !canvas) return;
      context.clearRect(0, 0, width, height);
      const phase = active && !motion.matches ? (now - start) * 0.0007 : 0;
      const middle = height * 0.52;
      // Nearby traces share a carrier, with mirrored lobes and a slowly changing phase.
      for (let line = 0; line < 44; line++) {
        const layer = line / 43;
        const shift = (layer - 0.5) * 2;
        context.beginPath();
        for (let x = 0; x <= width + 2; x += 2) {
          const t = x / width;
          const fade = Math.pow(Math.max(0, Math.sin(t * Math.PI)), 0.62);
          const swell = 0.37 + 0.63 * Math.pow(Math.sin(t * Math.PI * 2.1 + 0.16), 2);
          const carrier = Math.sin(t * 13.8 - 1.2 + shift * 1.36 + phase);
          const overtone = Math.sin(t * 24.0 + shift * 2.0 - phase * 0.6);
          const y = middle + height * 0.48 * fade * swell * (carrier * 0.84 + overtone * 0.16);
          if (x === 0) context.moveTo(x, y);
          else context.lineTo(x, y);
        }
        context.lineWidth = line % 7 === 0 ? 1.3 : 0.85;
        context.strokeStyle = `rgba(${145 + Math.round(layer * 100)},${181 + Math.round(layer * 65)},255,${0.30 + layer * 0.51})`;
        context.stroke();
      }
      if (active && !motion.matches) frame = requestAnimationFrame(draw);
    }

    function resize() {
      if (!canvas || !context) return;
      cancelAnimationFrame(frame);
      width = canvas.clientWidth;
      height = canvas.clientHeight;
      const scale = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = Math.round(width * scale);
      canvas.height = Math.round(height * scale);
      context.setTransform(scale, 0, 0, scale, 0, 0);
      draw(performance.now());
    }
    const observer = new ResizeObserver(resize);
    observer.observe(canvas);
    motion.addEventListener("change", resize);
    resize();
    return () => {
      observer.disconnect();
      motion.removeEventListener("change", resize);
      cancelAnimationFrame(frame);
    };
  }, [active]);
  return <canvas ref={ref} className="waveform" aria-hidden="true" />;
}
