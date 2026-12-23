import { useState, useEffect } from "react";

interface TerminalTextProps {
  text: string;
  speed?: number;
  delay?: number;
  showCursor?: boolean;
  className?: string;
  onComplete?: () => void;
}

// The full text is always in the HTML once (for crawlers and screen readers);
// only the visible overlay is typed out.
const TerminalText = ({
  text,
  speed = 50,
  delay = 0,
  showCursor = true,
  className = "",
  onComplete,
}: TerminalTextProps) => {
  const [displayedText, setDisplayedText] = useState("");
  const [hasStarted, setHasStarted] = useState(false);
  const isComplete = hasStarted && displayedText.length >= text.length;

  useEffect(() => {
    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const startTimer = reduceMotion
      ? setTimeout(() => setDisplayedText(text), 0)
      : setTimeout(() => setHasStarted(true), delay);
    return () => clearTimeout(startTimer);
  }, [delay, text]);

  useEffect(() => {
    if (!hasStarted) return;
    if (displayedText.length < text.length) {
      const timer = setTimeout(() => {
        setDisplayedText(text.slice(0, displayedText.length + 1));
      }, speed);
      return () => clearTimeout(timer);
    }
    onComplete?.();
  }, [displayedText, text, speed, hasStarted, onComplete]);

  return (
    <span className={`terminal-text ${className}`}>
      {/* Transparent full text: the single readable copy (crawlers, screen readers)
          that also reserves the final size, so typing never shifts layout (CLS). */}
      <span className="terminal-text__ghost">{text}</span>
      <span aria-hidden="true" className="terminal-text__typed">
        {displayedText}
        {showCursor && <span className={`cursor ${isComplete ? "cursor--blink" : ""}`} />}
      </span>
    </span>
  );
};

export default TerminalText;
