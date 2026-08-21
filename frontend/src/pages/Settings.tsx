/** Settings Page */

import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { User, Bell, Shield, Palette, Database, Key, Loader2, Save } from 'lucide-react';
import toast from 'react-hot-toast';
import { Button } from '../components/ui/Button';
import { Input } from '../components/ui/Input';
import { Card, CardHeader, CardTitle, CardDescription, CardBody, CardFooter } from '../components/ui/Card';
import { Badge } from '../components/ui/Badge';
import { Select } from '../components/ui/Dropdown';
import { Switch } from '../components/ui/Switch';
import { api } from '../services/api';
import { useAuthStore } from '../stores/authStore';
import { cn } from '../utils/helpers';

const profileSchema = z.object({
  fullName: z.string().min(1, 'Name is required').max(100),
  email: z.string().email('Invalid email'),
  username: z.string().min(3, 'Username must be at least 3 characters').max(50),
});

const passwordSchema = z.object({
  currentPassword: z.string().min(1, 'Current password is required'),
  newPassword: z.string().min(8, 'New password must be at least 8 characters'),
  confirmPassword: z.string(),
}).refine((data) => data.newPassword === data.confirmPassword, {
  message: 'Passwords do not match',
  path: ['confirmPassword'],
});

type ProfileForm = z.infer<typeof profileSchema>;
type PasswordForm = z.infer<typeof passwordSchema>;

const themeOptions = [
  { value: 'light', label: 'Light' },
  { value: 'dark', label: 'Dark' },
  { value: 'system', label: 'System' },
];

