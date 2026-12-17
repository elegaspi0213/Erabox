// Public download counter (Supabase). Counts one download per visitor per day.
(() => {
  const URL = 'https://bgrqpseilhgpytpmmfdq.supabase.co/rest/v1/rpc/';
  const KEY = 'sb_publishable_uQj4XZ70Yg0--Vna9uFB1Q_fVsoPH8_';
  const SHOW_FROM = 1; // show the real count as soon as there is one
  const call = name => fetch(URL + name, {
    method: 'POST', keepalive: true,
    headers: { apikey: KEY, 'Content-Type': 'application/json' }, body: '{}'
  }).then(r => r.ok ? r.json() : null).catch(() => null);

  window.eraboxRecordDownload = () => call('record_download');

  const els = document.querySelectorAll('[data-downloads]');
  if (!els.length) return;
  call('download_count').then(n => {
    if (typeof n !== 'number' || n < SHOW_FROM) return;
    const text = n.toLocaleString('en-US');
    els.forEach(el => {
      el.querySelector("b").textContent = text + (n === 1 ? " download" : " downloads");
      el.hidden = false;
    });
  });
})();
