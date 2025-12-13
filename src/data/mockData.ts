export interface Document {
  id: string;
  title: string;
  type: 'Offre' | 'Convention' | 'Catalogue' | 'Guide';
  clientType: 'Particulier' | 'Entreprise' | 'Administration';
  validity: 'Active' | 'Expired';
  snippet: string;
  tags: string[];
  createdAt: string;
  pages: number;
  pdfUrl: string;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  timestamp: Date;
  documentRefs?: string[];
}

export const mockDocuments: Document[] = [
  {
    id: '1',
    title: 'Offre Fibre Optique Entreprise Premium',
    type: 'Offre',
    clientType: 'Entreprise',
    validity: 'Active',
    snippet: 'Offre dédiée aux entreprises avec débit garanti jusqu\'à 1 Gbps, support technique 24/7 et SLA 99.9%.',
    tags: ['Fibre', 'Entreprise', 'Premium', 'Haut Débit'],
    createdAt: '2024-01-15',
    pages: 12,
    pdfUrl: '/documents/fibre-entreprise.pdf'
  },
  {
    id: '2',
    title: 'Convention Administration Publique 2024',
    type: 'Convention',
    clientType: 'Administration',
    validity: 'Active',
    snippet: 'Convention cadre pour les administrations publiques incluant services voix, data et cloud souverain.',
    tags: ['Administration', 'Convention', 'Cloud', 'Souverain'],
    createdAt: '2024-02-01',
    pages: 45,
    pdfUrl: '/documents/convention-admin.pdf'
  },
  {
    id: '3',
    title: 'Catalogue Offres Particuliers 2024',
    type: 'Catalogue',
    clientType: 'Particulier',
    validity: 'Active',
    snippet: 'Catalogue complet des offres internet, mobile et TV pour les particuliers avec tarifs préférentiels.',
    tags: ['Particulier', 'Internet', 'Mobile', 'TV'],
    createdAt: '2024-01-01',
    pages: 28,
    pdfUrl: '/documents/catalogue-particuliers.pdf'
  },
  {
    id: '4',
    title: 'Guide Technique Installation Fibre',
    type: 'Guide',
    clientType: 'Entreprise',
    validity: 'Active',
    snippet: 'Guide technique détaillé pour l\'installation et la configuration des équipements fibre optique.',
    tags: ['Technique', 'Installation', 'Fibre', 'Guide'],
    createdAt: '2023-11-20',
    pages: 56,
    pdfUrl: '/documents/guide-fibre.pdf'
  },
  {
    id: '5',
    title: 'Offre Pack Business Start',
    type: 'Offre',
    clientType: 'Entreprise',
    validity: 'Active',
    snippet: 'Pack tout-en-un pour PME: Internet haut débit + téléphonie IP + hébergement web à tarif préférentiel.',
    tags: ['PME', 'Pack', 'Business', 'Téléphonie'],
    createdAt: '2024-03-01',
    pages: 8,
    pdfUrl: '/documents/pack-business.pdf'
  },
  {
    id: '6',
    title: 'Convention Éducation Nationale',
    type: 'Convention',
    clientType: 'Administration',
    validity: 'Expired',
    snippet: 'Convention pour établissements scolaires et universitaires - connectivité et services numériques éducatifs.',
    tags: ['Éducation', 'Université', 'École', 'Numérique'],
    createdAt: '2023-06-15',
    pages: 32,
    pdfUrl: '/documents/convention-education.pdf'
  },
  {
    id: '7',
    title: 'Offre 4G+ Illimitée',
    type: 'Offre',
    clientType: 'Particulier',
    validity: 'Active',
    snippet: 'Forfait mobile 4G+ avec data illimitée, appels illimités vers tous les réseaux et roaming Maghreb inclus.',
    tags: ['4G', 'Mobile', 'Illimité', 'Roaming'],
    createdAt: '2024-02-15',
    pages: 6,
    pdfUrl: '/documents/offre-4g.pdf'
  },
  {
    id: '8',
    title: 'Guide Sécurité Réseaux Entreprise',
    type: 'Guide',
    clientType: 'Entreprise',
    validity: 'Active',
    snippet: 'Bonnes pratiques et configurations recommandées pour sécuriser les infrastructures réseau entreprise.',
    tags: ['Sécurité', 'Réseau', 'Firewall', 'VPN'],
    createdAt: '2024-01-10',
    pages: 42,
    pdfUrl: '/documents/guide-securite.pdf'
  }
];

export const mockChatMessages: ChatMessage[] = [
  {
    id: '1',
    role: 'assistant',
    content: 'Bonjour! Je suis votre assistant SMART OFFER FINDER. Comment puis-je vous aider à trouver l\'offre ou la convention adaptée à vos besoins?',
    timestamp: new Date()
  }
];

export const mockPdfExcerpts = [
  {
    id: '1',
    documentId: '1',
    page: 3,
    content: 'Le débit garanti minimum est de 500 Mbps en téléchargement et 200 Mbps en upload. Le temps de rétablissement en cas de panne est de 4 heures maximum.',
    highlight: true
  },
  {
    id: '2',
    documentId: '1',
    page: 7,
    content: 'Les tarifs entreprise incluent: Installation gratuite, routeur professionnel, IP fixe et support technique dédié.',
    highlight: false
  }
];

// Mock API functions
export const mockApi = {
  chat: async (message: string): Promise<ChatMessage> => {
    await new Promise(resolve => setTimeout(resolve, 1000));
    return {
      id: Date.now().toString(),
      role: 'assistant',
      content: `J'ai analysé votre demande concernant "${message}". Voici les offres les plus pertinentes que j'ai trouvées dans notre base documentaire. Vous pouvez consulter les extraits pertinents dans le panneau de droite.`,
      timestamp: new Date(),
      documentRefs: ['1', '5']
    };
  },

  search: async (query: string, filters?: { type?: string; clientType?: string; validity?: string }): Promise<Document[]> => {
    await new Promise(resolve => setTimeout(resolve, 500));
    let results = mockDocuments;
    
    if (query) {
      const lowerQuery = query.toLowerCase();
      results = results.filter(doc => 
        doc.title.toLowerCase().includes(lowerQuery) ||
        doc.snippet.toLowerCase().includes(lowerQuery) ||
        doc.tags.some(tag => tag.toLowerCase().includes(lowerQuery))
      );
    }
    
    if (filters?.type) {
      results = results.filter(doc => doc.type === filters.type);
    }
    if (filters?.clientType) {
      results = results.filter(doc => doc.clientType === filters.clientType);
    }
    if (filters?.validity) {
      results = results.filter(doc => doc.validity === filters.validity);
    }
    
    return results;
  },

  getDocument: async (id: string): Promise<Document | undefined> => {
    await new Promise(resolve => setTimeout(resolve, 300));
    return mockDocuments.find(doc => doc.id === id);
  },

  upload: async (file: File): Promise<{ success: boolean; documentId: string }> => {
    await new Promise(resolve => setTimeout(resolve, 2000));
    return { success: true, documentId: Date.now().toString() };
  }
};
