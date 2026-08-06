import React, { useState, useEffect } from 'react';
import './UndoToast.css';

interface UndoToastProps {
  message: string;
  onUndo: () => void;
  onConfirm: () => void;
  durationSeconds?: number;
}

export const UndoToast: React.FC<UndoToastProps> = ({
  message,
  onUndo,
  onConfirm,
  durationSeconds = 5,
}) => {
  const [timeLeft, setTimeLeft] = useState(durationSeconds);

  useEffect(() => {
    if (timeLeft <= 0) {
      onConfirm();
      return;
    }
    const timer = setInterval(() => {
      setTimeLeft((prev) => prev - 1);
    }, 1000);
    return () => clearInterval(timer);
  }, [timeLeft, onConfirm]);

  return (
    <div className="undo-toast">
      <span className="undo-message">{message}</span>
      <button className="undo-btn" onClick={onUndo}>
        ↩️ Undo ({timeLeft}s)
      </button>
    </div>
  );
};
