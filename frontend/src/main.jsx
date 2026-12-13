import React, { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import './style.css';

const healthLabels = {
  checking: 'در حال بررسی…',
  healthy: 'سالم',
  unavailable: 'در دسترس نیست',
};

async function readJson(path, signal) {
  const response = await fetch(path, { signal, cache: 'no-store' });
  if (!response.ok) throw new Error('Request failed');
  return response.json();
}

function Dashboard() {
  const [api, setApi] = useState('checking');
  const [database, setDatabase] = useState('checking');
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
          (body) => setStatus(body.status === 'ok' ? 'healthy' : 'unavailable'),
          () => { if (!controller.signal.aborted) setStatus('unavailable'); },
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
      <h1>هوش مصنوعی بازار ایران | امیر</h1>
      <p>گردآوری داده‌های بازار غیرفعال است.</p>
      <section>
        <h2>وضعیت سامانه</h2>
        <dl aria-live="polite">
          <div><dt>رابط برنامه‌نویسی سامانه</dt><dd>{healthLabels[api]}</dd></div>
          <div><dt>پایگاه دادهٔ <bdi dir="ltr">PostgreSQL / TimescaleDB</bdi></dt><dd>{healthLabels[database]}</dd></div>
        </dl>
      </section>
      <section>
        <h2>فهرست نمادهای دیده‌بان</h2>
        {Array.isArray(watchlist) ? (
          watchlist.length ? (
            <ul>{watchlist.map((symbol) => <li key={symbol}>{symbol}</li>)}</ul>
          ) : <p>فهرست دیده‌بان خالی است.</p>
        ) : <p>{watchlist === undefined ? 'در حال بارگیری فهرست دیده‌بان…' : 'فهرست دیده‌بان در دسترس نیست.'}</p>}
      </section>
    </main>
  );
}

createRoot(document.getElementById('root')).render(<Dashboard />);
