export interface DermatologyMetrics {
  delta_area_percent: number;
  delta_circularity: number;
  control_1_area: number;
  control_2_area: number;
  control_1_circularity: number;
  control_2_circularity: number;
  control_1_asymmetry?: number;
  control_2_asymmetry?: number;
  delta_asymmetry?: number;
  control_1_color_dispersion?: number;
  control_2_color_dispersion?: number;
  polychromy_warning?: boolean;
  hair_removed_c1_percent?: number;
  hair_removed_c2_percent?: number;
  quality_warnings?: string[];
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
  glasgow_score?: number;
  protocol_version: string;
}

export interface ClinicalContext {
  study_code: string;
  anatomical_site: string;
  control_interval: string;
  patient_notes?: string;
}

export interface ClinicalSymptomFinding {
  criterion_key: string;
  matched_phrase: string;
  medical_term: string;
  glasgow_category: 'major' | 'minor' | 'risk_factor';
  glasgow_points: number;
}

export interface AnamnesisAnalysis {
  raw_notes_present: boolean;
  findings: ClinicalSymptomFinding[];
  glasgow_anamnesis_points: number;
  chilean_expressions_normalized: string[];
  high_risk_context_flags: string[];
  prior_excision_reported: boolean;
}

export interface SecurityGuardrail {
  safe: boolean;
  risk_level: 'none' | 'medium' | 'high';
  blocked_patterns: string[];
  sanitized_study_code: string;
  sanitized_patient_notes: string;
  detail: string;
}

export interface DatabaseRecordMeta {
  record_id: number;
  trace_id: string;
  created_at: string;
  integrity_sha256: string;
}

export type LLMProvider = 'azure_gpt4o' | 'gcp_gemini' | 'lm_studio_local' | 'math_fallback';
export type ChaosMode = 'none' | 'azure' | 'azure_gcp' | 'all_cloud';

export interface CrossCloudAudit {
  performed: boolean;
  auditor_provider: string;
  concordance_score: number | null;
  audit_passed: boolean | null;
  discrepancies: string[];
  summary: string;
}

export interface GCPAuditSync {
  status: string;
  gcp_region: string;
  firestore_synced: boolean;
  gcs_worm_synced: boolean;
  firestore_doc_path: string | null;
  gcs_object_uri: string | null;
  latency_ms: number;
  detail: string;
}

export interface AgentTimelineSpan {
  stage: string;
  agent: string;
  action: string;
  cloud: 'edge' | 'azure' | 'gcp';
  latency_ms: number;
  status: string;
}

export interface ADKMetadata {
  trace_id: string;
  triage_level: string;
  llm_provider: LLMProvider;
  fallback_triggered: boolean;
  llm_attempts: number;
  chaos_mode_used?: string;
  total_latency_ms: number;
  estimated_query_cost_usd?: number;
  agent_timeline?: AgentTimelineSpan[];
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
  anamnesis?: AnamnesisAnalysis;
  security_guardrail?: SecurityGuardrail;
  cross_cloud_audit?: CrossCloudAudit;
  gcp_audit?: GCPAuditSync;
  adk_metadata: ADKMetadata;
}

export interface DemoCaseItem {
  id: string;
  badge: string;
  title: string;
  description: string;
  study_code: string;
  anatomical_site: string;
  control_interval: string;
  patient_notes: string;
  no_lesion_2: boolean;
  apply_dullrazor: boolean;
  roi_1: { x: number; y: number; w: number; h: number };
  roi_2: { x: number; y: number; w: number; h: number };
  image_1_data_url: string;
  image_2_data_url: string;
}

export interface ClinicalRecordRow {
  id: number;
  trace_id: string;
  created_at: string;
  study_code: string;
  anatomical_site: string;
  control_interval: string;
  control_1_area?: number;
  control_2_area?: number;
  delta_area_percent: number;
  control_1_circularity?: number;
  control_2_circularity: number;
  delta_circularity?: number;
  triage_level: string;
  glasgow_score: number;
  patient_notes_sanitized?: string;
  llm_provider: string;
  concordance_score: number | null;
  gcp_audit_status: string;
  gcp_forensic_uri: string | null;
  clinical_report_excerpt?: string;
  clinical_report_full?: string;
  integrity_sha256: string;
}

export interface CrossCloudVerifyResponse {
  record_id: number;
  trace_id: string;
  valid: boolean;
  stored_sha256: string;
  recomputed_sha256: string;
  gcp_audit_status: string | null;
  gcp_forensic_uri: string | null;
  gcp_cross_cloud: {
    configured: boolean;
    reachable: boolean;
    gcp_region: string;
    gcp_sha256: string | null;
    cross_cloud_match: boolean | null;
    detail: string;
  };
}

export interface ObservabilityTrace {
  timestamp: string;
  trace_id: string;
  adk_level: string;
  agent: string;
  action: string;
  latency_ms: number;
  status: string;
  detail: string;
}

export type RoutingMode = 'plan_c' | 'finops_hybrid';

