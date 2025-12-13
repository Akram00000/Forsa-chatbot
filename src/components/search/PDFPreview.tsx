import { Document } from '@/lib/api';
import { FileText, Download, Maximize2, BookOpen } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Link } from 'react-router-dom';

interface PDFPreviewProps {
  document: Document;
}

export const PDFPreview = ({ document }: PDFPreviewProps) => {
  return (
    <div className="rounded-xl border border-border bg-card overflow-hidden">
      {/* Header */}
      <div className="flex items-center justify-between border-b border-border px-4 py-3 bg-muted/30">
        <div className="flex items-center gap-2">
          <FileText className="h-4 w-4 text-primary" />
          <span className="text-sm font-medium truncate max-w-[200px]">
            {document.title}
          </span>
        </div>
        <div className="flex items-center gap-1">
          <Button asChild variant="ghost" size="icon" className="h-8 w-8">
            <a href={document.pdfUrl} download>
              <Download className="h-4 w-4" />
            </a>
          </Button>
          <Button asChild variant="ghost" size="icon" className="h-8 w-8">
            <Link to={`/documents/${document.id}`}>
              <Maximize2 className="h-4 w-4" />
            </Link>
          </Button>
        </div>
      </div>

      {/* Preview Area */}
      <div className="aspect-[3/4] bg-muted/50 flex flex-col items-center justify-center p-8">
        <div className="w-full max-w-xs">
          {/* Mock PDF Preview */}
          <div className="bg-card rounded-lg shadow-lg p-6 border border-border">
            <div className="flex items-center gap-2 mb-4">
              <div className="h-8 w-8 rounded bg-primary/20 flex items-center justify-center">
                <BookOpen className="h-4 w-4 text-primary" />
              </div>
              <div className="flex-1">
                <div className="h-2 w-24 bg-muted rounded" />
                <div className="h-1.5 w-16 bg-muted rounded mt-1.5" />
              </div>
            </div>
            <div className="space-y-2">
              <div className="h-1.5 w-full bg-muted rounded" />
              <div className="h-1.5 w-5/6 bg-muted rounded" />
              <div className="h-1.5 w-4/6 bg-muted rounded" />
              <div className="h-1.5 w-full bg-muted rounded" />
              <div className="h-1.5 w-3/4 bg-muted rounded" />
            </div>
            <div className="mt-4 pt-4 border-t border-border">
              <div className="h-1.5 w-full bg-muted rounded" />
              <div className="h-1.5 w-5/6 bg-muted rounded mt-2" />
            </div>
          </div>
        </div>
      </div>

      {/* Footer */}
      <div className="border-t border-border px-4 py-3 bg-muted/30">
        <div className="flex items-center justify-between text-xs text-muted-foreground">
          <span>Page 1 / {document.pages}</span>
          <Button asChild variant="default" size="sm">
            <Link to={`/documents/${document.id}`}>
              Ouvrir le document
            </Link>
          </Button>
        </div>
      </div>
    </div>
  );
};
