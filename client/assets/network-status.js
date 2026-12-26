const offlineBanner = document.getElementById('offline-banner');
function updateNetworkStatus() {
  if (offlineBanner) offlineBanner.classList.toggle('hidden', navigator.onLine);
}
window.addEventListener('online', updateNetworkStatus);
window.addEventListener('offline', updateNetworkStatus);
updateNetworkStatus();