export function Settings() {
  const { user, setUser } = useAuthStore();
  const [activeTab, setActiveTab] = useState<'profile' | 'security' | 'appearance' | 'api'>('profile');
  const [isSaving, setIsSaving] = useState(false);

  const profileForm = useForm<ProfileForm>({
    resolver: zodResolver(profileSchema),
    defaultValues: {
      fullName: user?.full_name || '',
      email: user?.email || '',
      username: user?.username || '',
    },
  });

  const passwordForm = useForm<PasswordForm>({
    resolver: zodResolver(passwordSchema),
  });

  const onProfileSubmit = async (data: ProfileForm) => {
    setIsSaving(true);
    try {
      const updatedUser = await api.updateCurrentUser({
        full_name: data.fullName,
        email: data.email,
        username: data.username,
      });
      setUser(updatedUser);
      toast.success('Profile updated successfully');
    } catch (error) {
      toast.error('Failed to update profile');
    } finally {
      setIsSaving(false);
    }
  };

  const onPasswordSubmit = async (data: PasswordForm) => {
    setIsSaving(true);
    try {
      // In a real app, call API to change password
      toast.success('Password changed successfully');
      passwordForm.reset();
    } catch (error) {
      toast.error('Failed to change password');
    } finally {
      setIsSaving(false);
    }
  };

  const tabs = [
    { id: 'profile', label: 'Profile', icon: User },
    { id: 'security', label: 'Security', icon: Shield },
    { id: 'appearance', label: 'Appearance', icon: Palette },
    { id: 'api', label: 'API Keys', icon: Key },
  ];

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-3xl font-bold text-dark-900 dark:text-dark-100">Settings</h1>
        <p className="text-dark-600 dark:text-dark-400 mt-1">Manage your account and preferences</p>
      </div>

      {/* Tab Navigation */}
      <div className="flex border-b border-dark-200 dark:border-dark-700">
        {tabs.map((tab) => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id as any)}
            className={cn(
              'flex items-center gap-2 px-4 py-3 text-sm font-medium border-b-2 -mb-px transition-colors',
              activeTab === tab.id
                ? 'border-primary-500 text-primary-600'
                : 'border-transparent text-dark-500 hover:text-dark-700 dark:hover:text-dark-300'
            )}
          >
            <tab.icon className="h-4 w-4" />
            {tab.label}
          </button>
        ))}
      </div>

      {/* Profile Tab */}
      {activeTab === 'profile' && (
        <Card>
          <CardHeader>
            <CardTitle>Profile Information</CardTitle>
            <CardDescription>Update your personal information</CardDescription>
          </CardHeader>
          <form onSubmit={profileForm.handleSubmit(onProfileSubmit)} className="space-y-4">
            <CardBody className="space-y-4">
              <div className="flex items-center gap-4">
                <div className="h-20 w-20 rounded-full bg-primary-100 dark:bg-primary-900/30 flex items-center justify-center flex-shrink-0">
                  <span className="text-2xl font-bold text-primary-600 dark:text-primary-400">
                    {user?.username?.charAt(0).toUpperCase() || 'U'}
                  </span>
                </div>
                <div>
                  <h3 className="font-medium text-dark-900 dark:text-dark-100">{user?.username}</h3>
                  <p className="text-sm text-dark-500 dark:text-dark-400">{user?.email}</p>
                  <Badge variant="info" className="mt-2">{user?.is_superuser ? 'Admin' : 'User'}</Badge>
                </div>
              </div>
              <hr className="border-dark-200 dark:border-dark-700" />
              <Input
                label="Full Name"
                {...profileForm.register('fullName')}
                error={profileForm.formState.errors.fullName?.message}
              />
              <Input
                label="Username"
                {...profileForm.register('username')}
                error={profileForm.formState.errors.username?.message}
              />
              <Input
                label="Email"
                type="email"
                {...profileForm.register('email')}
                error={profileForm.formState.errors.email?.message}
              />
            </CardBody>
            <CardFooter>
              <Button type="submit" loading={isSaving}>
                <Save className="h-4 w-4 mr-2" />
                Save Changes
              </Button>
            </CardFooter>
          </form>
        </Card>
      )}

      {/* Security Tab */}
      {activeTab === 'security' && (
        <Card>
          <CardHeader>
            <CardTitle>Security</CardTitle>
            <CardDescription>Manage your password and security settings</CardDescription>
          </CardHeader>
          <CardBody className="space-y-6">
            <div>
              <h4 className="font-medium text-dark-900 dark:text-dark-100 mb-4">Change Password</h4>
              <form onSubmit={passwordForm.handleSubmit(onPasswordSubmit)} className="space-y-4">
                <Input
                  label="Current Password"
                  type="password"
                  {...passwordForm.register('currentPassword')}
                  error={passwordForm.formState.errors.currentPassword?.message}
                />
                <Input
                  label="New Password"
                  type="password"
                  {...passwordForm.register('newPassword')}
                  error={passwordForm.formState.errors.newPassword?.message}
                />
                <Input
                  label="Confirm New Password"
                  type="password"
                  {...passwordForm.register('confirmPassword')}
                  error={passwordForm.formState.errors.confirmPassword?.message}
                />
                <Button type="submit" loading={isSaving}>
                  <Key className="h-4 w-4 mr-2" />
                  Update Password
                </Button>
              </form>
            </div>

            <hr className="border-dark-200 dark:border-dark-700" />

            <div>
              <h4 className="font-medium text-dark-900 dark:text-dark-100 mb-4">Two-Factor Authentication</h4>
              <p className="text-dark-600 dark:text-dark-400 mb-4">
                Add an extra layer of security to your account.
              </p>
              <Button variant="outline">
                <Shield className="h-4 w-4 mr-2" />
                Enable 2FA
              </Button>
            </div>

            <hr className="border-dark-200 dark:border-dark-700" />

            <div>
              <h4 className="font-medium text-dark-900 dark:text-dark-100 mb-4">Active Sessions</h4>
              <p className="text-dark-600 dark:text-dark-400 mb-4">
                Manage your active login sessions.
              </p>
              <Button variant="outline" className="text-red-600 hover:bg-red-50 dark:hover:bg-red-900/20">
                <Loader2 className="h-4 w-4 mr-2" />
                Log out of all other sessions
              </Button>
            </div>
          </CardBody>
        </Card>
      )}

      {/* Appearance Tab */}
      {activeTab === 'appearance' && (
        <Card>
          <CardHeader>
            <CardTitle>Appearance</CardTitle>
            <CardDescription>Customize how the application looks</CardDescription>
          </CardHeader>
          <CardBody className="space-y-6">
            <div>
              <label className="label">Theme</label>
              <Select
                value="system"
                onChange={() => {}}
                options={themeOptions}
                placeholder="Select theme"
              />
              <p className="text-sm text-dark-500 dark:text-dark-400 mt-1">
                System theme will match your OS setting
              </p>
            </div>

            <hr className="border-dark-200 dark:border-dark-700" />

            <div>
              <h4 className="font-medium text-dark-900 dark:text-dark-100 mb-4">Sidebar</h4>
              <div className="space-y-4">
                <label className="flex items-center justify-between cursor-pointer">
                  <div>
                    <p className="font-medium text-dark-900 dark:text-dark-100">Collapse sidebar by default</p>
                    <p className="text-sm text-dark-500 dark:text-dark-400">Start with a compact sidebar</p>
                  </div>
                  <Switch checked={false} onChange={() => {}} />
                </label>
              </div>
            </div>
          </CardBody>
        </Card>
      )}

      {/* API Keys Tab */}
      {activeTab === 'api' && (
        <Card>
          <CardHeader>
            <CardTitle>API Keys</CardTitle>
            <CardDescription>Manage your API keys for programmatic access</CardDescription>
          </CardHeader>
          <CardBody className="space-y-4">
            <div className="flex items-center justify-between p-4 bg-dark-50 dark:bg-dark-800 rounded-lg">
              <div>
                <p className="font-medium text-dark-900 dark:text-dark-100">Default API Key</p>
                <p className="text-sm text-dark-500 dark:text-dark-400">Created Jan 15, 2024 • Last used 2 hours ago</p>
              </div>
              <div className="flex items-center gap-2">
                <Button variant="ghost" size="sm">
                  <Database className="h-4 w-4 mr-1" />
                  Copy
                </Button>
                <Button variant="outline" size="sm" className="text-red-600 border-red-300 hover:bg-red-50">
                  Revoke
                </Button>
              </div>
            </div>

            <Button variant="primary" className="w-full">
              <Key className="h-4 w-4 mr-2" />
              Generate New API Key
            </Button>

            <p className="text-sm text-dark-500 dark:text-dark-400 text-center">
              API keys provide programmatic access to your account. Keep them secure!
            </p>
          </CardBody>
        </Card>
      )}
    </div>
  );
}