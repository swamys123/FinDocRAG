export interface AuthResponse {
  accessToken: string;
  tokenType: string;
  expiresIn: number;
  tenantId: string;
}

export type DocumentStatus = 'PENDING' | 'PROCESSING' | 'READY' | 'FAILED';

export interface DocumentResponse {
  documentId: string;
  filename: string;
  fileType: string;
  status: DocumentStatus;
  chunkCount: number;
  createdAt: string;
  duplicate: boolean;
  errorMessage: string | null;
}

export interface AgentSourceResponse {
  chunkId: string;
  documentId: string;
  filename: string;
  content: string;
  similarityScore: number;
  pageNumber: number | null;
  sectionHeading: string | null;
}

export interface AgentResponse {
  queryId: string;
  sessionId: string;
  answer: string;
  intent: string;
  sources: AgentSourceResponse[];
  stepsTaken: string[];
  confidence: number;
}

export interface QueryTraceSummary {
  queryId: string;
  query: string;
  intent: string;
  durationMs: number;
  createdAt: string;
}

export interface AgentTraceStep {
  step: number;
  tool: string;
  input: unknown;
  output: unknown;
  durationMs: number;
}

export interface AgentTraceResponse {
  queryId: string;
  query: string;
  intent: string;
  fullTrace: AgentTraceStep[];
  totalDurationMs: number;
}
