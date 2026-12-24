import React, {useLayoutEffect, useState, useRef} from 'react';
import {createRoot} from 'react-dom/client';

// Keep the copy and the no-script index in Django. React owns only the tab controls.
const mount = document.querySelector('#service-tabs');
const services = [...document.querySelectorAll('.service-panel')].map(panel => ({
  panel, slug: panel.id.slice('service-'.length),
  label: panel.querySelector('h2').textContent, group: panel.dataset.group,
}));
const compact = matchMedia('(max-width: 820px)');
const reduced = matchMedia('(prefers-reduced-motion: reduce)');

function fromHash() {
  const key = location.hash.slice(1).replace(/^service-/, '');
  return services.find(s => s.slug === (key === 'reporting' ? 'ads' : key));
}

function ServiceTabs() {
  const [selected, setSelected] = useState(() => fromHash() || services[0]);
  const [horizontal, setHorizontal] = useState(compact.matches);
  const buttons = useRef(new Map());

  function reveal() {
    const area = mount.closest('.explorer');
    if (area.getBoundingClientRect().top < -10 || area.getBoundingClientRect().top > 120) {
      area.scrollIntoView({behavior: reduced.matches ? 'instant' : 'smooth', block: 'start'});
    }
  }

  useLayoutEffect(() => {
    const resize = () => setHorizontal(compact.matches);
    function followLink() {
      const entry = fromHash();
      if (!entry && location.hash) return;
      const active = entry || services[0];
      setSelected(active);
      if (document.activeElement?.matches('#service-tabs [role=tab]')) {
        buttons.current.get(active)?.focus({preventScroll: true});
      }
      if (entry) requestAnimationFrame(reveal);
    }
    function repeatLink(event) {
      const link = event.target.closest('a');
      if (link?.hash && link.hash === location.hash && fromHash() && !event.defaultPrevented) {
        reveal();
      }
    }
    compact.addEventListener('change', resize);
    window.addEventListener('hashchange', followLink);
    document.addEventListener('click', repeatLink);
    followLink();
    return () => {
      compact.removeEventListener('change', resize);
      window.removeEventListener('hashchange', followLink);
      document.removeEventListener('click', repeatLink);
    };
  }, []);

  useLayoutEffect(() => {
    for (const entry of services) {
      const {panel, slug} = entry;
      panel.hidden = entry !== selected;
      panel.setAttribute('role', 'tabpanel');
      panel.setAttribute('aria-labelledby', 'tab-' + slug);
      panel.tabIndex = 0;
    }
    const tab = buttons.current.get(selected);
    const list = tab.parentElement;
    if (horizontal) {
      list.scrollTo({left: tab.offsetLeft - (list.clientWidth - tab.offsetWidth) / 2,
                     behavior: reduced.matches ? 'instant' : 'smooth'});
    } else if (tab.offsetTop < list.scrollTop || tab.offsetTop + tab.offsetHeight > list.scrollTop + list.clientHeight) {
      list.scrollTop = tab.offsetTop - list.clientHeight / 2;
    }
  }, [selected, horizontal]);

  function select(entry, focus = false) {
    if (entry !== selected) {
      history.pushState(null, '', '#' + entry.slug);
      setSelected(entry);
    }
    if (focus) buttons.current.get(entry).focus({preventScroll: true});
    if (mount.closest('.explorer').getBoundingClientRect().top < -12) reveal();
  }
  function navigate(event, i) {
    const prev = horizontal ? 'ArrowLeft' : 'ArrowUp';
    const next = horizontal ? 'ArrowRight' : 'ArrowDown';
    const positions = {[prev]: i - 1, [next]: i + 1, Home: 0, End: services.length - 1};
    if (positions[event.key] === undefined || event.metaKey || event.altKey || event.ctrlKey) return;
    event.preventDefault();
    select(services[(positions[event.key] + services.length) % services.length], true);
  }
  return <>
    {horizontal && <label className="jump">All services
      <select value={selected.slug} onChange={e => select(services.find(s => s.slug === e.target.value))}>
        {[...new Set(services.map(s => s.group))].map(group =>
          <optgroup key={group} label={group}>{services.filter(s => s.group === group).map(s =>
            <option value={s.slug} key={s.slug}>{s.label}</option>)}</optgroup>)}
      </select>
    </label>}
    <div key="tabs" role="tablist" aria-label="Services" aria-orientation={horizontal ? 'horizontal' : 'vertical'}>
      {services.map((entry, i) => <React.Fragment key={entry.slug}>
        {!horizontal && services[i - 1]?.group !== entry.group &&
          <strong aria-hidden="true">{entry.group}</strong>}
        <button id={'tab-' + entry.slug} role="tab" type="button"
          ref={node => {if (node) buttons.current.set(entry, node); else buttons.current.delete(entry)}}
          aria-selected={entry === selected} aria-controls={entry.panel.id}
          onClick={() => select(entry)} onKeyDown={event => navigate(event, i)}
          tabIndex={entry === selected ? 0 : -1}>
          {entry.label}<svg aria-hidden="true"><use href="#arrow"/></svg>
        </button>
      </React.Fragment>)}
    </div>
  </>;
}

createRoot(mount).render(<ServiceTabs />);

function CampaignComparison() {
  const [buyers, setBuyers] = useState(10);
  const price = new Intl.NumberFormat('en-IN', {maximumFractionDigits: 2});
  return <div className="comparison">
    <label htmlFor="buyers">Try a different result for campaign B</label>
    <div className="buyer-control">
      <input id="buyers" type="range" min="1" max="25" value={buyers}
        aria-valuetext={buyers + ' qualified ' + (buyers === 1 ? 'buyer' : 'buyers')}
        onChange={e => setBuyers(Number(e.target.value))}/>
      <span>{buyers} / 25 qualified</span>
    </div>
    <div className="costs">
      <span>Cost per qualified buyer at ₹5,000 each</span>
      {[5, buyers].map((count, i) =>
        <div key={i}><b>{i === 0 ? 'A' : 'B'}</b>
          <div className="bar"><i style={{width: (100 * Math.min(5, buyers) / count) + '%'}}/></div>
          <span>₹{price.format(5000 / count)}</span>
        </div>)}
    </div>
    <output htmlFor="buyers">{buyers === 5 ? 'Both campaigns cost the same per qualified buyer.' :
      'Campaign ' + (buyers > 5 ? 'B' : 'A') + ' costs less per qualified buyer.'}</output>
  </div>;
}

function WebsiteLayout() {
  const [mobile, setMobile] = useState(false);
  return <div className="layout-preview">
    <div role="group" aria-label="Preview the sample portfolio">
      <button aria-pressed={!mobile} onClick={() => setMobile(false)}>Desktop</button>
      <button aria-pressed={mobile} onClick={() => setMobile(true)}>Mobile</button>
    </div>
    <div className={'portfolio' + (mobile ? ' narrow' : '')} aria-label="Illustrative portfolio layout">
      <div className="studio"><b>Forma Studio</b><span>Residential design</span></div>
      <div className="project">
        <div className="building" aria-hidden="true"></div>
        <div><strong>Courtyard House</strong><span>Hyderabad · 240 m²</span>
          <small>Homes in Hyderabad<br/>Projects from ₹40 lakh</small>
          <span className="mock-action">Start a brief ↗</span>
        </div>
      </div>
    </div>
  </div>;
}

createRoot(document.getElementById('campaign-comparison')).render(<CampaignComparison />);
createRoot(document.getElementById('layout-demo')).render(<WebsiteLayout />);
