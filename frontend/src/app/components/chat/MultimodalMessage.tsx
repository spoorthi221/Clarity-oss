import { MultimodalMessage as MultimodalMessageType } from "../../../lib/multimodal-types";
import { MediaPreview } from "./MediaPreview";
import { renderWithWidgets, type RenderWidgetOptions } from "./ChatWidgets";

interface MultimodalMessageProps {
  message: MultimodalMessageType;
  /** Options passed through to widget cards (e.g. onDocumentClick) */
  widgetOptions?: RenderWidgetOptions;
}

export function MultimodalMessage({ message, widgetOptions }: MultimodalMessageProps) {
  const isUser = message.type === "user";

  return (
    <div className={`flex ${isUser ? "justify-end" : "justify-start"}`}>
      {isUser ? (
        /* ── User Message: cream bubble, matching ClarityAIChat style ── */
        <div
          className="rounded-3xl rounded-tr-none px-5 py-4 shadow-sm max-w-[80%]"
          style={{ backgroundColor: '#F5F0E8', color: '#4D463A' }}
        >
          <p className="text-[14px] font-medium leading-relaxed whitespace-pre-wrap">
            {message.content}
          </p>

          {/* Media Attachments (user) */}
          {message.attachments && message.attachments.length > 0 && (
            <div className="space-y-2 mt-3">
              {message.attachments.map((attachment) => (
                <div key={attachment.id} className="max-w-xs">
                  <MediaPreview attachment={attachment} />
                </div>
              ))}
            </div>
          )}

          {/* Upload Status */}
          {message.isUploading && (
            <div className="mt-2 flex items-center gap-2 text-xs" style={{ color: 'rgba(77,70,58,0.7)' }}>
              <div className="w-3 h-3 rounded-full animate-spin" style={{ border: '2px solid rgba(200,169,111,0.6)', borderTopColor: 'transparent' }} />
              <span>Uploading... {message.uploadProgress}%</span>
            </div>
          )}
        </div>
      ) : (
        /* ── AI Message: white card with subtle gold border, matching ClarityAIChat ── */
        <div
          className="rounded-3xl rounded-tl-none overflow-hidden max-w-[80%] border"
          style={{
            backgroundColor: '#FFFFFF',
            borderColor: 'rgba(200,169,111,0.2)',
          }}
        >
          {/* Content */}
          <div className="px-5 py-4">
            <div
              className="text-sm leading-relaxed prose prose-sm max-w-none prose-p:my-1.5 prose-headings:my-2 prose-headings:text-foreground prose-ul:my-1 prose-li:my-0.5 prose-table:my-2 prose-a:text-primary"
              style={{ color: '#3D3830' }}
            >
              {message.content === "" && message.isUploading ? (
                <span className="italic text-sm" style={{ color: '#4D463A' }}>Processing media...</span>
              ) : message.content === "" ? (
                <div className="flex items-center gap-3">
                  <span
                    className="text-[12px] font-medium italic"
                    style={{ color: '#4D463A' }}
                  >
                    AI is typing
                  </span>
                  <div className="flex gap-1">
                    <div className="w-1.5 h-1.5 rounded-full animate-pulse" style={{ backgroundColor: '#C8A96E' }} />
                    <div className="w-1.5 h-1.5 rounded-full animate-pulse" style={{ backgroundColor: '#C8A96E', animationDelay: '75ms' }} />
                    <div className="w-1.5 h-1.5 rounded-full animate-pulse" style={{ backgroundColor: '#C8A96E', animationDelay: '150ms' }} />
                  </div>
                </div>
              ) : (
                renderWithWidgets(message.content, widgetOptions)
              )}
            </div>
          </div>

          {/* Media Attachments (AI) */}
          {message.attachments && message.attachments.length > 0 && (
            <div className="px-5 pb-4 space-y-2">
              {message.attachments.map((attachment) => (
                <div key={attachment.id} className="max-w-xs">
                  <MediaPreview attachment={attachment} />
                </div>
              ))}
            </div>
          )}

          {/* Error State */}
          {message.error && (
            <div
              className="mx-5 mb-4 text-xs rounded-xl p-3"
              style={{ color: '#ba1a1a', backgroundColor: 'rgba(186,26,26,0.06)', border: '1px solid rgba(186,26,26,0.12)' }}
            >
              {message.error}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
