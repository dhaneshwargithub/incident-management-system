import { useEffect, useState } from 'react';
import { NavLink } from 'react-router-dom';
import { ShieldAlert, Activity } from 'lucide-react';
import { fetchHealth } from '../../api/client';

export default function Sidebar() {
  const [health, setHealth] = useState({
    postgresql: 'checking',
    mongodb: 'checking',
    redis: 'checking',
  });

  useEffect(() => {
    async function checkHealth() {
      try {
        const data = await fetchHealth();
        setHealth({
          postgresql: data.postgres === 'connected' ? 'connected' : 'error',
          mongodb: data.mongodb === 'connected' ? 'connected' : 'error',
          redis: data.redis === 'connected' ? 'connected' : 'error',
        });
      } catch (err) {
        setHealth({ postgresql: 'error', mongodb: 'error', redis: 'error' });
      }
    }

    checkHealth();
    const interval = setInterval(checkHealth, 15000);
    return () => clearInterval(interval);
  }, []);

  const navItems = [
    { label: 'Live Feed', icon: Activity, path: '/' },
  ];

  function getDotClass(status) {
    if (status === 'connected') return 'green';
    if (status === 'error') return 'red';
    return 'amber';
  }

  function getStatusVal(status) {
    if (status === 'connected') return 'OK';
    if (status === 'error') return 'ERR';
    return '...';
  }
  
  function getStatusValClass(status) {
    if (status === 'connected') return 'ok';
    if (status === 'error') return 'err';
    return '';
  }

  return (
    <aside className="sidebar">
      <div className="sidebar-logo">
        <div className="logo-icon">
          <ShieldAlert size={16} />
        </div>
        <div>
          <span className="logo-name">IMS</span>
          <span className="logo-sub">Incident Command</span>
        </div>
      </div>

      <nav className="sidebar-nav">
        {navItems.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.path}
              to={item.path}
              className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}
            >
              <Icon size={16} />
              <span>{item.label}</span>
            </NavLink>
          );
        })}
      </nav>

      <div className="sidebar-status">
        <div className="status-label">SYSTEM STATUS</div>
        
        {['postgresql', 'mongodb', 'redis'].map((service) => (
          <div key={service} className="status-row">
            <div className={`dot ${getDotClass(health[service])}`} />
            <span className="status-name">{service.charAt(0).toUpperCase() + service.slice(1)}</span>
            <span className={`status-val ${getStatusValClass(health[service])}`}>
              {getStatusVal(health[service])}
            </span>
          </div>
        ))}
      </div>
    </aside>
  );
}
