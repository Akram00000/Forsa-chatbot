/**
 * API Service - Connects to SMART OFFER FINDER Backend
 */

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8001';

// Types matching backend responses
export interface BackendDocument {
  doc_id: string;
  filename: string;
  path: string;
  pages: number | null;
  chunk_count: number | null;
  doc_type: string | null;
  partner?: string | null;
  sector?: string | null;
  validity_start?: string | null;
  validity_end?: string | null;
  created_at: string;
  updated_at?: string;
}

export interface BackendChunk {
  chunk_id: string;
  text: string;
  page: number;
  doc_id: string;
  doc_name: string;
  score?: number | null;
  section?: string | null;
  doc_type?: string | null;
  partner?: string | null;
  sector?: string | null;
}

export interface BackendSearchResult {
  doc_id: string;
  doc_name: string;
  page: number;
  chunk_id: string;
  snippet: string;
  score: number;
}

export interface BackendChatResponse {
  answer: string;
  sources: Array<{
    doc_id: string;
    doc_name: string;
    page: number;
    chunk_id: string;
    score: number | null;
    file_url?: string | null;
    download_url?: string | null;
  }>;
  offers?: Array<{
    title: string;
    doc_id: string;
    doc_name: string;
    page: number;
    reason: string;
  }>;
  steps?: string[];
}

export interface BackendDocumentDetail {
  metadata: BackendDocument;
  chunks: BackendChunk[];
}

// Valid categories
export const VALID_CATEGORIES = [
  'Convention',
  'Dépot Vente',
  'Guide NGBSS',
  'Offres',
  'Offres en arabe'
] as const;

export type Category = typeof VALID_CATEGORIES[number];

// Frontend types (adapted from mockData)
export interface Document {
  id: string;
  title: string;
  type: Category | 'Unknown';
  clientType?: 'Particulier' | 'Entreprise' | 'Administration';
  partner?: string | null;
  sector?: string | null;
  validity: 'Active';
  snippet: string;
  tags: string[];
  createdAt: string;
  pages: number;
  pdfUrl: string;
  sections?: string[];
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  timestamp: Date;
  documentRefs?: string[];
  sources?: BackendChatResponse['sources'];
}

export interface PdfExcerpt {
  id: string;
  documentId: string;
  page: number;
  content: string;
  highlight: boolean;
  score?: number;
}

// Helper function to map backend doc_type to frontend type
export function mapDocType(docType: string | null): Document['type'] {
  if (!docType) return 'Unknown';
  // Check if it's one of the valid categories
  if (VALID_CATEGORIES.includes(docType as Category)) {
    return docType as Category;
  }
  // Legacy mapping for backward compatibility
  const lower = docType.toLowerCase();
  if (lower === 'offre') return 'Offres';
  if (lower === 'convention') return 'Convention';
  if (lower === 'catalogue') return 'Offres'; // Map to closest match
  if (lower === 'ngbss' || lower === 'guide ngbss') return 'Guide NGBSS';
  if (lower === 'guide') return 'Guide NGBSS';
  return 'Unknown';
}

// Helper to convert backend document to frontend document
export function backendToFrontendDoc(backend: BackendDocument): Document {
  return {
    id: backend.doc_id,
    title: backend.filename.replace('.pdf', '').replace(/_/g, ' '),
    type: mapDocType(backend.doc_type),
    validity: 'Active',
    snippet: `${backend.pages ?? 0} pages | ${backend.chunk_count ?? 0} sections`,
    tags: [backend.doc_type, backend.partner, backend.sector].filter(Boolean) as string[],
    createdAt: backend.created_at,
    pages: backend.pages ?? 0,
    partner: backend.partner ?? null,
    sector: backend.sector ?? null,
    pdfUrl: `${API_BASE_URL}/documents/${backend.doc_id}/file`,
  };
}

