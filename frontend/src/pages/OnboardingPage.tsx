import React, { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useWorkspace } from '../context/WorkspaceContext';
import { OnboardingHeader } from '../components/onboarding/OnboardingHeader';
import { WelcomeVerifyStep } from '../components/onboarding/WelcomeVerifyStep';
import {
  LogoTransitionOverlay,
  type LogoStartRect,
} from '../components/onboarding/LogoTransitionOverlay';
import '../components/onboarding/onboarding.css';

function getCurrentRotationDegrees(el: HTMLElement): number {
  const transform = window.getComputedStyle(el).transform;
  if (!transform || transform === 'none') return -9;
  try {
    const matrix = new DOMMatrixReadOnly(transform);
    return Math.atan2(matrix.b, matrix.a) * (180 / Math.PI);
  } catch {
    return -9;
  }
}

export const OnboardingPage: React.FC = () => {
  const navigate = useNavigate();
  const { humanVerified, completeOnboarding } = useWorkspace();
  const logoRef = useRef<HTMLSpanElement | null>(null);
  const [transitionRect, setTransitionRect] = useState<LogoStartRect | null>(
    null,
  );

  useEffect(() => {
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }, []);

  const handleStartTransition = useCallback(() => {
    if (!humanVerified || transitionRect) return;

    const logoEl = logoRef.current;
    if (!logoEl) {
      completeOnboarding();
      navigate('/');
      return;
    }

    const rect = logoEl.getBoundingClientRect();
    const width = logoEl.offsetWidth || 39;
    const height = logoEl.offsetHeight || 39;
    const left = rect.left + rect.width / 2 - width / 2;
    const top = rect.top + rect.height / 2 - height / 2;
    const angleDeg = getCurrentRotationDegrees(logoEl);

    setTransitionRect({ left, top, width, height, angleDeg });
  }, [completeOnboarding, humanVerified, navigate, transitionRect]);

  const handleTransitionComplete = useCallback(() => {
    completeOnboarding();
    navigate('/');
  }, [completeOnboarding, navigate]);

  return (
    <div className="onboarding-root">
      <OnboardingHeader
        logoRef={logoRef}
        isTransitioning={Boolean(transitionRect)}
      />
      <WelcomeVerifyStep
        onContinue={handleStartTransition}
        isTransitioning={Boolean(transitionRect)}
      />
      {transitionRect && (
        <LogoTransitionOverlay
          startRect={transitionRect}
          onComplete={handleTransitionComplete}
        />
      )}
    </div>
  );
};
