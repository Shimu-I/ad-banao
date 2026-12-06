/* oxlint-disable */
// @ts-nocheck
/* The behaviour of the profile page. It is replaced piece by piece with React components. */
export function run(): void {

  const $ = id => document.getElementById(id);
  const root = document.documentElement;
  const store = { get: k => { try { return localStorage.getItem(k); } catch (e) { return null; } }, set: (k, v) => { try { localStorage.setItem(k, v); } catch (e) {} } };

  // theme: the same saved choice as the home page and the dashboard
  root.dataset.theme = (store.get('adbanao-theme') || store.get('theme')) === 'dark' ? 'dark' : 'light';
  const themeBtn = $('themeBtn');
  const syncTheme = () => { themeBtn.dataset.mode = root.dataset.theme === 'dark' ? 'dark' : 'light'; };
  themeBtn.addEventListener('click', () => {
    const next = root.dataset.theme === 'dark' ? 'light' : 'dark';
    root.dataset.theme = next; store.set('adbanao-theme', next); store.set('theme', next); syncTheme();
  });
  syncTheme();

  // account menu and the small-screen menu
  const btn = $('avatarBtn'), menu = $('avatarMenu');
  const closeMenu = () => { menu.hidden = true; btn.setAttribute('aria-expanded', 'false'); };
  btn.addEventListener('click', e => { e.stopPropagation(); menu.hidden = !menu.hidden; btn.setAttribute('aria-expanded', String(!menu.hidden)); });
  document.addEventListener('click', e => { if (!$('avatarWrap').contains(e.target)) closeMenu(); });
  document.addEventListener('keydown', e => { if (e.key === 'Escape') closeMenu(); });
  const menuBtn = $('menuBtn'), mobileNav = $('mobileNav');
  const setMenu = open => {
    mobileNav.hidden = !open; menuBtn.setAttribute('aria-expanded', String(open));
    $('menuIcon').innerHTML = open ? '<path d="M6 6l12 12M18 6L6 18"/>' : '<path d="M4 7h16M4 12h16M4 17h16"/>';
  };
  menuBtn.addEventListener('click', () => setMenu(mobileNav.hidden));
  mobileNav.addEventListener('click', e => { if (e.target.closest('a')) setMenu(false); });

  const show = (el, t, ok) => { el.textContent = t; el.className = 'msg ' + (ok ? 'ok' : 'err'); };
  const busy = (b, on) => { b.disabled = on; };

  function fill(u) {
    $('who').textContent = 'Signed in as ' + u.email;
    const ch = (Array.from(u.display_name || u.email)[0] || 'U').toUpperCase();
    btn.textContent = ch; $('bigInitial').textContent = ch;
    $('avName').textContent = u.display_name || u.email; $('avEmail').textContent = u.email;
    $('avatarWrap').classList.add('on'); $('dashBtn').classList.add('on');
    if (u.role === 'admin') { $('avAdmin').hidden = false; $('mobAdmin').hidden = false; $('roleChip').hidden = false; }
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

  const signOut = () => AdBanaoAuth.logout().catch(() => {}).finally(() => { window.location.href = '/next/#signin'; });
  $('avOut').addEventListener('click', signOut);
  $('mobOut').addEventListener('click', signOut);

  // photo preview only (no upload endpoint yet)
  $('photo').addEventListener('change', e => {
    const f = e.target.files[0]; if (!f || !f.type.startsWith('image/')) return;
    const url = URL.createObjectURL(f);
    $('bigAvatar').src = url; $('bigAvatar').classList.remove('hidden'); $('bigInitial').classList.add('hidden');
  });

}
