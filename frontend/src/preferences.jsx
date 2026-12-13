import React, { useEffect, useState } from 'react';

const prefix = 'amir-market:';

export function usePreference(key, fallback) {
  const [value, setValue] = useState(() => {
    try {
      const stored = localStorage.getItem(prefix + key);
      return stored === null ? fallback : JSON.parse(stored);
    } catch {
      return fallback;
    }
  });
  useEffect(() => {
    try {
      localStorage.setItem(prefix + key, JSON.stringify(value));
    } catch {
      // The dashboard still works when browser storage is disabled.
    }
  }, [key, value]);
  return [value, setValue];
}

export function PersistentDetails({ preference, children, ...attributes }) {
  const [open, setOpen] = usePreference(preference, false);
  return (
    <details {...attributes} open={open} onToggle={(event) => {
      if (event.currentTarget.open !== open) setOpen(event.currentTarget.open);
    }}>
      {children}
    </details>
  );
}
