import { YuthiAvatar, type YuthiState } from './YuthiAvatar';

interface YuthiWelcomeProps {
  state?: YuthiState;
  message?: string;
  subtitle?: string;
}

export function YuthiWelcome({
  state = 'idle',
  message = "I know every document in your vault. Ask me anything about your finances.",
  subtitle = 'Try a quick question below to get started.',
}: YuthiWelcomeProps) {
  return (
    <div className="flex flex-col items-center text-center pt-10 pb-6 animate-in fade-in slide-in-from-bottom-4 duration-500">
      <div className="animate-in zoom-in duration-300 delay-100">
        <YuthiAvatar size="lg" state={state} />
      </div>

      <h2
        className="text-2xl font-bold text-foreground mt-5 animate-in fade-in slide-in-from-bottom-2 duration-400 delay-200"
        style={{ fontFamily: 'var(--font-display)' }}
      >
        Ask Yuthi
      </h2>

      <p className="text-sm text-muted-foreground mt-2 max-w-[280px] leading-relaxed animate-in fade-in slide-in-from-bottom-2 duration-400 delay-300">
        {message}
      </p>

      <p className="text-xs text-muted-foreground/60 mt-1.5 animate-in fade-in duration-400 delay-500">
        {subtitle}
      </p>
    </div>
  );
}
