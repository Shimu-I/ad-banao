/* oxlint-disable */
// @ts-nocheck
/* The behaviour of the old profile.html page, copied unchanged. It is replaced piece by piece with React components. */
export function run(): void {

  tailwind.config = {
    darkMode: 'class',
    theme: { extend: {
      fontFamily: { sans: ['"DM Sans"', 'sans-serif'], serif: ['"Source Serif 4"', 'Georgia', 'serif'] },
      colors: { cream: '#f6f0e4', forest: '#1d4a37', sage: '#8cc9a2', ink: '#12221b' }
    } }
  }
  // apply saved theme before paint
  try { if (localStorage.getItem('theme') === 'dark') document.documentElement.classList.add('dark'); } catch (e) {}


  const $ = id => document.getElementById(id);

  // profile menu
  const btn = $('avatarBtn'), menu = $('menu');
  btn.addEventListener('click', e => {
    e.stopPropagation();
    const open = menu.classList.toggle('hidden') === false;
    btn.setAttribute('aria-expanded', open);
  });
  document.addEventListener('click', e => { if (!$('menuWrap').contains(e.target)) { menu.classList.add('hidden'); btn.setAttribute('aria-expanded', false); } });
  document.addEventListener('keydown', e => { if (e.key === 'Escape') menu.classList.add('hidden'); });

  // theme toggle
  $('themeBtn').addEventListener('click', () => {
    const dark = document.documentElement.classList.toggle('dark');
    try { localStorage.setItem('theme', dark ? 'dark' : 'light'); } catch (e) {}
  });

  const show = (el, t, ok) => { el.textContent = t; el.className = 'msg mt-3 rounded-xl px-4 py-2 text-sm ' + (ok ? 'ok bg-sage/30' : 'err bg-red-100 text-red-800 dark:bg-red-500/15 dark:text-red-300'); };
  const busy = (b, on) => { b.disabled = on; b.classList.toggle('opacity-60', on); };

  function fill(u) {
    $('who').textContent = 'Signed in as ' + u.email;
    $('menuName').textContent = u.display_name || u.email;
    $('menuEmail').textContent = u.email;
    const ch = (Array.from(u.display_name || u.email)[0] || 'U').toUpperCase();
    $('navInitial').textContent = ch; $('bigInitial').textContent = ch;
    [['email','email'],['name','display_name'],['biz','business_name'],['phone','phone'],['lang','language']]
      .forEach(([id, k]) => { $(id).value = u[k] || (k === 'language' ? 'en' : ''); });
  }
  AdBanaoAuth.requireUser('/next/#signin').then(fill).catch(() => { $('who').textContent = 'Could not load your profile.'; });

  $('profileForm').addEventListener('submit', e => {
    e.preventDefault();
    const msg = $('profile-msg'), b = $('saveBtn');
    if (!$('name').value.trim()) { show(msg, 'Name is required.', false); return; }
    busy(b, true);
    AdBanaoAuth.updateProfile({
      display_name: $('name').value,
      business_name: $('biz').value.trim() || null,
      phone: $('phone').value.trim() || null,
      language: $('lang').value,
    }).then(u => { fill(u); show(msg, 'Saved.', true); })
      .catch(err => show(msg, err.message, false))
      .finally(() => busy(b, false));
  });

  $('pwForm').addEventListener('submit', e => {
    e.preventDefault();
    const msg = $('password-msg'), b = $('pwBtn');
    if ($('new').value.length < 8) { show(msg, 'New password must be 8 or more characters.', false); return; }
    busy(b, true);
    AdBanaoAuth.changePassword($('cur').value, $('new').value)
      .then(() => { $('cur').value = ''; $('new').value = ''; show(msg, 'Password changed. Other devices were signed out.', true); })
      .catch(err => show(msg, err.message, false))
      .finally(() => busy(b, false));
  });

  $('logout').addEventListener('click', () => {
    AdBanaoAuth.logout().catch(() => {}).finally(() => { window.location.href = '/next/#signin'; });
  });

  // photo preview only (no upload endpoint yet)
  $('photo').addEventListener('change', e => {
    const f = e.target.files[0]; if (!f || !f.type.startsWith('image/')) return;
    const url = URL.createObjectURL(f);
    ['navAvatar', 'bigAvatar'].forEach(id => { $(id).src = url; $(id).classList.remove('hidden'); });
    $('navInitial').classList.add('hidden'); $('bigInitial').classList.add('hidden');
  });

}
