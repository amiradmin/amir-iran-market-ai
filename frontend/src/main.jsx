import React, { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import './style.css';

async function readJson(path, signal) {
  const response = await fetch(path, { signal, cache: 'no-store' });
  if (!response.ok) throw new Error('Request failed');
  return response.json();
}

function Dashboard() {
  const [api, setApi] = useState('Checking');
  const [database, setDatabase] = useState('Checking');
  const [watchlist, setWatchlist] = useState(undefined);

  useEffect(() => {
    const controller = new AbortController();
    const update = () => {
      const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(8000)]);
      for (const [path, setStatus] of [
        ['/api/health', setApi],
        ['/api/health/db', setDatabase],
      ]) {
        readJson(path, signal).then(
          (body) => setStatus(body.status === 'ok' ? 'Healthy' : 'Unavailable'),
          () => { if (!controller.signal.aborted) setStatus('Unavailable'); },
        );
      }
      readJson('/api/watchlist', signal).then(
        setWatchlist,
        () => { if (!controller.signal.aborted) setWatchlist(null); },
      );
    };
    update();
    const timer = setInterval(update, 15000);
    return () => {
      clearInterval(timer);
      controller.abort();
    };
  }, []);

  return (
    <main>
      <h1>Amir Iran Market AI</h1>
      <p>Market data collection is inactive.</p>
      <section>
        <h2>System health</h2>
        <dl aria-live="polite">
          <div><dt>Backend API</dt><dd>{api}</dd></div>
          <div><dt>PostgreSQL / TimescaleDB</dt><dd>{database}</dd></div>
        </dl>
      </section>
      <section>
        <h2>Configured watchlist</h2>
        {Array.isArray(watchlist) ? (
          watchlist.length ? (
            <ul>{watchlist.map((symbol) => <li key={symbol} lang="fa" dir="rtl">{symbol}</li>)}</ul>
          ) : <p>The watchlist is empty.</p>
        ) : <p>{watchlist === undefined ? 'Loading watchlist…' : 'Watchlist unavailable.'}</p>}
      </section>
    </main>
  );
}

createRoot(document.getElementById('root')).render(<Dashboard />);
