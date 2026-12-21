import React from 'react';
import { Link } from 'react-router-dom';

interface OnboardingHeaderProps {
  logoRef?: React.RefObject<HTMLSpanElement | null>;
  isTransitioning?: boolean;
  showBack?: boolean;
  onBack?: () => void;
}

export const OnboardingHeader: React.FC<OnboardingHeaderProps> = ({
  logoRef,
  isTransitioning = false,
  showBack = false,
  onBack,
}) => {
  return (
    <header className="top">
      <Link className="brand" to="/welcome" aria-label="Arogyaone">
        <span
          ref={logoRef}
          className={`mark ${isTransitioning ? 'mark-hidden' : ''}`}
        >
          <i />
          <i />
          <i />
          <i />
        </span>
        <span className="brand-word">
          arogya<span>one</span>
        </span>
      </Link>
      <div className="top-right">
        {showBack && (
          <button type="button" className="top-back" onClick={onBack}>
            ← Back
          </button>
        )}
        <span className="privacy">
          <span className="shield">♧</span> Private by design
        </span>
      </div>
    </header>
  );
};
