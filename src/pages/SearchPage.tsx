import { useState, useEffect } from 'react';
import { AppLayout } from '@/components/layout/AppLayout';
import { SearchCard } from '@/components/search/SearchCard';
import { PDFPreview } from '@/components/search/PDFPreview';
import { SkeletonCard } from '@/components/common/SkeletonCard';
import { Input } from '@/components/ui/input';
import { Button } from '@/components/ui/button';
import { 
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { api, Document, BackendSearchResult, backendToFrontendDoc } from '@/lib/api';
import { Search, Filter, X } from 'lucide-react';

const SearchPage = () => {
  const [query, setQuery] = useState('');
  const [searchResults, setSearchResults] = useState<BackendSearchResult[]>([]);
  const [documents, setDocuments] = useState<Document[]>([]);
  const [selectedDocument, setSelectedDocument] = useState<Document | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [availableTypes, setAvailableTypes] = useState<string[]>([]);
  const [availablePartners, setAvailablePartners] = useState<string[]>([]);
  const [availableSections, setAvailableSections] = useState<string[]>([]);
  const [filters, setFilters] = useState({
    type: '',
    sector: '',
    partner: '',
    section: '',
  });
  const [sectionsCache, setSectionsCache] = useState<Record<string, string[]>>({});
  const [snippetMap, setSnippetMap] = useState<Record<string, string>>({});

  // Load all documents on mount
  useEffect(() => {
    loadAllDocuments();
  }, []);

  // Search when query changes
  useEffect(() => {
    if (query.trim()) {
      performSearch();
    } else {
      loadAllDocuments();
    }
  }, [query, filters]);

  const loadAllDocuments = async () => {
    setIsLoading(true);
    try {
      const docs = await api.getDocuments();
      // Derive dynamic filter options
      const types = Array.from(new Set(docs.map(d => d.type).filter(Boolean)));
      const partners = Array.from(new Set(docs.map(d => d.partner).filter(Boolean))) as string[];
      setAvailableTypes(types);
      setAvailablePartners(partners);

      const filteredDocs = docs.filter(d => {
        const typeOk = filters.type ? d.type === filters.type : true;
        const sectorOk = filters.sector ? d.sector?.toLowerCase().includes(filters.sector.toLowerCase()) : true;
        const partnerOk = filters.partner ? d.partner?.toLowerCase().includes(filters.partner.toLowerCase()) : true;
        const docSections = sectionsCache[d.id];
        const sectionOk = filters.section
          ? docSections
            ? docSections.some(s => s.toLowerCase().includes(filters.section.toLowerCase()))
            : true // allow until sections load
          : true;
        return typeOk && sectorOk && partnerOk && sectionOk;
      });

      // Preload sections for filtered docs (best-effort)
      const sectionsPromises = filteredDocs.slice(0, 15).map(async (doc) => {
        if (sectionsCache[doc.id]) return sectionsCache[doc.id];
        const detail = await api.getDocumentDetail(doc.id);
        const sections = detail?.chunks
          .map(c => c.section)
          .filter((s): s is string => !!s)
          .map(s => s.trim());
        const uniqueSections = Array.from(new Set(sections));
        setSectionsCache(prev => ({ ...prev, [doc.id]: uniqueSections }));
        return uniqueSections;
      });
      Promise.all(sectionsPromises).then(sectionLists => {
        const allSections = Array.from(new Set(sectionLists.flat().filter(Boolean)));
        setAvailableSections(allSections);
      }).catch(() => {});

      setDocuments(filteredDocs);
      if (filteredDocs.length > 0) {
        setSelectedDocument(filteredDocs[0]);
      }
    } catch (error) {
      console.error('Error loading documents:', error);
    } finally {
      setIsLoading(false);
    }
  };

  const performSearch = async () => {
    if (!query.trim()) return;
    
    setIsLoading(true);
    try {
      const results = await api.search(query, 20, {
        doc_type: filters.type ? filters.type.toLowerCase() : undefined,
        sector: filters.sector || undefined,
        partner: filters.partner || undefined,
      });
      setSearchResults(results);
      const snippets: Record<string, string> = {};
      results.forEach((r) => {
        if (!snippets[r.doc_id]) snippets[r.doc_id] = r.snippet;
      });
      setSnippetMap(snippets);
      
      // Get unique documents from search results
      const uniqueDocIds = [...new Set(results.map(r => r.doc_id))];
      const docs = await Promise.all(
        uniqueDocIds.map(async (id) => {
          const detail = await api.getDocumentDetail(id);
          if (!detail) return null;
          const doc = backendToFrontendDoc(detail.metadata);
          const sections = detail.chunks
            .map(c => c.section)
            .filter((s): s is string => !!s)
            .map(s => s.trim());
          doc.sections = Array.from(new Set(sections));
          setSectionsCache(prev => ({ ...prev, [doc.id]: doc.sections || [] }));
          return doc;
        })
      );
      const validDocs = docs.filter((d): d is Document => d !== null);
      
      // Apply filters including section
      const filteredDocs = validDocs.filter(d => {
        const typeOk = filters.type ? d.type === filters.type : true;
        const sectorOk = filters.sector ? d.sector?.toLowerCase().includes(filters.sector.toLowerCase()) : true;
        const partnerOk = filters.partner ? d.partner?.toLowerCase().includes(filters.partner.toLowerCase()) : true;
        const sectionOk = filters.section ? d.sections?.some(s => s.toLowerCase().includes(filters.section.toLowerCase())) : true;
        return typeOk && sectorOk && partnerOk && sectionOk;
      });
      
      setDocuments(filteredDocs);
      const allSections = Array.from(new Set(filteredDocs.flatMap(d => d.sections || [])));
      if (allSections.length) {
        setAvailableSections(allSections);
      }
      if (filteredDocs.length > 0 && !selectedDocument) {
        setSelectedDocument(filteredDocs[0]);
      }
    } catch (error) {
      console.error('Error searching:', error);
    } finally {
      setIsLoading(false);
    }
  };

  const clearFilters = () => {
    setFilters({ type: '', sector: '', partner: '', section: '' });
  };

  const hasActiveFilters = filters.type || filters.sector || filters.partner || filters.section;

  return (
    <AppLayout>
      <div className="flex h-screen">
        {/* Search Results */}
        <div className="flex-1 flex flex-col border-r border-border">
          {/* Header */}
          <div className="border-b border-border p-6 bg-card">
            <h1 className="text-2xl font-bold text-foreground mb-4">Recherche de Documents</h1>
            
            {/* Search Input */}
            <div className="relative mb-4">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
              <Input
                placeholder="Rechercher par mots-clés, type d'offre, client..."
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                className="pl-10"
              />
            </div>

            {/* Filters */}
            <div className="flex flex-wrap gap-3 items-center">
              <div className="flex items-center gap-2 text-sm text-muted-foreground">
                <Filter className="h-4 w-4" />
                Filtres:
              </div>
              
              <Select
                value={filters.type}
                onValueChange={(value) => setFilters(prev => ({ ...prev, type: value }))}
              >
                <SelectTrigger className="w-40">
                  <SelectValue placeholder="Type" />
                </SelectTrigger>
                <SelectContent>
                  {availableTypes.map((t) => (
                    <SelectItem key={t} value={t}>
                      {t}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>

              <Input
                placeholder="Secteur (ex: entreprise)"
                value={filters.sector}
                onChange={(e) => setFilters(prev => ({ ...prev, sector: e.target.value }))}
                className="w-48"
              />

              <Select
                value={filters.partner}
                onValueChange={(value) => setFilters(prev => ({ ...prev, partner: value }))}
              >
                <SelectTrigger className="w-48">
                  <SelectValue placeholder="Partenaire" />
                </SelectTrigger>
                <SelectContent>
                  {availablePartners.map((p) => (
                    <SelectItem key={p} value={p}>
                      {p}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>

              <Select
                value={filters.section}
                onValueChange={(value) => setFilters(prev => ({ ...prev, section: value }))}
              >
                <SelectTrigger className="w-48">
                  <SelectValue placeholder="Section" />
                </SelectTrigger>
                <SelectContent>
                  {availableSections.map((s) => (
                    <SelectItem key={s} value={s}>
                      {s}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>

              {hasActiveFilters && (
                <Button variant="ghost" size="sm" onClick={clearFilters}>
                  <X className="h-4 w-4 mr-1" />
                  Effacer
                </Button>
              )}
            </div>
          </div>

          {/* Results */}
          <div className="flex-1 overflow-y-auto p-6">
            <div className="flex items-center justify-between mb-4">
              <p className="text-sm text-muted-foreground">
                {isLoading ? 'Recherche en cours...' : `${documents.length} document(s) trouvé(s)`}
              </p>
            </div>
            
            <div className="space-y-4">
              {isLoading ? (
                <>
                  <SkeletonCard />
                  <SkeletonCard />
                  <SkeletonCard />
                </>
              ) : documents.length > 0 ? (
                documents.map((doc) => (
                  <SearchCard
                    key={doc.id}
                    document={doc}
                    isSelected={selectedDocument?.id === doc.id}
                    highlightSnippet={snippetMap[doc.id]}
                    onSelect={() => setSelectedDocument(doc)}
                  />
                ))
              ) : (
                <div className="text-center py-12">
                  <Search className="h-12 w-12 text-muted-foreground mx-auto mb-4" />
                  <h3 className="text-lg font-medium text-foreground mb-2">
                    Aucun document trouvé
                  </h3>
                  <p className="text-sm text-muted-foreground">
                    Essayez de modifier vos critères de recherche
                  </p>
                </div>
              )}
            </div>
          </div>
        </div>

        {/* Preview Panel */}
        <div className="w-96 bg-background p-6">
          <h2 className="font-semibold text-foreground mb-4">Aperçu du document</h2>
          {selectedDocument ? (
            <PDFPreview document={selectedDocument} />
          ) : (
            <div className="flex flex-col items-center justify-center h-64 rounded-xl border border-dashed border-border bg-muted/30">
              <p className="text-sm text-muted-foreground">
                Sélectionnez un document pour l'aperçu
              </p>
            </div>
          )}
        </div>
      </div>
    </AppLayout>
  );
};

export default SearchPage;
