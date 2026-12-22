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

export interface SyncBridge {
  health(): Promise<Health>;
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
}
