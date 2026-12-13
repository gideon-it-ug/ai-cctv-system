import { useState, useEffect, useMemo } from 'react';
import axios from 'axios';
import './App.css';

// Same PC as Django by default. To view the dashboard from another device,
// create dashboard/.env with VITE_API_ROOT=http://YOUR_PC_IP:8000/api
const API_ROOT = import.meta.env.VITE_API_ROOT || 'http://127.0.0.1:8000/api';

const TYPE_META = {
  person: { label: 'PERSON', color: 'green' },
  vehicle: { label: 'VEHICLE', color: 'blue' },
  animal: { label: 'ANIMAL', color: 'amber' },
  abandoned_object: { label: 'ABANDONED OBJECT', color: 'red' },
  license_plate: { label: 'PLATE', color: 'purple' },
  motion: { label: 'MOTION', color: 'amber' },
};

const metaFor = (type) =>
  TYPE_META[type] || { label: String(type).toUpperCase(), color: 'gray' };

function describeEvent(event) {
  switch (event.event_type) {
    case 'person':
      return `${event.person_count} ${event.person_count === 1 ? 'person' : 'people'}`;
    case 'vehicle':
    case 'animal':
      return event.detected_class || '';
    case 'license_plate':
      return event.plate_number || '';
    case 'abandoned_object':
      return 'Unattended item';
    default:
      return '';
  }
}

function App() {
  const [events, setEvents] = useState([]);
  const [cameras, setCameras] = useState([]);
  const [error, setError] = useState(null);
  const [filter, setFilter] = useState('all');
  const [selected, setSelected] = useState(null);

  const fetchData = async () => {
    try {
      const [eventsRes, camerasRes] = await Promise.all([
        axios.get(`${API_ROOT}/events/`),
        axios.get(`${API_ROOT}/cameras/`),
      ]);
      setEvents(eventsRes.data.results || eventsRes.data);
      setCameras(camerasRes.data.results || camerasRes.data);
      setError(null);
    } catch (err) {
      setError('Backend unreachable');
    }
  };

  useEffect(() => {
    fetchData();
    const interval = setInterval(fetchData, 4000);
    return () => clearInterval(interval);
  }, []);

  useEffect(() => {
    const onKey = (e) => {
      if (e.key === 'Escape') setSelected(null);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  const todayStr = new Date().toDateString();

  const todayEvents = useMemo(
    () => events.filter((e) => new Date(e.timestamp).toDateString() === todayStr),
    [events, todayStr]
  );

  const countsToday = useMemo(() => {
    const counts = {};
    todayEvents.forEach((e) => {
      counts[e.event_type] = (counts[e.event_type] || 0) + 1;
    });
    return counts;
  }, [todayEvents]);

  const countsAll = useMemo(() => {
    const counts = {};
    events.forEach((e) => {
      counts[e.event_type] = (counts[e.event_type] || 0) + 1;
    });
    return counts;
  }, [events]);

  const typesPresent = Object.keys(countsAll);

  const visibleEvents = useMemo(
    () =>
      (filter === 'all' ? events : events.filter((e) => e.event_type === filter)).slice(0, 100),
    [events, filter]
  );

  const onlineCount = cameras.filter((c) => c.online).length;

  return (
    <div className="app">
      <aside className="sidebar">
        <div className="brand">
          <span className="brand-dot" />
          SENTRY<span className="brand-accent">CV</span>
        </div>

        <div className="sidebar-section-label">
          Cameras
          <span className="section-count">
            {onlineCount}/{cameras.length} online
          </span>
        </div>
        {cameras.length === 0 && <div className="empty-hint">No cameras registered yet</div>}
        {cameras.map((cam) => (
          <div className="camera-row" key={cam.id}>
            <span className={`status-dot ${cam.online ? 'online' : 'offline'}`} />
            <span className="camera-name">{cam.name}</span>
            <span className="camera-state">{cam.online ? 'LIVE' : 'OFFLINE'}</span>
          </div>
        ))}

        <div className="sidebar-section-label">Today</div>
        <div className="stat-block">
          <div className="stat-value">{todayEvents.length}</div>
          <div className="stat-label">detections</div>
        </div>

        <div className="today-breakdown">
          {Object.keys(countsToday).length === 0 && (
            <div className="empty-hint">Nothing detected today</div>
          )}
          {Object.entries(countsToday).map(([type, count]) => (
            <div className="breakdown-row" key={type}>
              <span className={`dot ${metaFor(type).color}`} />
              <span className="breakdown-label">{metaFor(type).label}</span>
              <span className="breakdown-count">{count}</span>
            </div>
          ))}
        </div>
      </aside>

      <main className="main-panel">
        <header className="topbar">
          <h1>Event Feed</h1>
          {error && <span className="error-pill">{error}</span>}
        </header>

        <div className="filters">
          <button
            className={`chip ${filter === 'all' ? 'active' : ''}`}
            onClick={() => setFilter('all')}
          >
            All <span className="chip-count">{events.length}</span>
          </button>
          {typesPresent.map((type) => (
            <button
              key={type}
              className={`chip ${filter === type ? 'active' : ''}`}
              onClick={() => setFilter(type)}
            >
              <span className={`dot ${metaFor(type).color}`} />
              {metaFor(type).label}
              <span className="chip-count">{countsAll[type]}</span>
            </button>
          ))}
        </div>

        <div className="event-list">
          {visibleEvents.length === 0 && (
            <div className="empty-state">No events yet. Monitoring will populate this feed.</div>
          )}
          {visibleEvents.map((event) => {
            const meta = metaFor(event.event_type);
            const detail = describeEvent(event);
            return (
              <div className="event-row" key={event.id}>
                {event.image ? (
                  <img
                    className="event-thumb"
                    src={event.image}
                    alt=""
                    onClick={() => setSelected(event)}
                  />
                ) : (
                  <div className="event-thumb placeholder" />
                )}
                <div className="event-info">
                  <div className="event-title">
                    <span className={`badge ${meta.color}`}>{meta.label}</span>
                    {event.camera_name}
                    {detail && <span className="event-detail">{detail}</span>}
                  </div>
                  <div className="event-meta">
                    {event.event_type !== 'abandoned_object' && (
                      <span>{(event.confidence * 100).toFixed(0)}% confidence</span>
                    )}
                    <span className="timestamp">{new Date(event.timestamp).toLocaleString()}</span>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </main>

      {selected && (
        <div className="modal-backdrop" onClick={() => setSelected(null)}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <button className="modal-close" onClick={() => setSelected(null)}>
              ×
            </button>
            {selected.image && <img src={selected.image} alt="" />}
            <div className="modal-info">
              <span className={`badge ${metaFor(selected.event_type).color}`}>
                {metaFor(selected.event_type).label}
              </span>
              <span>{selected.camera_name}</span>
              {describeEvent(selected) && <span>{describeEvent(selected)}</span>}
              <span className="timestamp">{new Date(selected.timestamp).toLocaleString()}</span>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default App;