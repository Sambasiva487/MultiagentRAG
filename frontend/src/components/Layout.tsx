/** Layout Component */

import { Outlet, NavLink, useNavigate } from 'react-router-dom';
import { useState } from 'react';
import {
  LayoutDashboard,
  FileText,
  MessageSquare,
  Settings,
  Menu,
  X,
  Sun,
  Moon,
  LogOut,
  User,
  Github,
} from 'lucide-react';
import { cn } from '../utils/helpers';
import { Button } from './ui/Button';
import { Dropdown, DropdownItem } from './ui/Dropdown';
import { useAuthStore, useUIStore } from '../stores/authStore';

const navigation = [
  { name: 'Dashboard', href: '/', icon: LayoutDashboard },
  { name: 'Documents', href: '/documents', icon: FileText },
  { name: 'Chat', href: '/chat', icon: MessageSquare },
  { name: 'Settings', href: '/settings', icon: Settings },
];

export function Layout() {
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const { theme, setTheme } = useUIStore();
  const { user, logout } = useAuthStore();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  const toggleTheme = () => {
    const themes: ('light' | 'dark' | 'system')[] = ['light', 'dark', 'system'];
    const currentIndex = themes.indexOf(theme);
    setTheme(themes[(currentIndex + 1) % themes.length]);
  };

  const userMenuItems: DropdownItem[] = [
    { label: 'Profile', onClick: () => navigate('/settings'), icon: <User className="h-4 w-4" /> },
    { label: 'GitHub', onClick: () => window.open('https://github.com', '_blank'), icon: <Github className="h-4 w-4" /> },
    { label: 'Logout', onClick: handleLogout, icon: <LogOut className="h-4 w-4" />, danger: true },
  ];

  return (
    <div className="min-h-screen bg-dark-50 dark:bg-dark-950">
      {/* Mobile sidebar overlay */}
      {mobileMenuOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/50 lg:hidden"
          onClick={() => setMobileMenuOpen(false)}
        />
      )}

      {/* Sidebar */}
      <aside
        className={cn(
          'fixed top-0 left-0 z-50 h-full border-r border-dark-200 bg-white dark:border-dark-700 dark:bg-dark-900 transition-all duration-300 lg:translate-x-0',
          sidebarOpen ? 'w-64' : 'w-20',
          mobileMenuOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'
        )}
      >
        <div className="flex h-full flex-col">
          {/* Logo */}
          <div className={cn('flex h-16 items-center justify-between px-4 border-b border-dark-200 dark:border-dark-700', !sidebarOpen && 'justify-center')}>
            <span className={cn('font-bold text-lg text-primary-600', !sidebarOpen && 'hidden')}>
              RAG System
            </span>
            <button
              onClick={() => setSidebarOpen(!sidebarOpen)}
              className={cn('h-8 w-8 rounded-lg hover:bg-dark-100 dark:hover:bg-dark-800', !sidebarOpen && 'mx-auto')}
              aria-label={sidebarOpen ? 'Collapse sidebar' : 'Expand sidebar'}
            >
              {sidebarOpen ? (
                <X className="h-4 w-4" />
              ) : (
                <Menu className="h-4 w-4" />
              )}
            </button>
          </div>

          {/* Navigation */}
          <nav className="flex-1 space-y-1 p-4 overflow-y-auto" aria-label="Main navigation">
            {navigation.map((item) => (
              <NavLink
                key={item.name}
                to={item.href}
                className={({ isActive }) =>
                  cn(
                    'flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors',
                    isActive
                      ? 'bg-primary-50 text-primary-700 dark:bg-primary-900/20 dark:text-primary-300'
                      : 'text-dark-600 hover:bg-dark-100 dark:text-dark-400 dark:hover:bg-dark-800',
                    !sidebarOpen && 'justify-center px-2'
                  )
                }
                onClick={() => setMobileMenuOpen(false)}
                aria-current={({ isActive }) => (isActive ? 'page' : undefined)}
              >
                <item.icon className="h-5 w-5 flex-shrink-0" aria-hidden="true" />
                {sidebarOpen && <span>{item.name}</span>}
              </NavLink>
            ))}
          </nav>

          {/* User Menu */}
          <div className={cn('p-4 border-t border-dark-200 dark:border-dark-700', !sidebarOpen && 'px-2')}>
            <Dropdown
              trigger={
                <button
                  className={cn(
                    'flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm hover:bg-dark-100 dark:hover:bg-dark-800',
                    !sidebarOpen && 'justify-center px-2'
                  )}
                >
                  <div className="h-8 w-8 rounded-full bg-primary-100 flex items-center justify-center flex-shrink-0">
                    <span className="text-sm font-medium text-primary-700 dark:text-primary-300">
                      {user?.username?.charAt(0).toUpperCase() || 'U'}
                    </span>
                  </div>
                  {sidebarOpen && (
                    <div className="min-w-0 flex-1 text-left">
                      <p className="font-medium text-dark-900 dark:text-dark-100 truncate">
                        {user?.username || 'User'}
                      </p>
                      <p className="text-xs text-dark-500 dark:text-dark-400 truncate">
                        {user?.email || ''}
                      </p>
                    </div>
                  )}
                </button>
              }
              items={userMenuItems}
            />
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <div className={cn('lg:pl-64 transition-all duration-300', sidebarOpen ? 'pl-64' : 'pl-20')}>
        {/* Top Bar */}
        <header className="sticky top-0 z-30 h-16 border-b border-dark-200 bg-white/80 backdrop-blur-lg dark:border-dark-700 dark:bg-dark-900/80">
          <div className="flex h-full items-center justify-between px-4 sm:px-6">
            <button
              onClick={() => setMobileMenuOpen(true)}
              className="lg:hidden h-10 w-10 rounded-lg hover:bg-dark-100 dark:hover:bg-dark-800"
              aria-label="Open menu"
            >
              <Menu className="h-5 w-5" />
            </button>

            <div className="flex-1 lg:hidden" />

            <div className="flex items-center gap-4">
              {/* Theme Toggle */}
              <Button
                variant="ghost"
                size="sm"
                onClick={toggleTheme}
                aria-label={`Current theme: ${theme}. Click to change.`}
              >
                {theme === 'dark' ? (
                  <Sun className="h-5 w-5" />
                ) : theme === 'light' ? (
                  <Moon className="h-5 w-5" />
                ) : (
                  <span className="text-sm font-medium">Auto</span>
                )}
              </Button>
            </div>
          </div>
        </header>

        {/* Page Content */}
        <main className="p-4 sm:p-6 lg:p-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}