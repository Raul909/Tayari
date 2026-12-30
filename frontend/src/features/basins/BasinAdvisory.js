import Icon from '@/components/Icon';
import AdvisoryText, { LanguageFallbackNote } from '@/features/advice/AdvisoryText';
import AdvisoryChat from './AdvisoryChat';

/** What to do about a basin's flood risk, with questions about it below. */
export default function BasinAdvisory({ advisory, basinId, role, language }) {
  return (
    <div className={`advisory-card advisory-card--${advisory.risk_level.toLowerCase()}`}>
      <LanguageFallbackNote written={advisory.language} requested={language} />
      <AdvisoryText advisory={advisory} />
      {advisory.ai_generated && (
        <div className="advisory-ai-note">
          <Icon name="info" size={16} />
          <span>
            Written by AI, which can make mistakes. Check critical details with official sources
            before acting.
          </span>
        </div>
      )}
      {/* A new advisory starts a new conversation. */}
      <AdvisoryChat
        key={`${basinId} ${advisory.generated_at} ${role} ${language}`}
        basinId={basinId}
        role={role}
        language={language}
      />
    </div>
  );
}
