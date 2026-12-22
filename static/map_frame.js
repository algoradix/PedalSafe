// Map frame: the server sends the map page inline, in the frame's srcdoc.
// MapLibre, which draws the basemap, stalls inside an about:srcdoc document,
// so the same page is reloaded into the frame from a blob: URL instead.
// (An ES module: strict, and nothing here leaks into the page's globals.)

window.addEventListener('DOMContentLoaded', () => {
  const frame = document.querySelector('iframe[srcdoc]');
  if (!frame) return;
  const url = URL.createObjectURL(new Blob([frame.srcdoc], { type: 'text/html' }));
  frame.addEventListener('load', () => URL.revokeObjectURL(url), { once: true });
  frame.removeAttribute('srcdoc');
  frame.src = url;
});