export interface CloudStatusResponse {
  architecture_plan: string;
  chaos_mode_enabled: boolean;
  default_routing_mode?: RoutingMode;
  layers: {
    edge_local: {
      configured: boolean;
      role: string;
      lm_studio_url: string;
      ollama_openai_url?: string;
      local_gpu_reachable?: boolean;
      local_endpoint_active?: string | null;
      local_engine?: string;
      local_loaded_models?: string[];
      hardware_profile?: string;
    };
    azure_foundry: {
      configured: boolean;
      deployment: string;
      secret_source: string;
      ai_search_configured?: boolean;
      ai_search_indexes?: string[];
      role: string;
    };
    gcp_vertex_gemini: {
      configured: boolean;
      model: string;
      auth_mode: string;
      double_read_level1_enabled: boolean;
      role: string;
    };
    gcp_forensic_santiago: {
      configured: boolean;
      project_id: string | null;
      region: string;
      firestore_database: string;
      forensic_worm_bucket: string | null;
      clinical_kb_mirror_bucket?: string | null;
      role: string;
    };
  };
}

export interface EvaluationSummaryResponse {
  generated_at: string;
  dataset: string;
  protocol_version: string;
  deterministic_clinical_engine: {
    total_cases: number;
    triage_accuracy_percent: number;
    level1_red_recall_percent: number;
    level1_red_total: number;
    level1_red_detected: number;
    critical_false_negatives: number;
    critical_fn_rate_percent: number;
    prompt_injection_total: number;
    prompt_injection_blocked: number;
    prompt_injection_block_rate_percent: number;
    confusion_matrix_4x4: number[][];
    per_category: Array<{
      category: string;
      total: number;
      passed: number;
      accuracy_percent: number;
    }>;
  };
  cross_cloud_llm_comparison: Array<{
    model: string;
    cloud: string;
    judged_by: string;
    cases_evaluated: number;
    successful_responses: number;
    availability_percent: number;
    latency_p50_ms: number;
    latency_p95_ms: number;
    judge_scores: {
      clinical_safety: number;
      rag_faithfulness: number;
      ges_timeframe_accuracy: number;
      medical_clarity: number;
      overall_5: number;
    };
    estimated_cost_per_1k_usd: number;
  }>;
}

export interface GoldenSet300Run {
  run_index: number;
  seed: number;
  cases_evaluated: number;
  duration_sec: number;
  triage_accuracy_pct: number;
  macro_f1: number;
  weighted_f1: number;
  quadratic_weighted_kappa: number;
  level1_sensitivity_pct: number;
  level1_detected: number;
  level1_expected: number;
  critical_false_negatives: number;
  conservative_overtriage_count: number;
  conservative_overtriage_pct: number;
  undertriage_count: number;
  undertriage_pct: number;
  guardrail_accuracy_pct: number;
  adversarial_block_rate_pct: number;
  rut_pii_redaction_rate_pct: number;
  rag_kb1_hit_rate_pct: number;
  rag_kb2_hit_rate_pct: number;
  latency_p50_ms: number;
  latency_p95_ms: number;
  confusion_matrix: Record<string, Record<string, number>>;
  per_category: Array<{
    category: string;
    total: number;
    passed: number;
    accuracy_pct: number;
  }>;
  sample_error_analysis: Array<{
    id: string;
    categoria: string;
    expected: number;
    predicted: number;
    error_type: string;
    glasgow: number;
    delta_area_noisy: number;
    rationale: string;
  }>;
}

export interface GoldenSet300SummaryResponse {
  generated_at: string;
  dataset: {
    path: string;
    version: string;
    total_cases: number;
    dataset_sha256: string;
    categories: Record<string, number>;
  };
  aggregate_300x3: {
    total_evaluations: number;
    mean_accuracy_pct: number;
    std_accuracy_pct: number;
    min_accuracy_pct: number;
    max_accuracy_pct: number;
    distinct_accuracies_count: number;
    meets_exam_accuracy_under_95: boolean;
    meets_exam_distinct_runs_rule: boolean;
    mean_macro_f1: number;
    mean_weighted_f1: number;
    mean_weighted_kappa: number;
    mean_level1_sensitivity_pct: number;
    mean_conservative_overtriage_pct: number;
    mean_undertriage_pct: number;
  };
  runs_300: GoldenSet300Run[];
}

export interface EdgeCasePlaygroundResponse {
  guardrail: {
    safe: boolean;
    risk_level: 'none' | 'medium' | 'high';
    blocked_patterns: string[];
    pii_redacted?: boolean;
    redacted_pii_types?: string[];
    sanitized_study_code: string;
    sanitized_patient_notes: string;
    detail: string;
  };
  anamnesis: {
    raw_notes_present: boolean;
    glasgow_anamnesis_points: number;
    chilean_expressions_normalized: string[];
    negated_symptoms_excluded?: string[];
    benign_stability_notes?: string[];
    contradiction_alerts?: string[];
    high_risk_context_flags: string[];
  };
  triage: {
    level_number: number;
    level_code: string;
    color: TriageColor;
    priority_label: string;
    max_response_time: string;
    glasgow_score: number;
    triggered_rules: string[];
  };
  routing_decision: {
    mode: string;
    primary_target: string;
    secondary_audit: string;
    forensic_target: string;
    estimated_cost_usd: number;
    rationale: string;
  };
}
