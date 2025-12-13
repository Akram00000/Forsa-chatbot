import { cn } from '@/lib/utils';
import { Document } from '@/lib/api';
import { FileText, Calendar, Tag, ExternalLink } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Link } from 'react-router-dom';

interface SearchCardProps {
  document: Document;
  onSelect?: () => void;
  isSelected?: boolean;
  highlightSnippet?: string;
}

export const SearchCard = ({ document, onSelect, isSelected, highlightSnippet }: SearchCardProps) => {
  const typeColors: Record<string, string> = {
    'Offre': 'bg-primary/10 text-primary border-primary/20',
    'Convention': 'bg-accent/10 text-accent border-accent/20',
    'Catalogue': 'bg-emerald-500/10 text-emerald-600 border-emerald-500/20',
    'Guide': 'bg-violet-500/10 text-violet-600 border-violet-500/20',
    'NGBSS': 'bg-orange-500/10 text-orange-600 border-orange-500/20',
  };

  const validityColors: Record<string, string> = {
    'Active': 'bg-emerald-500/10 text-emerald-600',
    'Expired': 'bg-destructive/10 text-destructive',
  };

  return (
    <div
      className={cn(
        "group cursor-pointer rounded-xl border bg-card p-5 transition-all duration-200 hover:shadow-lg hover:border-primary/30",
        isSelected && "border-primary shadow-lg ring-2 ring-primary/20"
      )}
      onClick={onSelect}
    >
      {/* Header */}
      <div className="flex items-start justify-between gap-3 mb-3">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary/10">
            <FileText className="h-5 w-5 text-primary" />
          </div>
          <div>
            <h3 className="font-semibold text-foreground line-clamp-1 group-hover:text-primary transition-colors">
              {document.title}
            </h3>
            <div className="flex items-center gap-2 mt-1">
              <Badge variant="outline" className={cn("text-xs", typeColors[document.type])}>
                {document.type}
              </Badge>
              <Badge variant="secondary" className={cn("text-xs", validityColors[document.validity])}>
                {document.validity}
              </Badge>
              {document.partner && (
                <Badge variant="secondary" className="text-xs">
                  {document.partner}
                </Badge>
              )}
              {document.sector && (
                <Badge variant="secondary" className="text-xs">
                  {document.sector}
                </Badge>
              )}
            </div>
          </div>
        </div>
      </div>

      {/* Snippet */}
      <p className="text-sm text-muted-foreground line-clamp-2 mb-4">
        {highlightSnippet || document.snippet}
      </p>

      {/* Tags */}
      <div className="flex flex-wrap gap-1.5 mb-4">
        {document.tags.map((tag) => (
          <span
            key={tag}
            className="inline-flex items-center gap-1 rounded-full bg-secondary px-2.5 py-0.5 text-xs text-secondary-foreground"
          >
            <Tag className="h-3 w-3" />
            {tag}
          </span>
        ))}
        {document.sections?.slice(0, 3).map((section) => (
          <span
            key={`section-${section}`}
            className="inline-flex items-center gap-1 rounded-full bg-muted px-2.5 py-0.5 text-xs text-muted-foreground"
          >
            <Tag className="h-3 w-3" />
            {section}
          </span>
        ))}
      </div>

      {/* Footer */}
      <div className="flex items-center justify-between pt-3 border-t border-border">
        <div className="flex items-center gap-2 text-xs text-muted-foreground">
          <Calendar className="h-3.5 w-3.5" />
          <span>{document.createdAt}</span>
          <span>|</span>
          <span>{document.pages} pages</span>
          {document.clientType && (
            <>
              <span>|</span>
              <span>{document.clientType}</span>
            </>
          )}
        </div>
        <div className="flex items-center gap-2">
          <Button asChild variant="ghost" size="sm" className="opacity-0 group-hover:opacity-100 transition-opacity">
            <a href={document.pdfUrl} download>
              <ExternalLink className="h-4 w-4" />
            </a>
          </Button>
          <Button asChild variant="ghost" size="sm" className="opacity-0 group-hover:opacity-100 transition-opacity">
            <Link to={`/documents/${document.id}`}>
              <ExternalLink className="h-4 w-4" />
            </Link>
          </Button>
        </div>
      </div>
    </div>
  );
};
