() => { // NOSONAR: one arrow function, run by page.evaluate in hero_behaviour.py
  const q = (s) => document.querySelector(s);
  const txt = (s) => { const e = q(s); return e ? e.textContent.trim().replace(/\s+/g, ' ') : null; };
  const val = (s) => { const e = q(s); return e ? e.value : null; };
  return {
    hash: location.hash,
    focus: document.activeElement ? (document.activeElement.id || document.activeElement.tagName) : null,
    fields: { name: val('#fName'), price: val('#fPrice'), feature: val('#fFeature'), adprice: val('#fAdPrice') },
    slider: { value: val('#fSlider'), max: q('#fSlider') && q('#fSlider').max, p: q('#fSlider') && q('#fSlider').style.getPropertyValue('--p') },
    ad: { name: txt('#adName'), feature: txt('#adFeature'), price: txt('#adPrice'), art: q('#ad') && q('#ad').dataset.art,
          artNodes: q('#adArt') ? q('#adArt').querySelectorAll('*').length : null, leavesNodes: q('#adLeaves') ? q('#adLeaves').querySelectorAll('*').length : null },
    status: { level: q('#status') && q('#status').dataset.level, msg: txt('#statusMsg'), checking: q('#status') && q('#status').classList.contains('is-checking'),
              icon: q('#statusIcon') && q('#statusIcon').getAttribute('href') },
    list: { hidden: q('#checkList') && q('#checkList').hidden,
            items: [...document.querySelectorAll('#checkList li')].map(li => (li.dataset.level || '') + ' | ' + li.textContent.trim().replace(/\s+/g, ' ')) },
    buttons: { check: q('#checkBtn') && q('#checkBtn').disabled, busy: q('#checkBtn') && q('#checkBtn').getAttribute('aria-busy'), checkLabel: txt('#checkLabel'),
               approve: q('#approveBtn') && q('#approveBtn').disabled, done: q('#approveBtn') && q('#approveBtn').dataset.done, approveLabel: txt('#approveLabel'),
               hint: txt('#approveHint'), hintHidden: q('#approveHint') && q('#approveHint').hidden, copyHidden: q('#copyBtn') && q('#copyBtn').hidden },
    steps: [...document.querySelectorAll('.step')].map(s => s.dataset.state + (s.classList.contains('is-tour') ? '+tour' : '')),
    heroText: q('.hero') ? q('.hero').innerText.replace(/\s+/g, ' ').trim() : null,
    toast: q('#toast') ? q('#toast').className + ' | ' + q('#toast').textContent : null,
  };
}