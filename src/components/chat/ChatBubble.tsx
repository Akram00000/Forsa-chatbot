import { cn } from '@/lib/utils';
import { Bot, User } from 'lucide-react';
import ReactMarkdown from 'react-markdown';
import type { BackendChatResponse } from '@/lib/api';
import { ExternalLink } from 'lucide-react';
import { Link } from 'react-router-dom';

interface ChatBubbleProps {
  role: 'user' | 'assistant';
  content: string;
  timestamp?: Date;
  isLoading?: boolean;
  sources?: BackendChatResponse['sources'];
}

export const ChatBubble = ({ role, content, timestamp, isLoading, sources }: ChatBubbleProps) => {
  const isAssistant = role === 'assistant';

  return (
    <div
      className={cn(
        "flex gap-3 animate-slide-up",
        isAssistant ? "flex-row" : "flex-row-reverse"
      )}
    >
      {/* Avatar */}
      <div
        className={cn(
          "flex h-10 w-10 shrink-0 items-center justify-center rounded-full shadow-sm",
          isAssistant
            ? "bg-gradient-to-br from-primary to-primary/80 text-primary-foreground"
            : "bg-gradient-to-br from-accent to-accent/80 text-accent-foreground"
        )}
      >
        {isAssistant ? <Bot className="h-5 w-5" /> : <User className="h-5 w-5" />}
      </div>

      {/* Message */}
      <div
        className={cn(
          "flex max-w-[85%] flex-col gap-1",
          isAssistant ? "items-start" : "items-end"
        )}
      >
        <div
          className={cn(
            "rounded-2xl px-5 py-4 shadow-sm",
            isAssistant
              ? "bg-card border border-border/60 text-card-foreground rounded-tl-md"
              : "bg-primary text-primary-foreground rounded-tr-md"
          )}
        >
          {isLoading ? (
            <div className="flex items-center gap-1.5 py-1">
              <span className="h-2 w-2 animate-bounce rounded-full bg-current opacity-60" style={{ animationDelay: '0ms' }} />
              <span className="h-2 w-2 animate-bounce rounded-full bg-current opacity-60" style={{ animationDelay: '150ms' }} />
              <span className="h-2 w-2 animate-bounce rounded-full bg-current opacity-60" style={{ animationDelay: '300ms' }} />
            </div>
          ) : isAssistant ? (
            <div className="chat-markdown">
              <ReactMarkdown
                components={{
                  // Headings
                  h1: ({ children }) => (
                    <h1 className="text-lg font-bold text-foreground mt-3 mb-2 first:mt-0">{children}</h1>
                  ),
                  h2: ({ children }) => (
                    <h2 className="text-base font-semibold text-foreground mt-3 mb-1.5 first:mt-0">{children}</h2>
                  ),
                  h3: ({ children }) => (
                    <h3 className="text-sm font-semibold text-foreground mt-2 mb-1 first:mt-0">{children}</h3>
                  ),
                  // Paragraphs
                  p: ({ children }) => (
                    <p className="text-sm leading-relaxed text-muted-foreground mb-2 last:mb-0">{children}</p>
                  ),
                  // Lists
                  ul: ({ children }) => (
                    <ul className="space-y-1 my-2 ml-1">{children}</ul>
                  ),
                  ol: ({ children }) => (
                    <ol className="space-y-1 my-2 ml-1 list-decimal list-inside">{children}</ol>
                  ),
                  li: ({ children }) => (
                    <li className="flex items-start gap-2 text-sm leading-relaxed text-muted-foreground">
                      <span className="text-primary mt-0.5 text-xs shrink-0">•</span>
                      <span>{children}</span>
                    </li>
                  ),
                  // Bold and emphasis
                  strong: ({ children }) => (
                    <strong className="font-semibold text-foreground">{children}</strong>
                  ),
                  em: ({ children }) => (
                    <em className="italic">{children}</em>
                  ),
                  // Code
                  code: ({ children }) => (
                    <code className="bg-muted px-1.5 py-0.5 rounded text-xs font-mono">{children}</code>
                  ),
                  // Links
                  a: ({ href, children }) => (
                    <a href={href} className="text-primary underline hover:opacity-80" target="_blank" rel="noopener noreferrer">
                      {children}
                    </a>
                  ),
                  // Blockquote
                  blockquote: ({ children }) => (
                    <blockquote className="border-l-2 border-primary/50 pl-3 my-2 italic text-muted-foreground">
                      {children}
                    </blockquote>
                  ),
                  // Horizontal rule
                  hr: () => (
                    <hr className="my-3 border-border/50" />
                  ),
                }}
              >
                {content}
              </ReactMarkdown>
            </div>
          ) : (
            <p className="text-sm leading-relaxed">{content}</p>
          )}
        </div>
        {isAssistant && sources && sources.length > 0 && (
          <div className="flex flex-wrap gap-2">
            {sources.map((source) => {
              const docHref =
                typeof window !== 'undefined'
                  ? `${window.location.origin}/documents/${source.doc_id}`
                  : `/documents/${source.doc_id}`;
              return (
                <div
                  key={source.chunk_id}
                  className="flex items-center gap-2 rounded-full border border-border/70 bg-card px-3 py-1 shadow-sm"
                >
                  <Link
                    to={docHref}
                    target="_blank"
                    rel="noreferrer"
                    className="flex items-center gap-1 text-xs font-medium text-primary hover:opacity-80"
                  >
                    <span className="text-foreground">{source.doc_name} · p.{source.page}</span>
                    <ExternalLink className="h-3.5 w-3.5" />
                  </Link>
                </div>
              );
            })}
          </div>
        )}
        {timestamp && (
          <span className="text-xs text-muted-foreground/70 px-1 font-medium">
            {timestamp.toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' })}
          </span>
        )}
      </div>
    </div>
  );
};
