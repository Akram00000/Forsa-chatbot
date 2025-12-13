import { Sidebar } from './Sidebar';
import { ReactNode, useState, useMemo } from 'react';

interface AppLayoutProps {
  children: ReactNode;
}

export const AppLayout = ({ children }: AppLayoutProps) => {
  const [collapsed, setCollapsed] = useState(false);
  const mainOffset = useMemo(() => (collapsed ? "ml-16" : "ml-64"), [collapsed]);

  return (
    <div className="flex min-h-screen w-full bg-background">
      <Sidebar collapsed={collapsed} onToggle={() => setCollapsed(!collapsed)} />
      <main className={`${mainOffset} flex-1 transition-all duration-300`}>
        {children}
      </main>
    </div>
  );
};
