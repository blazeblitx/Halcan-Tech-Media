// React Bits PixelCard source supplied by the user. React enhances only the
// decorative layer; Django renders the complete catalogue and links.
import React from 'react';
import { createRoot } from 'react-dom/client';
import PixelCard from './PixelCard';
import './plans.css';

document.querySelectorAll('[data-plan-pixel]').forEach((node, index) => {
  if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  createRoot(node).render(<PixelCard
    colors={['#72a6ff', '#b9d5ff', '#426dba']} glowColor="#3778ff"
    origin="pointer" gap={7} pixelSize={2} speed={28} revealDuration={450}
    spotlight={0.4} glow={0.3} opacity={0.36} fade={0.7}
    trigger="hover" radius={22} intro={false} noFocus clickPulse
  />);
});
