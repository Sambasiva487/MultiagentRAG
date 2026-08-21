/** Documents Page */

import { useState } from 'react';
import { useDropzone } from 'react-dropzone';
import {
  Upload,
  FileText,
  Search,
  Loader2,
  Trash2,
  RefreshCw,
  MoreVertical,
  Eye,
  Download,
} from 'lucide-react';
import toast from 'react-hot-toast';
import { Button } from '../components/ui/Button';
import { Input } from '../components/ui/Input';
import { Card, CardHeader, CardTitle, CardBody, CardFooter } from '../components/ui/Card';
import { Badge } from '../components/ui/Badge';
import { Dropdown, DropdownItem } from '../components/ui/Dropdown';
import { Modal, ConfirmModal } from '../components/ui/Modal';
import { LoadingSpinner, SkeletonCard } from '../components/ui/LoadingSpinner';
import { useDocuments, useUploadDocument, useDeleteDocument, useReprocessDocument } from '../hooks/useApi';
import { formatFileSize, formatDate, getStatusBadgeClass, cn } from '../utils/helpers';
import type { Document, DocumentStatus } from '../types/api';

const statusOptions: { value: DocumentStatus; label: string }[] = [
  { value: 'pending', label: 'Pending' },
  { value: 'processing', label: 'Processing' },
  { value: 'completed', label: 'Completed' },
  { value: 'failed', label: 'Failed' },
  { value: 'deleted', label: 'Deleted' },
];

export function Documents() {
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);
  const [statusFilter, setStatusFilter] = useState<DocumentStatus | 'all'>('all');
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedDoc, setSelectedDoc] = useState<Document | null>(null);
  const [showDeleteModal, setShowDeleteModal] = useState(false);
  const [docToDelete, setDocToDelete] = useState<Document | null>(null);

  const { data: documentsData, isLoading, refetch } = useDocuments(page, pageSize, statusFilter !== 'all' ? statusFilter : undefined);
  const uploadMutation = useUploadDocument();
  const deleteMutation = useDeleteDocument();
  const reprocessMutation = useReprocessDocument();

  const onDrop = async (acceptedFiles: File[]) => {
    for (const file of acceptedFiles) {
      try {
        await uploadMutation.mutateAsync({
          file,
          onProgress: (progress) => {
            toast.loading(`Uploading ${file.name}: ${progress}%`, { id: file.name });
          },
        });
        toast.success(`${file.name} uploaded successfully`, { id: file.name });
      } catch (error) {
        toast.error(`Failed to upload ${file.name}`, { id: file.name });
      }
    }
    refetch();
  };

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: {
      'application/pdf': ['.pdf'],
      'text/plain': ['.txt', '.md'],
      'application/vnd.openxmlformats-officedocument.wordprocessingml.document': ['.docx'],
      'text/html': ['.html'],
      'application/json': ['.json'],
    },
    maxSize: 50 * 1024 * 1024,
    multiple: true,
  });

  const handleDelete = async () => {
    if (!docToDelete) return;
    try {
      await deleteMutation.mutateAsync(docToDelete.id);
      toast.success('Document deleted');
      refetch();
    } catch {
      toast.error('Failed to delete document');
    } finally {
      setShowDeleteModal(false);
      setDocToDelete(null);
    }
  };

  const handleReprocess = async (doc: Document) => {
    try {
      await reprocessMutation.mutateAsync(doc.id);
      toast.success('Reprocessing started');
      refetch();
    } catch {
      toast.error('Failed to reprocess');
    }
  };

  const documents = documentsData?.items || [];
  const total = documentsData?.total || 0;
  const totalPages = documentsData?.total_pages || 1;

  if (isLoading && documents.length === 0) {
    return (
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <h1 className="text-3xl font-bold text-dark-900 dark:text-dark-100">Documents</h1>
          <Button variant="primary" className="opacity-50" disabled>
            <Loader2 className="h-4 w-4 animate-spin" />
          </Button>
        </div>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {[...Array(6)].map((_, i) => <SkeletonCard key={i} />)}
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold text-dark-900 dark:text-dark-100">Documents</h1>
          <p className="text-dark-600 dark:text-dark-400 mt-1">
            Manage your knowledge base documents
          </p>
        </div>
        <div className="flex items-center gap-3">
          <div {...getRootProps()} className={cn(
            'border-2 border-dashed rounded-xl p-6 text-center cursor-pointer transition-colors',
            isDragActive ? 'border-primary-500 bg-primary-50 dark:bg-primary-900/10' : 'border-dark-300 dark:border-dark-600 hover:border-primary-400'
          )}>
            <input {...getInputProps()} />
            <Upload className="h-8 w-8 mx-auto text-dark-400 dark:text-dark-500 mb-2" />
            <p className="text-dark-600 dark:text-dark-400">
              {isDragActive ? 'Drop files here...' : 'Drag & drop or click to upload'}
            </p>
            <p className="text-sm text-dark-500 dark:text-dark-500 mt-1">
              PDF, TXT, MD, DOCX, HTML, JSON (max 50MB)
            </p>
          </div>
        </div>
      </div>

      {/* Filters */}
      <Card>
        <CardBody className="flex flex-col sm:flex-row gap-4">
          <div className="relative flex-1 max-w-md">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-dark-400" />
            <Input
              placeholder="Search documents..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="pl-10"
            />
          </div>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value as DocumentStatus | 'all')}
            className="input w-auto min-w-[150px]"
          >
            <option value="all">All Status</option>
            {statusOptions.map((opt) => (
              <option key={opt.value} value={opt.value}>{opt.label}</option>
            ))}
          </select>
        </CardBody>
      </Card>

      {/* Documents Grid */}
      {documents.length > 0 ? (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {documents.map((doc) => (
              <DocumentCard
                key={doc.id}
                document={doc}
                onView={() => setSelectedDoc(doc)}
                onDelete={() => {
                  setDocToDelete(doc);
                  setShowDeleteModal(true);
                }}
                onReprocess={() => handleReprocess(doc)}
                isDeleting={deleteMutation.variables === doc.id}
                isReprocessing={reprocessMutation.variables === doc.id}
              />
            ))}
          </div>

          {/* Pagination */}
          {totalPages > 1 && (
            <div className="flex items-center justify-center gap-2">
              <Button
                variant="outline"
                size="sm"
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                disabled={page === 1}
              >
                Previous
              </Button>
              <span className="text-sm text-dark-600 dark:text-dark-400">
                Page {page} of {totalPages} ({total} total)
              </span>
              <Button
                variant="outline"
                size="sm"
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                disabled={page === totalPages}
              >
                Next
              </Button>
            </div>
          )}
        </>
      ) : (
        <Card>
          <CardBody className="text-center py-12">
            <FileText className="h-16 w-16 mx-auto text-dark-300 dark:text-dark-600 mb-4" />
            <h3 className="text-lg font-medium text-dark-900 dark:text-dark-100 mb-2">No documents found</h3>
            <p className="text-dark-600 dark:text-dark-400 mb-4">
              {searchQuery || statusFilter !== 'all'
                ? 'Try adjusting your filters or search query'
                : 'Upload your first document to build your knowledge base'}
            </p>
            <Button variant="primary" className={cn('mt-4', searchQuery || statusFilter !== 'all' ? 'hidden' : '')}>
              <Upload className="h-4 w-4 mr-2" />
              Upload Document
            </Button>
          </CardBody>
        </Card>
      )}

      {/* Delete Confirmation Modal */}
      <ConfirmModal
        isOpen={showDeleteModal}
        onClose={() => setShowDeleteModal(false)}
        onConfirm={handleDelete}
        title="Delete Document"
        message={`Are you sure you want to delete "${docToDelete?.original_filename}"? This action cannot be undone.`}
        confirmText="Delete"
        variant="danger"
        loading={deleteMutation.isPending}
      />
    </div>
  );
}

