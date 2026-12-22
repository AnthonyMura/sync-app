export type Role = "working" | "backup" | "team" | "other";
export type Availability = "available" | "missing" | "inaccessible";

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

export interface SyncBridge {
  health(): Promise<Health>;
  projects(): Promise<Project[]>;
  createProject(name: string): Promise<Project>;
  locations(projectId: string): Promise<Location[]>;
  registerLocation(projectId: string, input: LocationInput): Promise<Location>;
  pickFolder(): Promise<string | null>;
}
