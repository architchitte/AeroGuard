/**
 * API Configuration
 *
 * Centralized settings for API connectivity.
 * Automatically switches between local development and production.
 */
export const API_BASE_URL =
    import.meta.env.VITE_API_BASE_URL ||
    (window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1'
        ? 'http://localhost:8000'
        : 'https://aeroguard-deploy.onrender.com');

export const ML_REQUEST_TIMEOUT_MS = 330000;

export const DEFAULT_HEADERS = {
    'Content-Type': 'application/json',
};
