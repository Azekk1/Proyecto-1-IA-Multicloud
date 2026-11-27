export interface DermatologyMetrics {
  delta_area_percent: number;
  delta_circularity: number;
  control_1_area: number;
  control_2_area: number;
  control_1_circularity: number;
  control_2_circularity: number;
  scale_warning?: boolean;
  scale_note?: string | null;
}

export type TriageColor = 'red' | 'orange' | 'yellow' | 'green';

export interface TriageAssessment {
  level_number: number;
  level_code: string;
  color: TriageColor;
  priority_label: string;
  max_response_time: string;
  summary: string;
  recommended_action: string;
  triggered_rules: string[];
  protocol_version: string;
}

export interface ClinicalContext {
  study_code: string;
  anatomical_site: string;
  control_interval: string;
}

export interface DatabaseRecordMeta {
  record_id: number;
  trace_id: string;
  created_at: string;
  integrity_sha256: string;
}

export type LLMProvider = 'azure_gpt4o' | 'lm_studio_local' | 'math_fallback';

export interface ADKMetadata {
  trace_id: string;
  triage_level: string;
  llm_provider: LLMProvider;
  fallback_triggered: boolean;
  llm_attempts: number;
  total_latency_ms: number;
  database_record: DatabaseRecordMeta;
  agents_executed: number;
  hierarchy_depth: number;
}

export interface DermatologyAnalysisResponse {
  control_1_image: string;
  control_2_image: string;
  metrics: DermatologyMetrics;
  triage: TriageAssessment;
  clinical_context: ClinicalContext;
  retrieved_guidelines: string;
  clinical_report: string;
  adk_metadata: ADKMetadata;
}
