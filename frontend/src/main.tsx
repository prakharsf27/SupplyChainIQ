import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { App } from './App';
import './index.css';

// Recover once automatically if a new deployment invalidated a cached lazy chunk hash.
const PRELOAD_RELOAD_KEY = 'supplychainiq_preload_reloaded';
window.addEventListener('vite:preloadError', (event) => {
  const alreadyReloaded = window.sessionStorage.getItem(PRELOAD_RELOAD_KEY) === '1';
  if (!alreadyReloaded) {
    event.preventDefault();
    window.sessionStorage.setItem(PRELOAD_RELOAD_KEY, '1');
    window.location.reload();
  }
});

// Clear the one-shot reload flag after a clean page boot.
window.addEventListener('load', () => {
  window.sessionStorage.removeItem(PRELOAD_RELOAD_KEY);
});

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
