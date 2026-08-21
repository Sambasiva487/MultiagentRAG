/** Dashboard Page */

import { Link } from 'react-router-dom';
import {
  FileText,
  MessageSquare,
  Upload,
  BarChart3,
  Database,
  Zap,
  ArrowRight,
} from 'lucide-react';
import { Card, CardBody } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import { Badge } from '../components/ui/Badge';
import { useHealthCheck } from '../hooks/useApi';
import { formatDateDisplay, cn } from '../utils/helpers';

const stats = [
  {
    name: 'Documents',
    value: '24',
    change: '+12%',
    icon: FileText,
    color: 'text-blue-600',
    bg: 'bg-blue-100 dark:bg-blue-900/30',
  },
  {
    name: 'Chat Sessions',
    value: '18',
    change: '+8%',
    icon: MessageSquare,
    color: 'text-green-600',
    bg: 'bg-green-100 dark:bg-green-900/30',
  },
  {
    name: 'Total Queries',
    value: '1,234',
    change: '+23%',
    icon: Zap,
    color: 'text-purple-600',
    bg: 'bg-purple-100 dark:bg-purple-900/30',
  },
  {
    name: 'Vector DB Size',
    value: '2.4 GB',
    change: '+5%',
    icon: Database,
    color: 'text-orange-600',
    bg: 'bg-orange-100 dark:bg-orange-900/30',
  },
];

const quickActions = [
  {
    name: 'Upload Document',
    description: 'Add new documents to your knowledge base',
    icon: Upload,
    href: '/documents',
    primary: true,
  },
  {
    name: 'Start Chat',
    description: 'Ask questions using RAG or agent mode',
    icon: MessageSquare,
    href: '/chat',
    primary: false,
  },
  {
    name: 'View Analytics',
    description: 'Monitor usage and performance metrics',
    icon: BarChart3,
    href: '/settings',
    primary: false,
  },
];

export function Dashboard() {
  const { data: health } = useHealthCheck();

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold text-dark-900 dark:text-dark-100">Dashboard</h1>
          <p className="text-dark-600 dark:text-dark-400 mt-1">
            Overview of your RAG system activity and quick actions
          </p>
        </div>
        <div className="flex items-center gap-3">
          <Badge variant={health?.checks.database ? 'success' : 'danger'} className="gap-1">
            <span className={cn('h-2 w-2 rounded-full', health?.checks.database ? 'bg-green-500' : 'bg-red-500')} />
            System: {health?.status || 'Checking...'}
          </Badge>
        </div>
      </div>

      {/* Stats Grid */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {stats.map((stat) => (
          <Card key={stat.name}>
            <CardBody className="flex items-center justify-between">
              <div>
                <p className="text-sm text-dark-600 dark:text-dark-400">{stat.name}</p>
                <p className="text-3xl font-bold text-dark-900 dark:text-dark-100 mt-1">{stat.value}</p>
                <p className="text-sm text-green-600 dark:text-green-400 mt-1">{stat.change} vs last month</p>
              </div>
              <div className={cn('h-12 w-12 rounded-xl flex items-center justify-center', stat.bg)}>
                <stat.icon className={cn('h-6 w-6', stat.color)} />
              </div>
            </CardBody>
          </Card>
        ))}
      </div>

      {/* Quick Actions & Health */}
      <div className="grid gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <h2 className="text-lg font-semibold text-dark-900 dark:text-dark-100 mb-4">Quick Actions</h2>
          <div className="grid gap-4 sm:grid-cols-2">
            {quickActions.map((action) => (
              <Link key={action.name} to={action.href}>
                <Card className="hover:shadow-md transition-shadow cursor-pointer h-full">
                  <CardBody className="flex flex-col items-start justify-between h-full">
                    <div>
                      <div className={cn('h-10 w-10 rounded-lg flex items-center justify-center', action.primary ? 'bg-primary-100 dark:bg-primary-900/30' : 'bg-dark-100 dark:bg-dark-800')}>
                        <action.icon className={cn('h-5 w-5', action.primary ? 'text-primary-600' : 'text-dark-600 dark:text-dark-400')} />
                      </div>
                      <h3 className="mt-3 font-medium text-dark-900 dark:text-dark-100">{action.name}</h3>
                      <p className="text-sm text-dark-600 dark:text-dark-400 mt-1">{action.description}</p>
                    </div>
                    <div className="flex items-center gap-1 text-primary-600 dark:text-primary-400 text-sm font-medium mt-auto">
                      <span>Get started</span>
                      <ArrowRight className="h-4 w-4" />
                    </div>
                  </CardBody>
                </Card>
              </Link>
            )}
          </div>
        </div>

        <div>
          <h2 className="text-lg font-semibold text-dark-900 dark:text-dark-100 mb-4">System Health</h2>
          <Card>
            <CardBody className="space-y-4">
              {health?.checks && Object.entries(health.checks).map(([check, status]) => (
                <div key={check} className="flex items-center justify-between">
                  <div className="flex items-center gap-3">
                    <span className={cn('h-3 w-3 rounded-full', status ? 'bg-green-500' : 'bg-red-500')} />
                    <span className="capitalize text-dark-900 dark:text-dark-100">{check.replace('_', ' ')}</span>
                  </div>
                  <Badge variant={status ? 'success' : 'danger'}>
                    {status ? 'Healthy' : 'Down'}
                  </Badge>
                </div>
              ))}
              <div className="pt-4 border-t border-dark-200 dark:border-dark-700">
                <p className="text-sm text-dark-600 dark:text-dark-400">
                  Last checked: {health ? formatDateDisplay(new Date().toISOString()) : 'Never'}
                </p>
                <p className="text-xs text-dark-500 dark:text-dark-500 mt-1">
                  Version: {health?.version || 'Unknown'} • {health?.environment || 'Unknown'}
                </p>
              </div>
            </CardBody>
          </Card>
        </div>
      </div>

      {/* Recent Activity Placeholder */}
      <Card>
        <CardBody>
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-lg font-semibold text-dark-900 dark:text-dark-100">Recent Activity</h2>
            <Button variant="ghost" size="sm" asChild>
              <Link to="/documents">View all</Link>
            </Button>
          </div>
          <div className="text-center py-8 text-dark-500 dark:text-dark-400">
            <FileText className="h-12 w-12 mx-auto mb-4 opacity-50" />
            <p>No recent activity. Upload your first document to get started!</p>
            <Button asChild className="mt-4" variant="primary">
              <Link to="/documents">Upload Document</Link>
            </Button>
          </div>
        </CardBody>
      </Card>
    </div>
  );
}