function DocumentCard({
  document,
  onView,
  onDelete,
  onReprocess,
  isDeleting,
  isReprocessing,
}: {
  document: Document;
  onView: () => void;
  onDelete: () => void;
  onReprocess: () => void;
  isDeleting: boolean;
  isReprocessing: boolean;
}) {
  const menuItems: DropdownItem[] = [
    { label: 'View Details', onClick: onView, icon: <Eye className="h-4 w-4" /> },
    { label: 'Reprocess', onClick: onReprocess, icon: <RefreshCw className="h-4 w-4" />, disabled: isReprocessing },
    { label: 'Download', onClick: () => {}, icon: <Download className="h-4 w-4" /> },
    { label: 'Delete', onClick: onDelete, icon: <Trash2 className="h-4 w-4" />, danger: true, disabled: isDeleting },
  ];

  return (
    <Card className="overflow-hidden transition-shadow hover:shadow-md">
      <div className="p-4">
        <div className="flex items-start justify-between gap-4 mb-3">
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2 mb-1">
              <FileText className="h-5 w-5 text-dark-400" />
              <h3 className="font-medium text-dark-900 dark:text-dark-100 truncate">{document.original_filename}</h3>
            </div>
            <p className="text-sm text-dark-500 dark:text-dark-400 truncate">
              {document.file_extension.toUpperCase()} • {formatFileSize(document.file_size)}
            </p>
          </div>
          <Dropdown trigger={<MoreVertical className="h-5 w-5 text-dark-400 hover:text-dark-600" />} items={menuItems} />
        </div>

        <div className="flex items-center justify-between">
          <Badge variant={getStatusBadgeClass(document.status) as any}>
            {document.status.charAt(0).toUpperCase() + document.status.slice(1)}
          </Badge>
          <div className="flex items-center gap-3 text-sm text-dark-500 dark:text-dark-400">
            <span>{document.chunk_count} chunks</span>
            <span>{document.total_tokens.toLocaleString()} tokens</span>
          </div>
        </div>

        {document.error_message && (
          <div className="mt-3 p-2 rounded bg-red-50 dark:bg-red-900/20 text-red-600 dark:text-red-400 text-sm">
            {document.error_message}
          </div>
        )}

        <p className="mt-2 text-xs text-dark-400 dark:text-dark-500">
          Uploaded {formatDate(document.created_at)}
        </p>
      </div>
    </Card>
  );
}