import React, { useEffect, useRef } from 'react';

export interface LogoStartRect {
  left: number;
  top: number;
  width: number;
  height: number;
  angleDeg: number;
}

interface LogoTransitionOverlayProps {
  startRect: LogoStartRect;
  onComplete: () => void;
}

export const LogoTransitionOverlay: React.FC<LogoTransitionOverlayProps> = ({
  startRect,
  onComplete,
}) => {
  const backdropRef = useRef<HTMLDivElement | null>(null);
  const logoRef = useRef<HTMLSpanElement | null>(null);
  const completedRef = useRef(false);

  useEffect(() => {
    const timers: number[] = [];
    const animations: Animation[] = [];

    const finishOnce = () => {
      if (completedRef.current) return;
      completedRef.current = true;
      onComplete();
    };

    const prefersReducedMotion = window.matchMedia(
      '(prefers-reduced-motion: reduce)',
    ).matches;

    const backdropEl = backdropRef.current;
    const logoEl = logoRef.current;

    if (!backdropEl || !logoEl) {
      finishOnce();
      return;
    }

    if (prefersReducedMotion) {
      const fadeIn = backdropEl.animate([{ opacity: 0 }, { opacity: 1 }], {
        duration: 180,
        easing: 'ease-out',
        fill: 'forwards',
      });
      animations.push(fadeIn);

      const t = window.setTimeout(() => {
        finishOnce();
      }, 280); // 180ms fade + 100ms white hold
      timers.push(t);

      return () => {
        timers.forEach((id) => window.clearTimeout(id));
        animations.forEach((anim) => anim.cancel());
      };
    }

    // Compute exact delta from header logo rect to viewport center
    const centerLeft = window.innerWidth / 2 - startRect.width / 2;
    const centerTop = window.innerHeight / 2 - startRect.height / 2;
    const dx = centerLeft - startRect.left;
    const dy = centerTop - startRect.top;
    const targetScale = window.innerWidth <= 680 ? 3.1 : 3.6;

    // 1. Smoothly fade backdrop to clean white while logo travels
    const backdropFade = backdropEl.animate(
      [{ opacity: 0 }, { opacity: 1 }],
      {
        duration: 560,
        easing: 'cubic-bezier(0.22, 1, 0.36, 1)',
        fill: 'forwards',
      },
    );
    animations.push(backdropFade);

    // 2. Travel to center + enlarge + complete 360-deg rotation
    const travelAnim = logoEl.animate(
      [
        {
          transform: `translate3d(0px, 0px, 0) scale(1) rotate(${startRect.angleDeg}deg)`,
          opacity: 1,
        },
        {
          transform: `translate3d(${dx}px, ${dy}px, 0) scale(${targetScale}) rotate(${startRect.angleDeg + 360}deg)`,
          opacity: 1,
        },
      ],
      {
        duration: 760,
        easing: 'cubic-bezier(0.22, 1, 0.36, 1)',
        fill: 'forwards',
      },
    );
    animations.push(travelAnim);

    // 3. Central logo settle moment (~220ms), then fade logo to pure white (140ms),
    //    then hold pure white screen for 100ms before opening dashboard
    const settleTimer = window.setTimeout(() => {
      const logoFadeOut = logoEl.animate(
        [
          {
            transform: `translate3d(${dx}px, ${dy}px, 0) scale(${targetScale}) rotate(${startRect.angleDeg + 360}deg)`,
            opacity: 1,
          },
          {
            transform: `translate3d(${dx}px, ${dy}px, 0) scale(${targetScale * 1.03}) rotate(${startRect.angleDeg + 360}deg)`,
            opacity: 0,
          },
        ],
        {
          duration: 140,
          easing: 'ease-out',
          fill: 'forwards',
        },
      );
      animations.push(logoFadeOut);

      const whiteHoldTimer = window.setTimeout(() => {
        finishOnce();
      }, 140 + 100); // 140ms fade-out + 100ms pure white bridge
      timers.push(whiteHoldTimer);
    }, 760 + 220);
    timers.push(settleTimer);

    return () => {
      timers.forEach((id) => window.clearTimeout(id));
      animations.forEach((anim) => anim.cancel());
    };
  }, [onComplete, startRect]);

  return (
    <div
      className="logo-transition-overlay"
      role="presentation"
      aria-hidden="true"
    >
      <div ref={backdropRef} className="logo-transition-backdrop" />
      <span
        ref={logoRef}
        className="mark logo-transition-mark"
        style={{
          left: `${startRect.left}px`,
          top: `${startRect.top}px`,
          width: `${startRect.width}px`,
          height: `${startRect.height}px`,
          transform: `rotate(${startRect.angleDeg}deg)`,
        }}
      >
        <i />
        <i />
        <i />
        <i />
      </span>
    </div>
  );
};
