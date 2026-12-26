// Local development serves the client on port 5500 and Django on port 8000.
// A hosted deployment serves both from one domain, so the API path is relative.
window.PILLPOINT_API_BASE = window.location.port === '5500'
  ? 'http://127.0.0.1:8000/api/v1'
  : '/api/v1';
