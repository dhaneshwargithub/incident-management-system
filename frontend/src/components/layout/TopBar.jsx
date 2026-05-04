import { useState, useEffect } from 'react';
import { format } from 'date-fns';

export default function TopBar({ title }) {
  const [time, setTime] = useState(new Date());

  useEffect(() => {
    const timer = setInterval(() => setTime(new Date()), 1000);
    return () => clearInterval(timer);
  }, []);

  const formattedTime = format(time, "HH:mm:ss").toUpperCase() + ' UTC';

  return (
    <header className="topbar">
      <div className="topbar-title">{title}</div>
      
      <div className="topbar-center">
        <div className="live-dot" />
        <span className="live-text">LIVE</span>
      </div>
      
      <div className="topbar-clock">{formattedTime}</div>
    </header>
  );
}
