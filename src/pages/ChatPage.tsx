import { useState, useRef, useEffect } from 'react';
import { AppLayout } from '@/components/layout/AppLayout';
import { ChatBubble } from '@/components/chat/ChatBubble';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { api, ChatMessage, PdfExcerpt } from '@/lib/api';
import { Send, FileText, ExternalLink, Plus } from 'lucide-react';
import { Link } from 'react-router-dom';
import { Badge } from '@/components/ui/badge';

const ChatPage = () => {
  const [sessionId, setSessionId] = useState<string>(sessionStorage.getItem('sof_session_id') || crypto.randomUUID());
  const sessionIdRef = useRef<string>(sessionId);

  const defaultGreeting: ChatMessage = {
    id: 'greeting',
    role: 'assistant',
    content:
      "Bonjour! Je suis votre assistant SMART OFFER FINDER. Comment puis-je vous aider à trouver l'offre ou la convention adaptée à vos besoins?",
    timestamp: new Date(),
  };

  const loadHistory = (sid: string) => {
    const stored = localStorage.getItem(`chat_history_${sid}`);
    if (stored) {
      try {
        const parsed = JSON.parse(stored);
        return parsed.map((m: any) => ({ ...m, timestamp: new Date(m.timestamp) })) as ChatMessage[];
      } catch {
        return [defaultGreeting];
      }
    }
    return [defaultGreeting];
  };

  const [messages, setMessages] = useState<ChatMessage[]>(() => loadHistory(sessionId));
  const [inputValue, setInputValue] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [excerpts, setExcerpts] = useState<PdfExcerpt[]>([]);
  const [offers, setOffers] = useState<
    { title: string; doc_id: string; doc_name: string; page: number; reason: string }[]
  >([]);
  const [steps, setSteps] = useState<string[]>([]);
  const [sessionList, setSessionList] = useState<{ id: string; label: string; preview: string }[]>([]);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    refreshSessionList();
  }, []);

  useEffect(() => {
    sessionIdRef.current = sessionId;
    sessionStorage.setItem('sof_session_id', sessionId);
    setMessages(loadHistory(sessionId));
    setExcerpts([]);
    setOffers([]);
    setSteps([]);
    refreshSessionList();
  }, [sessionId]);

  const refreshSessionList = () => {
    const sessions: { id: string; label: string; preview: string }[] = [];
    for (let i = 0; i < localStorage.length; i++) {
      const key = localStorage.key(i);
      if (key && key.startsWith('chat_history_')) {
        const sid = key.replace('chat_history_', '');
        try {
          const parsed = JSON.parse(localStorage.getItem(key) || '[]');
          const firstUser = parsed.find((m: any) => m.role === 'user');
          const label = firstUser?.content?.slice(0, 50) || `Session ${sid.slice(0, 4)}`;
          const preview = parsed.find((m: any) => m.role === 'assistant')?.content?.slice(0, 60) || '';
          sessions.push({ id: sid, label, preview });
        } catch {
          sessions.push({ id: sid, label: `Session ${sid.slice(0, 4)}`, preview: '' });
        }
      }
    }
    setSessionList(sessions);
  };

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
    // persist history
    const sid = sessionIdRef.current;
    localStorage.setItem(`chat_history_${sid}`, JSON.stringify(messages));
    refreshSessionList();
  }, [messages]);

  const startNewSession = () => {
    const newId = crypto.randomUUID();
    setSessionId(newId);
    setMessages([defaultGreeting]);
  };

  const handleSessionSelect = (sid: string) => {
    if (!sid) return;
    setSessionId(sid);
  };

  const deleteSession = (sid: string) => {
    localStorage.removeItem(`chat_history_${sid}`);
    if (sid === sessionId) {
      startNewSession();
    } else {
      refreshSessionList();
    }
  };

  const deleteAllSessions = () => {
    Object.keys(localStorage)
      .filter((k) => k.startsWith('chat_history_'))
      .forEach((k) => localStorage.removeItem(k));
    startNewSession();
    refreshSessionList();
  };

  const handleSend = async () => {
    if (!inputValue.trim() || isLoading) return;

    const userMessage: ChatMessage = {
      id: Date.now().toString(),
      role: 'user',
      content: inputValue,
      timestamp: new Date(),
    };

    setMessages(prev => [...prev, userMessage]);
    const query = inputValue;
    setInputValue('');
    setIsLoading(true);

    try {
      const response = await api.chat(query, 8, sessionIdRef.current);

      const assistantMessage: ChatMessage = {
        id: (Date.now() + 1).toString(),
        role: 'assistant',
        content: response.answer,
        timestamp: new Date(),
        sources: response.sources,
        documentRefs: response.sources.map(s => s.doc_id),
      };

      setMessages(prev => [...prev, assistantMessage]);
      setOffers(response.offers || []);
      setSteps(response.steps || []);

      // Update excerpts from sources
      if (response.sources.length > 0) {
        // Fetch document details to get chunk text
        const uniqueDocIds = [...new Set(response.sources.map(s => s.doc_id))];
        const docDetails = await Promise.all(uniqueDocIds.slice(0, 3).map(id => api.getDocumentDetail(id)));

        // Create excerpts from sources with actual chunk text
        const newExcerpts: PdfExcerpt[] = response.sources.map((source, idx) => {
          // Find the chunk text from document details
          const docDetail = docDetails.find(d => d?.metadata.doc_id === source.doc_id);
          const chunk = docDetail?.chunks.find(c => c.chunk_id === source.chunk_id);

          return {
            id: source.chunk_id,
            documentId: source.doc_id,
            page: source.page,
            content: chunk?.text || `Extrait de ${source.doc_name} - Page ${source.page}`,
            highlight: idx === 0, // Highlight first result
            score: source.score || undefined,
          };
        });
        setExcerpts(newExcerpts);
      }
    } catch (error) {
      console.error('Error sending message:', error);
      const errorMessage: ChatMessage = {
        id: (Date.now() + 1).toString(),
        role: 'assistant',
        content: 'Désolé, une erreur est survenue. Veuillez réessayer.',
        timestamp: new Date(),
      };
      setMessages(prev => [...prev, errorMessage]);
    } finally {
      setIsLoading(false);
    }
  };


  return (
    <AppLayout>
      <div className="flex h-screen">
        {/* Sessions rail */}
        <div className="w-72 border-r border-border bg-card/80 backdrop-blur-sm flex flex-col">
          <div className="p-4 border-b border-border flex items-center justify-between">
            <div>
              <h2 className="text-sm font-semibold text-foreground">Discussions</h2>
              <p className="text-xs text-muted-foreground">Historique local</p>
            </div>
            <div className="flex gap-2">
              <Button
                variant="outline"
                size="icon"
                onClick={startNewSession}
                title="Nouvelle discussion"
                className="rounded-full"
              >
                <Plus className="h-4 w-4" />
              </Button>
              <Button variant="ghost" size="sm" onClick={deleteAllSessions}>
                Tout effacer
              </Button>
            </div>
          </div>
          <div className="flex-1 overflow-y-auto p-3 space-y-2">
            {sessionList.length === 0 && (
              <div className="text-xs text-muted-foreground">Aucune discussion enregistrée.</div>
            )}
            {sessionList.map((s) => (
              <div
                key={s.id}
                className={`w-full rounded-lg border px-3 py-2 transition-all ${
                  s.id === sessionId
                    ? "border-primary bg-primary/10 text-foreground"
                    : "border-border bg-background hover:border-primary/30"
                }`}
              >
                <div className="flex items-center justify-between">
                  <button
                    onClick={() => handleSessionSelect(s.id)}
                    className="text-left flex-1 min-w-0"
                  >
                    <div className="text-sm font-medium truncate">{s.label || "Session"}</div>
                    {s.preview && (
                      <div className="text-xs text-muted-foreground line-clamp-2 break-words">
                        {s.preview}
                      </div>
                    )}
                  </button>
                  <Button
                    variant="ghost"
                    size="icon"
                    className="h-8 w-8"
                    onClick={() => deleteSession(s.id)}
                    title="Supprimer"
                  >
                    ×
                  </Button>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Chat Section */}
        <div className="flex-1 flex flex-col border-r border-border">
          {/* Header */}
          <div className="flex items-center gap-3 border-b border-border px-6 py-4 bg-card">
            <div>
              <h1 className="font-semibold text-foreground">Assistant SMART OFFER FINDER</h1>
              <p className="text-sm text-muted-foreground">Posez vos questions sur les offres et conventions</p>
            </div>
            <div className="ml-auto">
              <span className="text-xs text-muted-foreground">Session: {sessionId.slice(0, 8)}</span>
            </div>
          </div>

          {/* Messages */}
          <div className="flex-1 overflow-y-auto p-6 space-y-6 chat-container">
            {messages.map((message) => (
              <ChatBubble
                key={message.id}
                role={message.role}
                content={message.content}
                timestamp={message.timestamp}
                sources={message.sources}
              />
            ))}
            {isLoading && (
              <ChatBubble
                role="assistant"
                content=""
                isLoading
              />
            )}
            <div ref={messagesEndRef} />
          </div>

          {/* Input */}
          <div className="border-t border-border p-4 bg-card">
            <div className="flex gap-3">
              <Input
                placeholder="Posez une question sur une offre..."
                value={inputValue}
                onChange={(e) => setInputValue(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && handleSend()}
                className="flex-1"
              />
              <Button onClick={handleSend} disabled={isLoading || !inputValue.trim()}>
                <Send className="h-4 w-4" />
              </Button>
            </div>
            <p className="text-xs text-muted-foreground mt-2">
              Exemples : "Quelle offre pour une PME ?" · "Tarifs fibre entreprise" · "Convention administration"
            </p>
          </div>
        </div>

        {/* Side Panels */}
        <div className="w-96 flex flex-col bg-background">
          {/* Recommended Offers Panel */}
          <div className="flex-1 border-b border-border overflow-hidden flex flex-col">
            <div className="px-4 py-3 border-b border-border bg-card">
              <h2 className="font-semibold text-foreground">Offres recommandées</h2>
              <p className="text-xs text-muted-foreground">Basées sur le contexte et vos besoins</p>
            </div>
            <div className="flex-1 overflow-y-auto p-4 space-y-3">
              {offers.length > 0 ? (
                offers.map((offer, idx) => (
                  <Link
                    key={offer.doc_id + idx}
                    to={/documents/}
                    className="block p-4 rounded-xl border border-border bg-card hover:shadow-md hover:border-primary/30 transition-all"
                  >
                    <div className="flex items-start gap-3">
                      <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-primary/10">
                        <FileText className="h-4 w-4 text-primary" />
                      </div>
                      <div className="flex-1 min-w-0">
                        <h3 className="text-sm font-medium text-foreground line-clamp-2">
                          {offer.title}
                        </h3>
                        <div className="flex items-center gap-2 mt-1">
                          <Badge variant="secondary" className="text-xs">
                            Offre
                          </Badge>
                          <Badge variant="outline" className="text-xs">
                            Page {offer.page}
                          </Badge>
                        </div>
                        <p className="text-xs text-muted-foreground mt-2 line-clamp-3">
                          {offer.reason}
                        </p>
                      </div>
                    </div>
                  </Link>
                ))
              ) : (
                <p className="text-sm text-muted-foreground text-center mt-6">
                  Aucune offre recommandée pour l'instant.
                </p>
              )}
            </div>
          </div>

          {/* Steps Panel */}
          <div className="border-t border-border bg-card p-4">
            <h3 className="font-semibold text-foreground mb-2">Étapes / guide</h3>
            {steps.length > 0 ? (
              <ul className="space-y-2 text-sm text-foreground">
                {steps.map((step, idx) => (
                  <li key={idx} className="flex gap-2">
                    <span className="text-primary font-semibold">{idx + 1}.</span>
                    <span>{step}</span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-sm text-muted-foreground">
                Les étapes apparaîtront ici lorsque l'assistant proposera un guide.
              </p>
            )}
          </div>
        </div>
      </div>
    </AppLayout>
  );
};

export default ChatPage;
