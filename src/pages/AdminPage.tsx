import { useState, useEffect } from 'react';
import { AppLayout } from '@/components/layout/AppLayout';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { api, Document, VALID_CATEGORIES, Category } from '@/lib/api';
import {
  Upload,
  FileText,
  Trash2,
  RefreshCw,
  Plus,
  Settings,
  Database,
  CheckCircle
} from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { toast } from 'sonner';

const AdminPage = () => {
  const [documents, setDocuments] = useState<Document[]>([]);
  const [isUploading, setIsUploading] = useState(false);
  const [isIndexing, setIsIndexing] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [folder, setFolder] = useState<string>('');
  const [selectedZipFile, setSelectedZipFile] = useState<File | null>(null);
  const [isZipUploading, setIsZipUploading] = useState(false);

  useEffect(() => {
    loadDocuments();
  }, []);

  const loadDocuments = async () => {
    try {
      const docs = await api.getDocuments();
      setDocuments(docs);
    } catch (error) {
      console.error('Error loading documents:', error);
      toast.error('Erreur lors du chargement des documents');
    }
  };

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file && (file.type === 'application/pdf' || file.name.toLowerCase().endsWith('.docx'))) {
      setSelectedFile(file);
    } else {
      toast.error('Veuillez sélectionner un fichier PDF ou DOCX');
    }
  };

  const handleUpload = async () => {
    if (!selectedFile) {
      toast.error('Veuillez sélectionner un fichier PDF');
      return;
    }

    setIsUploading(true);

    try {
      const result = await api.upload(selectedFile, folder || undefined);
      toast.success(`Document "${result.filename}" importé avec succès!`);
      setSelectedFile(null);
      setFolder('');
      // Reset file input
      const fileInput = document.getElementById('pdf-upload') as HTMLInputElement;
      if (fileInput) fileInput.value = '';
      // Reload documents
      await loadDocuments();
    } catch (error) {
      console.error('Error uploading:', error);
      toast.error('Erreur lors de l\'importation du document');
    } finally {
      setIsUploading(false);
    }
  };

  const handleZipSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file && file.name.toLowerCase().endsWith('.zip')) {
      setSelectedZipFile(file);
    } else {
      toast.error('Veuillez sélectionner un fichier ZIP');
    }
  };

  const handleZipUpload = async () => {
    if (!selectedZipFile) {
      toast.error('Veuillez sélectionner un fichier ZIP');
      return;
    }

    setIsZipUploading(true);

    try {
      const result = await api.uploadZip(selectedZipFile);
      toast.success(`${result.message}`);
      setSelectedZipFile(null);

      // Reset file input
      const fileInput = document.getElementById('zip-upload') as HTMLInputElement;
      if (fileInput) fileInput.value = '';

      // Reload documents
      await loadDocuments();
    } catch (error) {
      console.error('Error uploading ZIP:', error);
      toast.error('Erreur lors de l\'importation en masse');
    } finally {
      setIsZipUploading(false);
    }
  };

  const handleReindex = async () => {
    setIsIndexing(true);
    try {
      // Reload all documents from the backend to refresh the list
      await loadDocuments();
      toast.success('Liste des documents actualisée!');
    } catch (error) {
      console.error('Error refreshing documents:', error);
      toast.error('Erreur lors de l\'actualisation');
    } finally {
      setIsIndexing(false);
    }
  };

  const handleSettings = () => {
    toast.info('Les paramètres avancés seront disponibles prochainement');
  };

  const handleDelete = async (id: string, title: string) => {
    if (!confirm(`Êtes-vous sûr de vouloir supprimer "${title}" ?`)) {
      return;
    }

    try {
      const result = await api.deleteDocument(id, true);
      toast.success(`Document supprimé (${result.chunksDeleted} sections supprimées)`);
      await loadDocuments();
    } catch (error) {
      console.error('Error deleting document:', error);
      toast.error('Erreur lors de la suppression du document');
    }
  };

  return (
    <AppLayout>
      <div className="h-screen overflow-y-auto">
        <div className="container mx-auto p-6 max-w-6xl">
          {/* Header */}
          <div className="flex items-center justify-between mb-8">
            <div>
              <h1 className="text-2xl font-bold text-foreground">Administration</h1>
              <p className="text-muted-foreground">Gérez les documents et les paramètres du système</p>
            </div>
            <div className="flex items-center gap-3">
              <Button variant="outline" onClick={handleReindex} disabled={isIndexing}>
                <RefreshCw className={`h-4 w-4 mr-2 ${isIndexing ? 'animate-spin' : ''}`} />
                {isIndexing ? 'Indexation...' : 'Ré-indexer'}
              </Button>
              <Button variant="outline" onClick={handleSettings}>
                <Settings className="h-4 w-4 mr-2" />
                Paramètres
              </Button>
            </div>
          </div>

          <div className="grid lg:grid-cols-3 gap-6">
            {/* Upload Section */}
            <div className="lg:col-span-1">
              <div className="rounded-xl border border-border bg-card p-6">
                <div className="flex items-center gap-2 mb-6">
                  <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary/10">
                    <Upload className="h-5 w-5 text-primary" />
                  </div>
                  <h2 className="font-semibold text-foreground">Nouveau Document</h2>
                </div>

                <div className="space-y-4">
                  {/* File Upload */}
                  <div>
                    <Label htmlFor="pdf-upload">Fichier PDF/DOCX *</Label>
                    <div className="border-2 border-dashed border-border rounded-xl p-8 text-center hover:border-primary/50 transition-colors">
                      <input
                        id="pdf-upload"
                        type="file"
                        accept=".pdf,.docx"
                        onChange={handleFileSelect}
                        className="hidden"
                      />
                      <label htmlFor="pdf-upload" className="cursor-pointer">
                        <Upload className="h-8 w-8 text-muted-foreground mx-auto mb-2" />
                        <p className="text-sm text-muted-foreground mb-1">
                          {selectedFile ? selectedFile.name : 'Glissez un fichier PDF ou DOCX ici'}
                        </p>
                        <p className="text-xs text-muted-foreground">
                          ou cliquez pour sélectionner
                        </p>
                      </label>
                    </div>
                    {selectedFile && (
                      <p className="text-xs text-muted-foreground mt-2">
                        Fichier sélectionné: {selectedFile.name} ({(selectedFile.size / 1024 / 1024).toFixed(2)} MB)
                      </p>
                    )}
                  </div>

                  {/* Optional folder to preserve nested structure */}
                  <div>
                    <Label htmlFor="folder">Sous-dossier (optionnel)</Label>
                    <Input
                      id="folder"
                      placeholder="ex: offres/entreprise/fibre"
                      value={folder}
                      onChange={(e) => setFolder(e.target.value)}
                      className="mt-2"
                    />
                    <p className="text-xs text-muted-foreground mt-1">
                      Le fichier sera stocké dans ce sous-dossier (structure imbriquée).
                    </p>
                  </div>

                  <Button
                    className="w-full"
                    onClick={handleUpload}
                    disabled={isUploading || !selectedFile}
                  >
                    {isUploading ? (
                      <>
                        <RefreshCw className="h-4 w-4 mr-2 animate-spin" />
                        Importation en cours...
                      </>
                    ) : (
                      <>
                        <Plus className="h-4 w-4 mr-2" />
                        Importer le document
                      </>
                    )}
                  </Button>
                </div>
              </div>

              {/* Batch Upload Section */}
              <div className="rounded-xl border border-border bg-card p-6 mt-6">
                <div className="flex items-center gap-2 mb-6">
                  <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary/10">
                    <Database className="h-5 w-5 text-primary" />
                  </div>
                  <h2 className="font-semibold text-foreground">Import en Masse (ZIP)</h2>
                </div>

                <div className="space-y-4">
                  <div>
                    <Label htmlFor="zip-upload">Archive ZIP (.zip) *</Label>
                    <div className="border-2 border-dashed border-border rounded-xl p-8 text-center hover:border-primary/50 transition-colors">
                      <input
                        id="zip-upload"
                        type="file"
                        accept=".zip"
                        onChange={handleZipSelect}
                        className="hidden"
                      />
                      <label htmlFor="zip-upload" className="cursor-pointer">
                        <Upload className="h-8 w-8 text-muted-foreground mx-auto mb-2" />
                        <p className="text-sm text-muted-foreground mb-1">
                          {selectedZipFile ? selectedZipFile.name : 'Glissez un fichier ZIP ici'}
                        </p>
                        <p className="text-xs text-muted-foreground">
                          Supporte les dossiers imbriqués
                        </p>
                      </label>
                    </div>
                    {selectedZipFile && (
                      <p className="text-xs text-muted-foreground mt-2">
                        Fichier sélectionné: {selectedZipFile.name} ({(selectedZipFile.size / 1024 / 1024).toFixed(2)} MB)
                      </p>
                    )}
                  </div>

                  <Button
                    className="w-full"
                    onClick={handleZipUpload}
                    disabled={isZipUploading || !selectedZipFile}
                  >
                    {isZipUploading ? (
                      <>
                        <RefreshCw className="h-4 w-4 mr-2 animate-spin" />
                        Traitement en cours...
                      </>
                    ) : (
                      <>
                        <Plus className="h-4 w-4 mr-2" />
                        Importer le ZIP
                      </>
                    )}
                  </Button>
                </div>
              </div>

              {/* Stats */}
              <div className="rounded-xl border border-border bg-card p-6 mt-6">
                <div className="flex items-center gap-2 mb-4">
                  <Database className="h-5 w-5 text-primary" />
                  <h3 className="font-semibold text-foreground">Statistiques</h3>
                </div>
                <div className="space-y-3">
                  <div className="flex items-center justify-between">
                    <span className="text-sm text-muted-foreground">Documents totaux</span>
                    <span className="font-semibold text-foreground">{documents.length}</span>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="text-sm text-muted-foreground">Actifs</span>
                    <span className="font-semibold text-foreground">
                      {documents.filter(d => d.validity === 'Active').length}
                    </span>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="text-sm text-muted-foreground">Total pages</span>
                    <span className="font-semibold text-foreground">
                      {documents.reduce((sum, d) => sum + d.pages, 0)}
                    </span>
                  </div>
                </div>
              </div>
            </div>

            {/* Documents List */}
            <div className="lg:col-span-2">
              <div className="rounded-xl border border-border bg-card">
                <div className="flex items-center justify-between p-4 border-b border-border">
                  <h2 className="font-semibold text-foreground">Documents ({documents.length})</h2>
                </div>
                <div className="divide-y divide-border max-h-[calc(100vh-200px)] overflow-y-auto">
                  {documents.map((doc) => (
                    <div key={doc.id} className="p-4 hover:bg-muted/30 transition-colors">
                      <div className="flex items-start justify-between gap-4">
                        <div className="flex items-start gap-3 flex-1">
                          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-primary/10">
                            <FileText className="h-5 w-5 text-primary" />
                          </div>
                          <div className="flex-1 min-w-0">
                            <h3 className="font-medium text-foreground line-clamp-1">{doc.title}</h3>
                            <div className="flex items-center gap-2 mt-1 flex-wrap">
                              <Select
                                value={doc.type === 'Unknown' ? '' : doc.type}
                                onValueChange={async (value) => {
                                  if (value && value !== doc.type) {
                                    try {
                                      await api.updateCategory(doc.id, value as Category);
                                      toast.success('Catégorie mise à jour');
                                      await loadDocuments();
                                    } catch (error) {
                                      toast.error('Erreur lors de la mise à jour de la catégorie');
                                    }
                                  }
                                }}
                              >
                                <SelectTrigger className="h-6 w-[140px] text-xs">
                                  <SelectValue placeholder="Catégorie" />
                                </SelectTrigger>
                                <SelectContent>
                                  {VALID_CATEGORIES.map((cat) => (
                                    <SelectItem key={cat} value={cat}>
                                      {cat}
                                    </SelectItem>
                                  ))}
                                </SelectContent>
                              </Select>
                              <Badge
                                variant="secondary"
                                className={`text-xs ${doc.validity === 'Active'
                                  ? 'bg-emerald-500/10 text-emerald-600'
                                  : 'bg-destructive/10 text-destructive'
                                  }`}
                              >
                                {doc.validity}
                              </Badge>
                              {doc.partner && (
                                <Badge variant="outline" className="text-xs">{doc.partner}</Badge>
                              )}
                              {doc.sector && (
                                <Badge variant="outline" className="text-xs">{doc.sector}</Badge>
                              )}
                              <span className="text-xs text-muted-foreground">{doc.pages} pages</span>
                            </div>
                            <p className="text-sm text-muted-foreground mt-1 line-clamp-1">{doc.snippet}</p>
                          </div>
                        </div>
                        <div className="flex items-center gap-2">
                          <CheckCircle className="h-4 w-4 text-emerald-500" />
                          <Button
                            variant="ghost"
                            size="icon"
                            className="text-destructive hover:text-destructive hover:bg-destructive/10"
                            onClick={() => handleDelete(doc.id, doc.title)}
                          >
                            <Trash2 className="h-4 w-4" />
                          </Button>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </AppLayout>
  );
};

export default AdminPage;
