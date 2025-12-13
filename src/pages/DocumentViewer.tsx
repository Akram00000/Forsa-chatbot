import { useEffect, useState } from "react";
import { useParams, Link } from "react-router-dom";
import { AppLayout } from "@/components/layout/AppLayout";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { api, Document, BackendDocumentDetail, backendToFrontendDoc } from "@/lib/api";
import { ArrowLeft, Download, FileText, Calendar, Tag, Users } from "lucide-react";

const DocumentViewer = () => {
  const { id } = useParams<{ id: string }>();
  const [document, setDocument] = useState<Document | null>(null);
  const [detail, setDetail] = useState<BackendDocumentDetail | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  const isPdf = detail?.metadata.filename?.toLowerCase().endsWith('.pdf') ?? document?.pdfUrl.toLowerCase().includes('.pdf') ?? false;
  const viewerUrl = isPdf ? `${document?.pdfUrl}#toolbar=1&navpanes=0&scrollbar=1` : '';

  useEffect(() => {
    if (id) {
      (async () => {
        setIsLoading(true);
        try {
          const docDetail = await api.getDocumentDetail(id);
          if (docDetail) {
            setDetail(docDetail);
            setDocument(backendToFrontendDoc(docDetail.metadata));
          } else {
            setDocument(null);
          }
        } catch (err) {
          console.error("Error loading document", err);
          setDocument(null);
        } finally {
          setIsLoading(false);
        }
      })();
    }
  }, [id]);

  const excerpts =
    detail?.chunks
      .slice(0, 12)
      .map((chunk, idx) => ({
        id: chunk.chunk_id,
        page: chunk.page,
        text: chunk.text,
        highlight: idx === 0,
      })) || [];

  if (isLoading) {
    return (
      <AppLayout>
        <div className="flex h-screen items-center justify-center">
          <div className="text-center">
            <div className="h-12 w-12 animate-spin rounded-full border-4 border-primary border-t-transparent mx-auto mb-4" />
            <p className="text-muted-foreground">Chargement du document...</p>
          </div>
        </div>
      </AppLayout>
    );
  }

  if (!document) {
    return (
      <AppLayout>
        <div className="flex h-screen items-center justify-center">
          <div className="text-center">
            <FileText className="h-16 w-16 text-muted-foreground mx-auto mb-4" />
            <h2 className="text-xl font-semibold text-foreground mb-2">Document non trouvé</h2>
            <p className="text-muted-foreground mb-4">Le document demandé n'existe pas ou a été supprimé.</p>
            <Button asChild>
              <Link to="/documents">Retour à la recherche</Link>
            </Button>
          </div>
        </div>
      </AppLayout>
    );
  }

  return (
    <AppLayout>
      <div className="flex h-screen flex-col">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-border px-6 py-4 bg-card">
          <div className="flex items-center gap-4">
            <Button asChild variant="ghost" size="icon">
              <Link to="/documents">
                <ArrowLeft className="h-5 w-5" />
              </Link>
            </Button>
            <div>
              <h1 className="font-semibold text-foreground">{document.title}</h1>
              <div className="flex items-center gap-2 mt-1">
                <Badge variant="secondary">{document.type}</Badge>
                <span className="text-sm text-muted-foreground">{document.pages} pages</span>
                {document.sector && <Badge variant="outline">{document.sector}</Badge>}
                {document.partner && <Badge variant="outline">{document.partner}</Badge>}
              </div>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <Button asChild variant="outline" size="sm">
              <a href={document.pdfUrl} download>
                <Download className="h-4 w-4 mr-2" />
                Télécharger
              </a>
            </Button>
            <Button asChild variant="outline" size="sm">
              <a href={document.pdfUrl} target="_blank" rel="noreferrer">
                Ouvrir dans un onglet
              </a>
            </Button>
          </div>
        </div>

        {/* Main Content: show excerpts full-width when preview isn't working */}
        <div className="flex-1 overflow-y-auto bg-background p-6">
          <div className="flex items-center justify-between mb-4">
            <h3 className="font-semibold text-foreground">Extraits du document</h3>
            <div className="flex gap-2">
              <Button asChild variant="outline" size="sm">
                <a href={document.pdfUrl} target="_blank" rel="noreferrer">
                  Ouvrir dans un onglet
                </a>
              </Button>
              <Button asChild variant="default" size="sm">
                <a href={document.pdfUrl} download>
                  Télécharger
                </a>
              </Button>
            </div>
          </div>
          {excerpts.length > 0 ? (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {excerpts.map((excerpt) => (
                <div
                  key={excerpt.id}
                  className="rounded-lg border border-border p-4 bg-card/80 shadow-sm"
                >
                  <p className="text-xs text-muted-foreground mb-2">Page {excerpt.page}</p>
                  <p className="text-sm text-foreground whitespace-pre-line">{excerpt.text.slice(0, 900)}{excerpt.text.length > 900 ? '...' : ''}</p>
                </div>
              ))}
            </div>
          ) : (
            <div className="rounded-lg border border-dashed border-border p-8 text-center text-muted-foreground">
              Aucun extrait disponible.
            </div>
          )}
        </div>
      </div>
    </AppLayout>
  );
};

export default DocumentViewer;
