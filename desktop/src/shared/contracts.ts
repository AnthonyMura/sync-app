export type Role = "working" | "backup" | "team" | "other";
export type Availability = "available" | "missing" | "inaccessible" | "remote";

export interface Project {
  id: string;
  name: string;
}

export interface Location {
  id: string;
  project_id: string;
  device_id: string;
  name: string;
  root: string;
  role: Role;
  availability: Availability;
  device_name: string;
}

export interface Health {
  status: "ready";
  device: { id: string; name: string };
}

export interface LocationInput {
  name: string;
  root: string;
  role: Role;
}

export interface SnapshotSummary {
  id: string;
  project_id: string;
  location_id: string;
  device_id: string;
  created_at: string;
  complete: boolean;
  entry_count: number;
  issue_count: number;
}

export interface ScanJob {
  id: string;
  location_id: string;
  status: "queued" | "running" | "saving" | "completed" | "cancelled" | "failed";
  scanned: number;
  snapshot: SnapshotSummary | null;
  error: string | null;
}

export interface FileObservation {
  path: string;
  kind: "file" | "directory" | "unknown";
  state: "present" | "unreadable" | "unsupported";
  size: number | null;
  modified_ns: number | null;
  content_hash: string | null;
  error: string | null;
}

export type DifferenceStatus = "left_only" | "right_only" | "modified" | "unchanged" | "moved" | "unknown";
export interface Difference {
  status: DifferenceStatus;
  left: FileObservation | null;
  right: FileObservation | null;
  reason: string | null;
}

export interface Comparison {
  left: SnapshotSummary;
  right: SnapshotSummary;
  differences: Difference[];
  left_issues: { path: string; message: string }[];
  right_issues: { path: string; message: string }[];
}

export type SyncMode = "update" | "manual" | "versioned" | "mirror";
export type OperationStatus = "pending" | "running" | "succeeded" | "failed" | "cancelled" | "interrupted";
export type PlanStatus = "preview" | "running" | "completed" | "partial" | "cancelled" | "interrupted";

export interface SyncOperation {
  id: string;
  action: "copy" | "create_directory" | "delete_file" | "delete_directory";
  source_path: string;
  destination_path: string;
  source_size: number | null;
  source_hash: string | null;
  destination_hash: string | null;
  status: OperationStatus;
  message: string | null;
}

export interface SyncPlan {
  id: string;
  project_id: string;
  source_snapshot_id: string;
  destination_snapshot_id: string;
  source_location_id: string;
  destination_location_id: string;
  created_at: string;
  mode: SyncMode;
  status: PlanStatus;
  operations: SyncOperation[];
}

export interface PlanInput {
  source_snapshot_id: string;
  destination_snapshot_id: string;
  mode: SyncMode;
  selected_paths?: string[];
}

export interface FileVersion {
  id: string;
  project_id: string;
  location_id: string;
  path: string;
  content_hash: string;
  size: number;
  modified_ns: number;
  created_at: string;
  action: SyncOperation["action"];
}

export type WindowAction = "minimize" | "toggle-maximize" | "close";

export interface ArchiveFormat {
  format: string;
  available: boolean;
  detail: string;
}

export interface ArchiveJob {
  id: string;
  location_id: string;
  format: string;
  status: "queued" | "running" | "completed" | "cancelled" | "failed";
  archived: number;
  skipped: number;
  archive: string | null;
  error: string | null;
}

export interface ArchiveInput {
  location_id: string;
  format: string;
  include?: string[];
  destination: string;
}

export interface LocationEntry {
  path: string;
  kind: "file" | "directory";
}

export interface SyncBridge {
  health(): Promise<Health>;
  version(): Promise<string>;
  projects(): Promise<Project[]>;
  createProject(name: string): Promise<Project>;
  locations(projectId: string): Promise<Location[]>;
  registerLocation(projectId: string, input: LocationInput): Promise<Location>;
  pickFolder(): Promise<string | null>;
  snapshots(projectId: string): Promise<SnapshotSummary[]>;
  startScan(projectId: string, locationId: string): Promise<ScanJob>;
  scanJob(jobId: string): Promise<ScanJob>;
  activeScanJobs(projectId: string): Promise<ScanJob[]>;
  cancelScan(jobId: string): Promise<ScanJob>;
  compare(projectId: string, leftId: string, rightId: string): Promise<Comparison>;
  exportSnapshot(projectId: string, snapshotId: string): Promise<boolean>;
  importSnapshot(): Promise<SnapshotSummary | null>;
  previewPlan(projectId: string, input: PlanInput): Promise<SyncPlan>;
  plans(projectId: string): Promise<SyncPlan[]>;
  plan(projectId: string, planId: string): Promise<SyncPlan>;
  executePlan(projectId: string, planId: string): Promise<SyncPlan>;
  cancelPlan(projectId: string, planId: string): Promise<SyncPlan>;
  versions(projectId: string): Promise<FileVersion[]>;
  restoreVersion(projectId: string, versionId: string, originalPath: string): Promise<boolean>;
  windowControl(action: WindowAction): Promise<void>;
  windowState(): Promise<{ maximized: boolean }>;
  onWindowState(callback: (state: { maximized: boolean }) => void): () => void;
  archiveFormats(): Promise<ArchiveFormat[]>;
  locationEntries(projectId: string, locationId: string): Promise<{ entries: LocationEntry[]; truncated: boolean }>;
  startArchive(projectId: string, input: ArchiveInput): Promise<ArchiveJob>;
  archiveJob(jobId: string): Promise<ArchiveJob>;
  cancelArchive(jobId: string): Promise<ArchiveJob>;
  revealPath(path: string): Promise<string>;
}
