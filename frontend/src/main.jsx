import React from 'react';
import { createRoot } from 'react-dom/client';
import '@fontsource-variable/vazirmatn';
import './style.css';
import { OptionsIntelligence } from './options-intelligence';

createRoot(document.getElementById('root')).render(
  <div className="workspace compact-market"><main id="dashboard"><OptionsIntelligence /></main></div>
);
