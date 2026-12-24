// Exact supplied React Bits AeroShards renderer, with Halcan-specific configuration.
import React, { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import AeroShards from './AeroShards';

const host = document.getElementById('aero-background');
const mount = host?.querySelector('.aero-webgpu');
const small = matchMedia('(pointer: coarse), (max-width: 760px)');
const reduced = matchMedia('(prefers-reduced-motion: reduce)');


function Background() {
  const [systemPaused, setSystemPaused] = useState(reduced.matches || document.hidden);
  const [mobile, setMobile] = useState(small.matches);
  const [failed, setFailed] = useState(false);
  const full = host.dataset.intensity === 'full';

  useEffect(() => {
    const sync = event => setSystemPaused(event.detail.paused);
    const resize = () => setMobile(small.matches);
    host.addEventListener('halcan-aero-motion', sync);
    small.addEventListener('change', resize);
    return () => {
      host.removeEventListener('halcan-aero-motion', sync);
      small.removeEventListener('change', resize);
    };
  }, []);

  if (failed) return null;
  return <AeroShards
    shardColor="#194baf" accentColor="#79baff" placement="full"
    material="glass" count={mobile ? (full ? 300 : 150) : (full ? 1300 : 450)}
    depthOfField={0.75} glow={0.35} markers={full ? 'plus' : 'none'}
    speed={0.85} vignette={0.3} intro={false}
    dpr={mobile ? 0.8 : 1.4} paused={systemPaused}
    mouseInteraction={full && !mobile && !systemPaused}
    pulseOnClick={false} holdToGather={false}
    onReady={() => host.dispatchEvent(new Event('halcan-aero-ready'))}
    onError={error => {
      console.warn('Aero Shards WebGPU unavailable', error);
      host.dispatchEvent(new Event('halcan-aero-failed'));
      setFailed(true);
    }}
  />;
}
if (mount && navigator.gpu) {
  mount.hidden = false;
  createRoot(mount).render(<Background />);
} else if (host) {
  host.dispatchEvent(new Event('halcan-aero-failed'));
}
