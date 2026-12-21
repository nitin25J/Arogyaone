import React from 'react';
import { useWorkspace } from '../../context/WorkspaceContext';

interface WelcomeVerifyStepProps {
  onContinue: () => void;
  isTransitioning?: boolean;
}

export const WelcomeVerifyStep: React.FC<WelcomeVerifyStepProps> = ({
  onContinue,
  isTransitioning = false,
}) => {
  const { humanVerified, setHumanVerified } = useWorkspace();

  const handleToggle = () => {
    if (isTransitioning) return;
    setHumanVerified(!humanVerified);
  };

  const handleContinue = () => {
    if (!humanVerified || isTransitioning) return;
    onContinue();
  };

  return (
    <div id="verify" className="page">
      <main className="verify-grid">
        <section className="verify-copy">
          <div className="eyebrow">A MORE CONSIDERED WAY TO FIND CARE</div>
          <h1>
            Better care
            <br />
            begins with
            <br />
            <em>clarity.</em>
          </h1>
          <p className="lead">
            Arogyaone brings healthcare options and cost information together, so
            you can make your next decision with more confidence.
          </p>
          <div className="benefits">
            <div className="benefit">
              <span className="benefit-icon">▣</span>
              <span>
                <b>Start with your budget</b>
                <small>Set a range that feels comfortable.</small>
              </span>
            </div>
            <div className="benefit">
              <span className="benefit-icon">⌖</span>
              <span>
                <b>Explore around you</b>
                <small>Begin with your district and care needs.</small>
              </span>
            </div>
            <div className="benefit">
              <span className="benefit-icon">♡</span>
              <span>
                <b>Understand your options</b>
                <small>See sources and price limitations clearly.</small>
              </span>
            </div>
          </div>
        </section>

        <section className="verify-visual">
          <div className="orbit-art" aria-hidden="true">
            <img
              src="/images/arogyaone-medical-illustration.png"
              alt=""
              className="orbit-illustration"
            />
          </div>
          <div className="verify-card">
            <div className="card-head">
              <span className="section-icon">♧</span>
              <span>
                <b>One quick check</b>
                <small>Help us keep Arogyaone safe to use.</small>
              </span>
            </div>
            <button
              id="robot"
              type="button"
              className={`robot-check ${humanVerified ? 'checked' : ''}`}
              aria-pressed={humanVerified}
              onClick={handleToggle}
            >
              <span className="fake-checkbox" aria-hidden="true">
                {humanVerified ? '✓' : ''}
              </span>
              <b>I&apos;m not a robot</b>
              <span className="check-tail">
                ↗
                <br />
                Human check
                <br />
                demo
              </span>
            </button>
            <p className="fine">
              Demo interaction only. A real bot-protection service is not
              connected in this prototype.
            </p>
            <button
              id="verifyNext"
              type="button"
              className="primary full"
              disabled={!humanVerified || isTransitioning}
              onClick={handleContinue}
            >
              Continue <span>→</span>
            </button>
            <div className="center-note">
              <span>◉</span> No sign-up or password required
            </div>
          </div>
        </section>
      </main>
    </div>
  );
};
