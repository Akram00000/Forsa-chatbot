import { NavLink, useLocation } from 'react-router-dom';
import { cn } from '@/lib/utils';
import { 
  Home, 
  MessageSquare, 
  Search, 
  FileText, 
  Settings, 
  ChevronLeft
} from 'lucide-react';
import { Button } from '@/components/ui/button';

const navItems = [
  { path: '/', label: 'Accueil', icon: Home },
  { path: '/chat', label: 'Assistant IA', icon: MessageSquare },
  { path: '/documents', label: 'Documents', icon: FileText },
  { path: '/admin', label: 'Administration', icon: Settings },
];

type SidebarProps = {
  collapsed: boolean;
  onToggle: () => void;
};

export const Sidebar = ({ collapsed, onToggle }: SidebarProps) => {
  const location = useLocation();
  const logoSrc = "/Algerie_Telecom.svg";

  return (
    <aside
      className={cn(
        "fixed left-0 top-0 z-40 h-screen bg-sidebar border-r border-sidebar-border transition-all duration-300 ease-in-out",
        collapsed ? "w-16" : "w-64"
      )}
    >
      <div className="flex h-full flex-col">
        {/* Logo */}
        <div className="flex h-16 items-center justify-between border-b border-sidebar-border px-4">
          {!collapsed && (
            <div className="flex items-center gap-2">
              <img src={logoSrc} alt="Algerie Telecom" className="h-9 w-auto drop-shadow-sm" />
              <span className="font-bold text-sidebar-foreground">SMART FINDER</span>
            </div>
          )}
          {collapsed && (
            <img src={logoSrc} alt="AT" className="mx-auto h-8 w-auto drop-shadow-sm" />
          )}
          <Button
            variant="ghost"
            size="icon"
            className={cn(
              "h-8 w-8 transition-transform",
              collapsed && "rotate-180 mx-auto"
            )}
            onClick={onToggle}
          >
            <ChevronLeft className="h-4 w-4" />
          </Button>
        </div>

        {/* Navigation */}
        <nav className="flex-1 space-y-1 p-3">
          {navItems.map((item) => {
            const isActive = location.pathname === item.path;
            const Icon = item.icon;

            return (
              <NavLink
                key={item.path}
                to={item.path}
                className={cn(
                  "flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-all duration-200",
                  isActive
                    ? "bg-primary text-primary-foreground shadow-md"
                    : "text-sidebar-foreground hover:bg-sidebar-accent hover:text-sidebar-accent-foreground"
                )}
              >
                <Icon className="h-5 w-5 shrink-0" />
                {!collapsed && <span>{item.label}</span>}
              </NavLink>
            );
          })}
        </nav>

        {/* Footer */}
        <div className="border-t border-sidebar-border p-4">
          {!collapsed && (
            <div className="rounded-lg bg-primary/10 p-3">
              <p className="text-xs font-medium text-primary">Algerie Telecom</p>
              <p className="text-xs text-muted-foreground">v1.0.0 © 2025</p>
            </div>
          )}
        </div>
      </div>
    </aside>
  );
};
