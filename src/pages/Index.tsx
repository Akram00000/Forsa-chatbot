import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { 
  MessageSquare, 
  Search, 
  FileText, 
  Sparkles, 
  ArrowRight,
  Bot,
  Zap,
  Shield
} from 'lucide-react';
import heroImage from '@/assets/hero-illustration.png';

const logoSrc = "/Algerie_Telecom.svg";

const features = [
  {
    icon: Bot,
    title: 'Assistant IA Intelligent',
    description: 'Posez vos questions en langage naturel et obtenez des réponses précises basées sur vos documents.',
  },
  {
    icon: Search,
    title: 'Recherche Sémantique',
    description: 'Trouvez les offres pertinentes même sans connaître les mots-clés exacts grâce à notre technologie IA.',
  },
  {
    icon: FileText,
    title: 'Visualisation PDF',
    description: 'Consultez les documents avec surlignage automatique des passages pertinents.',
  },
  {
    icon: Zap,
    title: 'Recommandations Automatiques',
    description: 'Recevez des suggestions d\'offres adaptées au profil de votre client.',
  },
];

const Index = () => {
  const [stats, setStats] = useState([
    { value: '0', label: 'Documents indexés' },
    { value: '0', label: 'Pages totales' },
    { value: '0', label: 'Sections' },
    { value: '24/7', label: 'Disponibilité' },
  ]);

  useEffect(() => {
    // Load real stats from backend
    const loadStats = async () => {
      try {
        const { api } = await import('@/lib/api');
        const docs = await api.getDocuments();
        const totalPages = docs.reduce((sum, d) => sum + d.pages, 0);
        const totalChunks = docs.reduce((sum, d) => {
          // We'd need to fetch detail to get chunk_count, but for now use pages as estimate
          return sum + d.pages;
        }, 0);
        
        setStats([
          { value: docs.length.toString(), label: 'Documents indexés' },
          { value: totalPages.toString(), label: 'Pages totales' },
          { value: totalChunks.toString(), label: 'Sections' },
          { value: '24/7', label: 'Disponibilité' },
        ]);
      } catch (error) {
        console.error('Error loading stats:', error);
      }
    };
    loadStats();
  }, []);
  return (
    <div className="min-h-screen bg-background">
      {/* Navigation */}
      <nav className="fixed top-0 left-0 right-0 z-50 border-b border-border bg-background/80 backdrop-blur-md">
        <div className="container mx-auto flex h-16 items-center justify-between px-4">
          <Link to="/" className="flex items-center gap-3">
            <img src={logoSrc} alt="Algérie Télécom" className="h-9 w-auto drop-shadow-sm" />
            <span className="text-lg font-bold text-foreground tracking-tight">SMART OFFER FINDER</span>
          </Link>
          <div className="flex items-center gap-4">
            <Link to="/documents" className="text-sm font-medium text-muted-foreground hover:text-foreground transition-colors">
              Documents
            </Link>
            <Button asChild variant="hero" size="sm">
              <Link to="/chat">
                <MessageSquare className="h-4 w-4" />
                Lancer l'assistant
              </Link>
            </Button>
          </div>
        </div>
      </nav>

      {/* Hero Section */}
      <section className="relative pt-32 pb-20 overflow-hidden">
        <div className="absolute inset-0 bg-gradient-to-b from-primary/10 via-background/60 to-background pointer-events-none" />
        <div className="container mx-auto px-4">
          <div className="grid lg:grid-cols-2 gap-12 items-center">
            <div className="animate-slide-up relative z-10">
              <div className="inline-flex items-center gap-2 rounded-full bg-primary/10 px-4 py-1.5 text-sm font-medium text-primary mb-6">
                <Sparkles className="h-4 w-4" />
                Propulsé par l'Intelligence Artificielle
              </div>
              <h1 className="text-4xl md:text-5xl lg:text-6xl font-bold text-foreground leading-tight mb-6">
                Trouvez la bonne{' '}
                <span className="text-gradient-primary">offre commerciale</span>{' '}
                en quelques secondes
              </h1>
              <p className="text-lg text-muted-foreground mb-8 max-w-lg">
                Assistant IA dédié aux agents d'Algérie Télécom pour rechercher, comparer et recommander les meilleures offres et conventions à vos clients.
              </p>
              <div className="flex flex-wrap gap-4">
                <Button asChild variant="hero" size="xl">
                  <Link to="/chat">
                    <MessageSquare className="h-5 w-5" />
                    Lancer l'assistant
                    <ArrowRight className="h-5 w-5" />
                  </Link>
                </Button>
                <Button asChild variant="outline" size="xl">
                  <Link to="/documents">
                    <Search className="h-5 w-5" />
                    Explorer les offres
                  </Link>
                </Button>
              </div>
            </div>
            <div className="relative animate-float hidden lg:block z-10">
              <div className="absolute inset-0 bg-gradient-to-tr from-primary/20 to-accent/20 blur-3xl rounded-full" />
              <img 
                src={heroImage} 
                alt="SMART OFFER FINDER - Interface de recherche intelligente"
                className="relative rounded-2xl shadow-2xl"
              />
            </div>
          </div>
        </div>
      </section>

      {/* Stats Section */}
      <section className="py-16 bg-card border-y border-border">
        <div className="container mx-auto px-4">
          <div className="grid grid-cols-2 md:grid-cols-4 gap-8">
            {stats.map((stat) => (
              <div key={stat.label} className="text-center">
                <div className="text-3xl md:text-4xl font-bold text-primary mb-2">
                  {stat.value}
                </div>
                <div className="text-sm text-muted-foreground">{stat.label}</div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Features Section */}
      <section className="py-20">
        <div className="container mx-auto px-4">
          <div className="text-center mb-16">
            <h2 className="text-3xl md:text-4xl font-bold text-foreground mb-4">
              Fonctionnalités Puissantes
            </h2>
            <p className="text-lg text-muted-foreground max-w-2xl mx-auto">
              Un ensemble d'outils intelligents pour accélérer votre travail commercial
            </p>
          </div>
          <div className="grid md:grid-cols-2 lg:grid-cols-4 gap-6">
            {features.map((feature, index) => (
              <div
                key={feature.title}
                className="group p-6 rounded-2xl border border-border bg-card hover:shadow-lg hover:border-primary/30 transition-all duration-300"
                style={{ animationDelay: `${index * 100}ms` }}
              >
                <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-primary/10 text-primary mb-4 group-hover:bg-primary group-hover:text-primary-foreground transition-colors">
                  <feature.icon className="h-6 w-6" />
                </div>
                <h3 className="text-lg font-semibold text-foreground mb-2">
                  {feature.title}
                </h3>
                <p className="text-sm text-muted-foreground leading-relaxed">
                  {feature.description}
                </p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* CTA Section */}
      <section className="py-20 bg-primary">
        <div className="container mx-auto px-4 text-center">
          <Shield className="h-12 w-12 text-primary-foreground/80 mx-auto mb-6" />
          <h2 className="text-3xl md:text-4xl font-bold text-primary-foreground mb-4">
            Prêt à transformer votre façon de travailler
          </h2>
          <p className="text-lg text-primary-foreground/80 max-w-2xl mx-auto mb-8">
            Accédez instantanément à toutes les offres et conventions d'Algérie Télécom grâce à notre assistant intelligent.
          </p>
          <Button asChild variant="glass" size="xl" className="bg-primary-foreground text-primary hover:bg-primary-foreground/90">
            <Link to="/documents">
              Explorer les documents
              <ArrowRight className="h-5 w-5" />
            </Link>
          </Button>
        </div>
      </section>

      {/* Footer */}
      <footer className="py-8 border-t border-border bg-card">
        <div className="container mx-auto px-4">
          <div className="flex flex-col md:flex-row items-center justify-between gap-4">
            <Link to="/" className="flex items-center gap-3">
              <img src={logoSrc} alt="Algérie Télécom" className="h-8 w-auto drop-shadow-sm" />
              <span className="font-semibold text-foreground tracking-tight">SMART OFFER FINDER</span>
            </Link>
            <p className="text-sm text-muted-foreground">
              © 2025 Algérie Télécom. Tous droits réservés.
            </p>
          </div>
        </div>
      </footer>
    </div>
  );
};

export default Index;
