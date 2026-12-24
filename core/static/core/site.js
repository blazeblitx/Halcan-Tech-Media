(() => {
  const menu=document.querySelector('.menu'), nav=document.querySelector('.primary');
  function toggle(open) {
    menu.setAttribute('aria-expanded',String(open));
    nav.classList.toggle('open',open);
  }
  menu.addEventListener('click',()=>{
    const open=!nav.classList.contains('open');
    toggle(open); if(open) nav.querySelector('a,button').focus();
  });
  const serviceNav = nav.querySelector('.service-nav');
  const browse = nav.querySelector('.browse');
  const directory = nav.querySelector('#directory');
  function showServices(open) {
    if (!browse) return;
    browse.setAttribute('aria-expanded', String(open));
    directory.hidden = !open;
  }
  if (browse) {
    browse.hidden = false;
    browse.addEventListener('click', () => showServices(directory.hidden));
    serviceNav.addEventListener('focusout', e => {
      if (e.relatedTarget && !serviceNav.contains(e.relatedTarget)) showServices(false);
    });
  }
  document.addEventListener('keydown', e => {
    if (e.key !== 'Escape') return;
    if (directory && !directory.hidden) {showServices(false); browse.focus()}
    else if (nav.classList.contains('open')) {toggle(false); menu.focus()}
  });
  document.addEventListener('click', e => {
    const link = e.target.closest('a');
    if (!serviceNav?.contains(e.target) || link || menu.contains(e.target)) showServices(false);
    if ((!menu.contains(e.target) && !nav.contains(e.target)) || link) toggle(false);
  });
  nav.addEventListener('focusout', e => {
    if (e.relatedTarget && !nav.contains(e.relatedTarget) && !menu.contains(e.relatedTarget)) {
      toggle(false);
    }
  });

  const prefs = document.getElementById('cookie-settings');
  const remember = prefs.querySelector('input');
  const notice = document.querySelector('.notice');
  function savedFinish() {
    try {
      const name = document.cookie.split(/;\s*/).find(part => part.startsWith('halcan_finish='))?.split('=')[1];
      return ['chrome', 'cobalt', 'outline'].includes(name) ? name : null;
    } catch {return null}
  }
  let finish = savedFinish() || 'chrome';
  let clear;
  function saveStyle(allowed) {
    const secure = location.protocol === 'https:' ? '; Secure' : '';
    try {
      document.cookie = 'halcan_finish=' + (allowed ? finish : '') + '; Max-Age=' +
        (allowed ? 180*86400 : 0) + '; Path=/; SameSite=Lax' + secure;
      return savedFinish() === (allowed ? finish : null);
    } catch {return false}
  }
  function setFinish(choice, persist) {
    finish = choice;
    const art = document.querySelector('.art');
    if (!art) return;
    art.dataset.finish = choice;
    for (const button of art.querySelectorAll('[data-finish]')) {
      button.setAttribute('aria-pressed', String(button.dataset.finish === choice));
    }
    art.dispatchEvent(new Event('finishchange'));
    if (persist && savedFinish()) saveStyle(true);
  }
  setFinish(finish, false);
  document.querySelectorAll('button[data-finish]').forEach(b =>
    b.addEventListener('click', () => setFinish(b.dataset.finish, true)));
  document.querySelectorAll('[data-settings]').forEach(b => {
    b.hidden = false;
    b.addEventListener('click', () => {
      remember.checked = !!savedFinish();
      prefs.returnValue = 'cancel';
      prefs.showModal();
    });
  });
  prefs.addEventListener('close', () => {
    if (prefs.returnValue !== 'save') return;
    const success = saveStyle(remember.checked);
    notice.textContent = success
      ? (remember.checked ? 'Falcon preference saved' : 'Only essential cookies enabled')
      : 'Could not update cookies. Check your browser settings.';
    clearTimeout(clear);
    clear = setTimeout(() => notice.textContent = '', 3000);
  });
  const reveal=document.querySelector('.reveal');
  if (reveal) {
    const field=document.getElementById(reveal.getAttribute('aria-controls'));
    reveal.hidden=false;
    reveal.addEventListener('click',()=>{
      const visible=field.type==='password';
      field.type=visible?'text':'password';
      reveal.textContent=visible?'Hide':'Show';
      reveal.setAttribute('aria-label',reveal.textContent+' password');
    });
  }
  const slides=[...document.querySelectorAll('.slide')];
  let index=0;
  document.querySelectorAll('[data-step]').forEach(b=>b.addEventListener('click',()=>{
    index=(index+Number(b.dataset.step)+slides.length)%slides.length;
    slides.forEach((el,i)=>{el.hidden=i!==index});
    document.querySelector('.slide-number').textContent=String(index+1).padStart(2,'0');
    document.querySelector('.track span').style.transform='translateX('+100*index+'%)';
  }));
  if (window.location.hash) {
    const panel=document.getElementById(window.location.hash.slice(1));
    if(panel?.matches('details.plan')) panel.open=true;
  }
  // Some browsers have no font containing the Indian rupee glyph.
  const test=document.createElement('canvas').getContext('2d');
  if(test) {
    test.font='28px "Helvetica Neue",Helvetica,Arial,sans-serif';
    const currency=char=>{
      test.clearRect(0,0,60,40);test.fillText(char,1,30);
      return test.canvas.toDataURL();
    };
    if(currency('₹')===currency('\u{10ffff}')){
      const walker=document.createTreeWalker(document.querySelector('main'),NodeFilter.SHOW_TEXT);
      let node;
      while((node=walker.nextNode())) {
        if(!node.parentElement.closest('textarea,script,style,[contenteditable]') && node.data.includes('₹'))node.data=node.data.replaceAll('₹','INR ');
      }
    }
  }
  document.querySelectorAll('.table').forEach(el=>{el.tabIndex=0});
})();