// API Functions
export const api = {
  /**
   * Get all documents
   */
  async getDocuments(): Promise<Document[]> {
    try {
      const response = await fetch(`${API_BASE_URL}/documents`);
      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }
      const data: BackendDocument[] = await response.json();
      return data.map(backendToFrontendDoc);
    } catch (error) {
      console.error('Error fetching documents:', error);
      return [];
    }
  },

  /**
   * Get document by ID
   */
  async getDocument(id: string): Promise<Document | null> {
    try {
      const response = await fetch(`${API_BASE_URL}/documents/${id}`);
      if (!response.ok) {
        if (response.status === 404) return null;
        throw new Error(`HTTP error! status: ${response.status}`);
      }
      const data: BackendDocumentDetail = await response.json();
      return backendToFrontendDoc(data.metadata);
    } catch (error) {
      console.error('Error fetching document:', error);
      return null;
    }
  },

  /**
   * Get document detail with chunks
   */
  async getDocumentDetail(id: string): Promise<BackendDocumentDetail | null> {
    try {
      const response = await fetch(`${API_BASE_URL}/documents/${id}`);
      if (!response.ok) {
        if (response.status === 404) return null;
        throw new Error(`HTTP error! status: ${response.status}`);
      }
      return await response.json();
    } catch (error) {
      console.error('Error fetching document detail:', error);
      return null;
    }
  },

  /**
   * Search documents (hybrid: semantic + keyword)
   */
  async search(
    query: string,
    topK: number = 15,
    filters?: { doc_type?: string; sector?: string; partner?: string }
  ): Promise<BackendSearchResult[]> {
    try {
      const params = new URLSearchParams({ q: query, top_k: String(topK) });
      if (filters?.doc_type) params.append('doc_type', filters.doc_type);
      if (filters?.sector) params.append('sector', filters.sector);
      if (filters?.partner) params.append('partner', filters.partner);
      const response = await fetch(`${API_BASE_URL}/search?${params.toString()}`);
      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }
      return await response.json();
    } catch (error) {
      console.error('Error searching:', error);
      return [];
    }
  },

  /**
   * Keyword search - finds all exact occurrences of a word
   */
  async keywordSearch(
    keyword: string,
    topK: number = 30
  ): Promise<BackendSearchResult[]> {
    try {
      const params = new URLSearchParams({ q: keyword, top_k: String(topK) });
      const response = await fetch(`${API_BASE_URL}/search/keyword?${params.toString()}`);
      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }
      return await response.json();
    } catch (error) {
      console.error('Error keyword searching:', error);
      return [];
    }
  },

  /**
   * Chat with RAG
   */
  async chat(
    query: string,
    topK: number = 8,
    sessionId?: string,
    filters?: { doc_type?: string; sector?: string; partner?: string }
  ): Promise<BackendChatResponse> {
    try {
      const response = await fetch(`${API_BASE_URL}/chat`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          query,
          top_k: topK,
          session_id: sessionId,
          doc_type: filters?.doc_type,
          sector: filters?.sector,
          partner: filters?.partner,
        }),
      });
      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }
      return await response.json();
    } catch (error) {
      console.error('Error chatting:', error);
      throw error;
    }
  },

  /**
   * Upload PDF/DOCX
   */
  async upload(file: File, folder?: string): Promise<{ success: boolean; documentId: string; filename: string }> {
    try {
      const formData = new FormData();
      formData.append('file', file);
      if (folder) formData.append('folder', folder);

      const response = await fetch(`${API_BASE_URL}/upload`, {
        method: 'POST',
        body: formData,
      });

      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }

      const data = await response.json();
      return {
        success: true,
        documentId: data.doc_id,
        filename: data.filename,
      };
    } catch (error) {
      console.error('Error uploading file:', error);
      throw error;
    }
  },

  /**
   * Upload ZIP archive
   */
  async uploadZip(file: File): Promise<{ success: boolean; message: string; count: number }> {
    try {
      const formData = new FormData();
      formData.append('file', file);

      const response = await fetch(`${API_BASE_URL}/upload-zip`, {
        method: 'POST',
        body: formData,
      });

      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }

      const data = await response.json();
      return {
        success: true,
        message: data.message,
        count: data.count,
      };
    } catch (error) {
      console.error('Error uploading ZIP:', error);
      throw error;
    }
  },

  /**
   * Update document category
   */
  async updateCategory(docId: string, category: Category): Promise<{ success: boolean; message: string }> {
    try {
      const response = await fetch(`${API_BASE_URL}/documents/${docId}/category?category=${encodeURIComponent(category)}`, {
        method: 'PATCH',
        headers: {
          'Content-Type': 'application/json',
        },
      });

      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }

      const data = await response.json();
      return {
        success: true,
        message: data.message || 'Category updated successfully',
      };
    } catch (error) {
      console.error('Error updating category:', error);
      throw error;
    }
  },

  /**
   * Delete a document
   */
  async deleteDocument(docId: string, deleteFile: boolean = true): Promise<{ success: boolean; message: string; chunksDeleted: number; fileDeleted: boolean }> {
    try {
      const response = await fetch(`${API_BASE_URL}/documents/${docId}?delete_file=${deleteFile}`, {
        method: 'DELETE',
      });

      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }

      const data = await response.json();
      return {
        success: true,
        message: data.message || 'Document deleted successfully',
        chunksDeleted: data.chunks_deleted || 0,
        fileDeleted: data.file_deleted || false,
      };
    } catch (error) {
      console.error('Error deleting document:', error);
      throw error;
    }
  },

  /**
   * Download a document file
   */
  getDocumentFileUrl(docId: string): string {
    return `${API_BASE_URL}/documents/${docId}/file`;
  },

  /**
   * Get available categories
   */
  async getCategories(): Promise<string[]> {
    try {
      const response = await fetch(`${API_BASE_URL}/categories`);
      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }
      return await response.json();
    } catch (error) {
      console.error('Error fetching categories:', error);
      return VALID_CATEGORIES as unknown as string[];
    }
  },
};
