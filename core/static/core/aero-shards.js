/* Wait for the first WebGPU frame. Only initialise Canvas on unsupported devices or failure. */
(() => {
  const host = document.getElementById('aero-background');
  if (!host) return;
  const canvas = host.querySelector('.aero-preview');
  const engine = document.getElementById('aero-engine');
  host.dataset.renderer = 'pending';
  let ctx;
  const motion = matchMedia('(prefers-reduced-motion: reduce)');
  const coarse = matchMedia('(pointer: coarse), (max-width: 760px)');
  const home = host.dataset.intensity === 'full';
  const buttons = [...document.querySelectorAll('[data-aero-toggle]')];
  let width = 1, height = 1, scale = 1, raf = 0, time = 0, last = 0;
  let paused = false, shards = [], markers = [];
  let seed = 7399;
  const random = () => { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; };
  const tau = Math.PI * 2;
  const layers = [
    { y: .64, slope: -.31, amplitude: .12, phase: 0.3, size: 1, alpha: .85 },
    { y: .49, slope: .24, amplitude: .13, phase: 2.5, size: .67, alpha: .46 },
    { y: .75, slope: -.11, amplitude: .17, phase: 4.0, size: .42, alpha: .28 },
    { y: .27, slope: .16, amplitude: .08, phase: 1.5, size: .27, alpha: .18 },
  ];
  function createParticles() {
    seed = 7399;
    const count = coarse.matches ? (home ? 150 : 90) : (home ? 380 : 200);
    shards = Array.from({length: count}, (_, i) => {
      const layer = i % layers.length;
      const sides = 3 + Math.floor(random()*3);
      return {
        layer, u: random(), phase: random()*tau, offset: (random()-.5)*2,
        drift: .027 + random()*.035, size: .65+random()*1.2,
        angle: random()*tau, points: Array.from({length: sides}, (_, j) => {
          const a = j*tau/sides + (random()-.5)*.5;
          const r = .66 + random()*.4;
          return [Math.cos(a)*r, Math.sin(a)*r];
        }),
      };
    }).sort((a,b) => b.layer-a.layer);
    markers = Array.from({length: coarse.matches ? 20 : 52}, () => ({
      x: random(), y: random(), alpha: .09+random()*.17, size: 2+random()*2, phase: random()*tau
    }));
  }
  function resize() {
    if (host.dataset.renderer !== 'canvas') return;
    width = Math.max(1, host.clientWidth);
    height = Math.max(1, host.clientHeight);
    scale = Math.min(devicePixelRatio || 1, coarse.matches ? 1.15 : 1.5, Math.sqrt(2200000/(width*height)));
    canvas.width = Math.round(width*scale);
    canvas.height = Math.round(height*scale);
    ctx.setTransform(scale,0,0,scale,0,0);
    createParticles();
    draw();
  }
  function draw() {
    ctx.clearRect(0,0,width,height);
    const base = Math.max(8, Math.min(width,height)*.024);
    for (const p of markers) {
      const x = p.x*width, y=p.y*height;
      const opacity = p.alpha*(.72+.28*Math.cos(time*.35+p.phase));
      ctx.strokeStyle = 'rgba(119,169,255,'+opacity+')';
      ctx.lineWidth=.8;
      ctx.beginPath();
      ctx.moveTo(x-p.size,y); ctx.lineTo(x+p.size,y);
      ctx.moveTo(x,y-p.size); ctx.lineTo(x,y+p.size); ctx.stroke();
    }
    for (const p of shards) {
      const layer=layers[p.layer];
      const u=((p.u+time*p.drift)%1+1)%1;
      const x=(u*1.28-.14)*width;
      const wave = u*tau*1.04 + layer.phase + time*.38;
      const ribbon = layer.y + layer.slope*(u-.5) + Math.sin(wave)*layer.amplitude;
      const bend = Math.sin(wave+.9+p.phase*.13);
      const y=(ribbon+p.offset*(.026+.042*Math.abs(bend)))*height;
      const r=base*layer.size*p.size*(.6+.4*Math.abs(bend));
      const angle=p.angle + Math.sin(time*.5+p.phase)*.6 + wave*.22;
      const stretch=.22+.62*Math.abs(Math.sin(wave+p.phase));
      const fade=Math.min(1,u*8,(1-u)*8);
      const alpha=layer.alpha*fade;
      if(alpha<=.005) continue;
      ctx.save();ctx.translate(x,y);ctx.rotate(angle);
      const polygon = (dx=0,dy=0) => {
        ctx.beginPath();
        p.points.forEach(([a,b],i) => {
          const xx=a*r+dx, yy=b*r*stretch+dy;
          if(i===0)ctx.moveTo(xx,yy);else ctx.lineTo(xx,yy);
        });
        ctx.closePath();
      };
      ctx.lineWidth=Math.max(.55,layer.size);
      // Offset back face and crisp edge suggest beveled glass.
      const thickness = 1.2*layer.size;
      polygon(thickness,thickness);
      ctx.fillStyle='rgba(13,36,95,'+(alpha*.44)+')';ctx.fill();
      polygon();
      const shine=.5+.5*Math.cos(wave+p.phase);
      ctx.fillStyle='rgba(37,85,190,'+(alpha*(.12+shine*.18))+')';ctx.fill();
      ctx.strokeStyle='rgba(113,170,255,'+(alpha*(.3+shine*.53))+')';ctx.stroke();
      const a=p.points[0],b=p.points[1];
      ctx.beginPath();ctx.moveTo(a[0]*r,a[1]*r*stretch);
      ctx.lineTo(b[0]*r,b[1]*r*stretch);
      ctx.strokeStyle='rgba(219,237,255,'+(alpha*shine*.75)+')';ctx.stroke();
      ctx.restore();
    }
  }
  function stop(){if(raf)cancelAnimationFrame(raf);raf=0;last=0;}
  function shouldRun(){return host.dataset.renderer==='canvas'&&!paused&&!motion.matches&&!document.hidden;}
  function frame(now){
    raf=0;
    if(!shouldRun())return;
    if(!last)last=now;
    const elapsed=now-last;
    // Limit raster work to 30fps on phones and secondary pages.
    const interval=coarse.matches||!home?1000/30:1000/45;
    if(elapsed>=interval-1){time+=Math.min(elapsed,70)/1000;last=now;draw();}
    raf=requestAnimationFrame(frame);
  }
  function sync(){
    stop();
    if(host.dataset.renderer==='pending')return;
    if(shouldRun())raf=requestAnimationFrame(frame);
    for(const button of buttons){
      button.hidden=false;
      button.textContent=paused||motion.matches?'Resume background motion':'Pause background motion';
      button.disabled=motion.matches;
      button.setAttribute('aria-pressed',String(paused||motion.matches));
    }
    host.dispatchEvent(new CustomEvent('halcan-aero-motion',{detail:{paused:paused||motion.matches||document.hidden}}));
  }
  buttons.forEach(button=>button.addEventListener('click',()=>{paused=!paused;sync();}));
  motion.addEventListener?.('change',()=>{sync();});
  coarse.addEventListener?.('change',()=>{resize();sync();});
  document.addEventListener('visibilitychange',sync);
  window.addEventListener('pagehide',stop);
  window.addEventListener('pageshow',sync);
  function fallback() {
    if (ctx) return;
    ctx = canvas.getContext('2d', {alpha: true});
    if (!ctx) return;
    host.classList.remove('aero-gpu-ready');
    host.dataset.renderer = 'canvas';
    if (window.ResizeObserver) new ResizeObserver(resize).observe(host);
    else window.addEventListener('resize', resize);
    resize();
    sync();
  }
  host.addEventListener('halcan-aero-ready', () => {
    host.dataset.renderer = 'react-bits-aero-shards';
    host.classList.add('aero-gpu-ready');
    sync();
  });
  host.addEventListener('halcan-aero-failed', fallback);
  if (!engine || !navigator.gpu) fallback();
  else engine.addEventListener('error', fallback, {once: true});
})();
