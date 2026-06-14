import { ClarityAIAvatar, type ClarityAIState } from './ClarityAIAvatar';
import type { ClarityAIPageContext } from '../../contexts/ClarityAIContext';

interface ClarityAIWelcomeProps {
  state?: ClarityAIState;
  greeting?: string;
  context?: ClarityAIPageContext;
}

export function ClarityAIWelcome({
  state = 'idle',
  greeting,
  context,
}: ClarityAIWelcomeProps) {
  const title =
    context?.pageType === 'document' && context.documentName
      ? `Hey, what would you like to do with your ${context.documentType?.replace(/_/g, ' ') || 'document'}?`
      : 'Ask Clarity AI';

  const subtitle =
    greeting ||
    (context?.pageType === 'document' && context.documentName
      ? context.documentName
      : "Your vault AI knows every document you've uploaded");

  return (
    <div className="flex flex-col items-center text-center pt-8 pb-4">
      {/* Large gold gradient avatar with decorative ring */}
      <div className="relative mb-5">
        <div
          className="w-24 h-24 rounded-full flex items-center justify-center"
          style={{
            background: 'radial-gradient(circle, #FFDEA3 0%, #C8A96F 100%)',
            boxShadow: '0 8px 32px rgba(200,169,111,0.3)',
          }}
        >
          <ClarityAIAvatar size="lg" state={state} />
        </div>
        {/* Decorative pulse ring */}
        <div
          className="absolute -inset-2 rounded-full animate-pulse"
          style={{ border: '1px solid rgba(200,169,111,0.2)' }}
        />
      </div>

      <h2
        className="text-xl font-bold mb-2 max-w-[320px]"
        style={{ fontFamily: "'Playfair Display', serif", color: '#1C1917' }}
      >
        {title}
      </h2>

      <p className="text-sm max-w-[280px] leading-relaxed" style={{ color: '#78716C' }}>
        {subtitle}
      </p>
    </div>
  );
}
