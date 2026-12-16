import { HttpClient, HttpHeaders, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { environment } from '../../environments/environment';
import { components } from './openapi.types';

export type ApiSchemas = components['schemas'];
export type SystemGatesResponse = ApiSchemas['SystemGatesResponse'];
export type MeResponse = ApiSchemas['MeResponse'];
export type WorkspaceOut = ApiSchemas['WorkspaceOut'];
export type WorkspaceCreate = ApiSchemas['WorkspaceCreate'];
export type WorkspaceCreateOut = ApiSchemas['WorkspaceCreateOut'];
export type DatasetUploadOut = ApiSchemas['DatasetUploadOut'];
export type DatasetReadinessOut = ApiSchemas['DatasetReadinessOut'];
export type MappingInput = ApiSchemas['MappingInput'];
export type MappingSaveOut = ApiSchemas['MappingSaveOut'];
export type AnalysisRunCreate = ApiSchemas['AnalysisRunCreate'];
export type AnalysisRunCreateOut = ApiSchemas['AnalysisRunCreateOut'];
export type AnalysisRunDetailOut = ApiSchemas['AnalysisRunDetailOut'];
export type InvestigationRequest = ApiSchemas['InvestigationRequest'];
export type FindingCreate = ApiSchemas['FindingCreate'];
export type ImprovementActionCreate = ApiSchemas['ImprovementActionCreate'];
export type ImprovementActionUpdate = ApiSchemas['ImprovementActionUpdate'];
export type InterventionReviewCreate = ApiSchemas['InterventionReviewCreate'];
export type ReportExportCreate = ApiSchemas['ReportExportCreate'];
export type ReportExportOut = ApiSchemas['ReportExportOut'];
export type MemberCreate = ApiSchemas['MemberCreate'];
export type MemberRoleUpdate = ApiSchemas['MemberRoleUpdate'];
export type DemoRoleSwitch = ApiSchemas['DemoRoleSwitch'];
export type AiStatusResponse = ApiSchemas['AiStatusResponse'];
export type AiAskRequest = ApiSchemas['AiAskRequest'];
export type AiAskResponse = ApiSchemas['AiAskResponse'];
export type AiThreadOut = ApiSchemas['AiThreadOut'];
export type AiApprovalDecisionRequest = ApiSchemas['AiApprovalDecisionRequest'];
export type AiDecisionOut = ApiSchemas['AiDecisionOut'];
export type DelayRiskTrainRequest = ApiSchemas['DelayRiskTrainRequest'];
export type ScenarioRunRequest = ApiSchemas['ScenarioRunRequest'];
export type KnowledgeDocCreate = ApiSchemas['KnowledgeDocCreate'];
export type KnowledgeDocOut = ApiSchemas['KnowledgeDocOut'];
export type KnowledgeSearchHit = ApiSchemas['KnowledgeSearchHit'];
export type RagChatRequest = ApiSchemas['RagChatRequest'];
export type RagChatResponse = ApiSchemas['RagChatResponse'];
export type RagCitationOut = ApiSchemas['RagCitationOut'];
export type RagRouteAction = ApiSchemas['RagRouteAction'];

@Injectable({ providedIn: 'root' })
export class OpsTrailApiService {
  private readonly http = inject(HttpClient);
  private readonly base = `${environment.apiBaseUrl}${environment.apiPrefix}`;

  resolveUrl(pathOrUrl: string): string {
    if (pathOrUrl.startsWith('http://') || pathOrUrl.startsWith('https://')) {
      return pathOrUrl;
    }
    return `${environment.apiBaseUrl}${pathOrUrl}`;
  }

  getHealth(): Observable<ApiSchemas['HealthResponse']> {
    return this.http.get<ApiSchemas['HealthResponse']>(`${this.base}/health`);
  }

  getReadiness(): Observable<ApiSchemas['ReadinessResponse']> {
    return this.http.get<ApiSchemas['ReadinessResponse']>(`${this.base}/ready`);
  }

  getSystemGates(): Observable<SystemGatesResponse> {
    return this.http.get<SystemGatesResponse>(`${this.base}/system/gates`);
  }

  getMetricDictionary(): Observable<Record<string, unknown>[]> {
    return this.http.get<Record<string, unknown>[]>(`${this.base}/metrics/dictionary`);
  }

  getMe(): Observable<MeResponse> {
    return this.http.get<MeResponse>(`${this.base}/auth/me`);
  }

  switchDemoRole(payload: DemoRoleSwitch): Observable<Record<string, unknown>> {
    return this.http.post<Record<string, unknown>>(`${this.base}/auth/demo-role`, payload);
  }

  createShowcaseSession(): Observable<ApiSchemas['ShowcaseSessionOut']> {
    return this.http.post<ApiSchemas['ShowcaseSessionOut']>(`${this.base}/auth/showcase-session`, {});
  }

  listWorkspaces(limit = 50, offset = 0): Observable<WorkspaceOut[]> {
    const params = new HttpParams().set('limit', limit).set('offset', offset);
    return this.http.get<WorkspaceOut[]>(`${this.base}/workspaces`, { params });
  }

  createWorkspace(payload: WorkspaceCreate): Observable<WorkspaceCreateOut> {
    return this.http.post<WorkspaceCreateOut>(`${this.base}/workspaces`, payload);
  }

  seedDemoShowcase(): Observable<Record<string, string>> {
    return this.http.post<Record<string, string>>(`${this.base}/workspaces/demo-showcase`, {});
  }

  getWorkspaceOverview(workspaceId: string): Observable<Record<string, unknown>> {
    return this.http.get<Record<string, unknown>>(`${this.base}/workspaces/${workspaceId}/overview`);
  }

  deleteWorkspace(workspaceId: string): Observable<Record<string, unknown>> {
    return this.http.delete<Record<string, unknown>>(`${this.base}/workspaces/${workspaceId}`);
  }

  listMembers(workspaceId: string): Observable<ApiSchemas['MemberOut'][]> {
    return this.http.get<ApiSchemas['MemberOut'][]>(`${this.base}/workspaces/${workspaceId}/members`);
  }

  addMember(workspaceId: string, payload: MemberCreate): Observable<ApiSchemas['MemberOut']> {
    return this.http.post<ApiSchemas['MemberOut']>(`${this.base}/workspaces/${workspaceId}/members`, payload);
  }

  updateMemberRole(workspaceId: string, memberId: string, payload: MemberRoleUpdate): Observable<ApiSchemas['MemberOut']> {
    return this.http.patch<ApiSchemas['MemberOut']>(`${this.base}/workspaces/${workspaceId}/members/${memberId}`, payload);
  }

  removeMember(workspaceId: string, memberId: string): Observable<Record<string, unknown>> {
    return this.http.delete<Record<string, unknown>>(`${this.base}/workspaces/${workspaceId}/members/${memberId}`);
  }

  listAuditEvents(workspaceId: string): Observable<Record<string, unknown>[]> {
    return this.http.get<Record<string, unknown>[]>(`${this.base}/workspaces/${workspaceId}/audit-events`);
  }

  uploadDataset(
    workspaceId: string,
    file: File,
    options: { sourceLabel?: string; dataPeriodLabel?: string; isSynthetic?: boolean; idempotencyKey?: string } = {}
  ): Observable<DatasetUploadOut> {
    const form = new FormData();
    form.append('file', file);
    form.append('source_label', options.sourceLabel ?? 'Uploaded event log');
    form.append('data_period_label', options.dataPeriodLabel ?? '');
    form.append('is_synthetic', String(options.isSynthetic ?? false));
    let headers = new HttpHeaders();
    if (options.idempotencyKey) {
      headers = headers.set('Idempotency-Key', options.idempotencyKey);
    }
    return this.http.post<DatasetUploadOut>(`${this.base}/workspaces/${workspaceId}/datasets`, form, { headers });
  }

  uploadDatasetVersion(datasetId: string, file: File, idempotencyKey?: string): Observable<DatasetUploadOut> {
    const form = new FormData();
    form.append('file', file);
    let headers = new HttpHeaders();
    if (idempotencyKey) {
      headers = headers.set('Idempotency-Key', idempotencyKey);
    }
    return this.http.post<DatasetUploadOut>(`${this.base}/datasets/${datasetId}/versions`, form, { headers });
  }

  getDatasetPreview(datasetId: string): Observable<Record<string, unknown>> {
    return this.http.get<Record<string, unknown>>(`${this.base}/datasets/${datasetId}/preview`);
  }

  getDatasetReadiness(datasetId: string): Observable<DatasetReadinessOut> {
    return this.http.get<DatasetReadinessOut>(`${this.base}/datasets/${datasetId}/readiness`);
  }

  saveMapping(datasetId: string, payload: MappingInput, expectedVersion?: number): Observable<MappingSaveOut> {
    let headers = new HttpHeaders();
    if (expectedVersion !== undefined) {
      headers = headers.set('If-Match', `"${expectedVersion}"`);
    }
    return this.http.put<MappingSaveOut>(`${this.base}/datasets/${datasetId}/mapping`, payload, { headers });
  }

  deleteDataset(datasetId: string): Observable<Record<string, unknown>> {
    return this.http.delete<Record<string, unknown>>(`${this.base}/datasets/${datasetId}`);
  }

  createAnalysisRun(payload: AnalysisRunCreate, idempotencyKey?: string): Observable<AnalysisRunCreateOut> {
    let headers = new HttpHeaders();
    if (idempotencyKey) {
      headers = headers.set('Idempotency-Key', idempotencyKey);
    }
    return this.http.post<AnalysisRunCreateOut>(`${this.base}/analysis-runs`, payload, { headers });
  }

  getAnalysisRun(runId: string): Observable<AnalysisRunDetailOut> {
    return this.http.get<AnalysisRunDetailOut>(`${this.base}/analysis-runs/${runId}`);
  }

  cancelAnalysisRun(runId: string): Observable<Record<string, unknown>> {
    return this.http.post<Record<string, unknown>>(`${this.base}/analysis-runs/${runId}/cancel`, {});
  }

  retryAnalysisRun(runId: string): Observable<AnalysisRunCreateOut> {
    return this.http.post<AnalysisRunCreateOut>(`${this.base}/analysis-runs/${runId}/retry`, {});
  }

  recoverStaleRuns(workspaceId: string): Observable<Record<string, unknown>> {
    return this.http.post<Record<string, unknown>>(`${this.base}/workspaces/${workspaceId}/runs/recover-stale`, {});
  }

  getProcessMap(runId: string, filters: Record<string, string> = {}): Observable<Record<string, unknown>> {
    return this.http.get<Record<string, unknown>>(`${this.base}/analysis-runs/${runId}/process`, {
      params: this.toParams(filters),
    });
  }

  getRunMetrics(runId: string, filters: Record<string, string> = {}, includeCharts = true): Observable<Record<string, unknown>> {
    return this.http.get<Record<string, unknown>>(`${this.base}/analysis-runs/${runId}/metrics`, {
      params: this.toParams({ ...filters, include_charts: String(includeCharts) }),
    });
  }

  getVariants(runId: string, filters: Record<string, string> = {}, includeCases = true): Observable<Record<string, unknown>> {
    return this.http.get<Record<string, unknown>>(`${this.base}/analysis-runs/${runId}/variants`, {
      params: this.toParams({ ...filters, include_cases: String(includeCases) }),
    });
  }

  getCaseTimeline(runId: string, caseRef: string): Observable<Record<string, unknown>> {
    return this.http.get<Record<string, unknown>>(`${this.base}/analysis-runs/${runId}/cases/${caseRef}/timeline`);
  }

  getInvestigationCandidates(runId: string): Observable<Record<string, unknown>> {
    return this.http.get<Record<string, unknown>>(`${this.base}/analysis-runs/${runId}/investigation-candidates`);
  }

  runInvestigation(payload: InvestigationRequest): Observable<Record<string, unknown>> {
    return this.http.post<Record<string, unknown>>(`${this.base}/investigations`, payload);
  }

  listRunFindings(runId: string): Observable<Record<string, unknown>[]> {
    return this.http.get<Record<string, unknown>[]>(`${this.base}/analysis-runs/${runId}/findings`);
  }

  getFinding(findingId: string): Observable<Record<string, unknown>> {
    return this.http.get<Record<string, unknown>>(`${this.base}/findings/${findingId}`);
  }

  createFinding(payload: FindingCreate, idempotencyKey?: string): Observable<Record<string, unknown>> {
    let headers = new HttpHeaders();
    if (idempotencyKey) {
      headers = headers.set('Idempotency-Key', idempotencyKey);
    }
    return this.http.post<Record<string, unknown>>(`${this.base}/findings`, payload, { headers });
  }

  listActions(workspaceId: string, limit = 50, offset = 0): Observable<Record<string, unknown>[]> {
    const params = new HttpParams().set('limit', limit).set('offset', offset);
    return this.http.get<Record<string, unknown>[]>(`${this.base}/workspaces/${workspaceId}/improvement-actions`, { params });
  }

  createAction(payload: ImprovementActionCreate, idempotencyKey?: string): Observable<Record<string, unknown>> {
    let headers = new HttpHeaders();
    if (idempotencyKey) {
      headers = headers.set('Idempotency-Key', idempotencyKey);
    }
    return this.http.post<Record<string, unknown>>(`${this.base}/improvement-actions`, payload, { headers });
  }

  updateAction(actionId: string, payload: ImprovementActionUpdate, expectedVersion?: number): Observable<Record<string, unknown>> {
    let headers = new HttpHeaders();
    if (expectedVersion !== undefined) {
      headers = headers.set('If-Match', `"${expectedVersion}"`);
    }
    return this.http.patch<Record<string, unknown>>(`${this.base}/improvement-actions/${actionId}`, payload, { headers });
  }

  createInterventionReview(payload: InterventionReviewCreate, idempotencyKey?: string): Observable<Record<string, unknown>> {
    let headers = new HttpHeaders();
    if (idempotencyKey) {
      headers = headers.set('Idempotency-Key', idempotencyKey);
    }
    return this.http.post<Record<string, unknown>>(`${this.base}/intervention-reviews`, payload, { headers });
  }

  listReports(workspaceId: string): Observable<Record<string, unknown>[]> {
    return this.http.get<Record<string, unknown>[]>(`${this.base}/workspaces/${workspaceId}/reports`);
  }

  createReport(payload: ReportExportCreate, idempotencyKey?: string): Observable<ReportExportOut> {
    let headers = new HttpHeaders();
    if (idempotencyKey) {
      headers = headers.set('Idempotency-Key', idempotencyKey);
    }
    return this.http.post<ReportExportOut>(`${this.base}/reports`, payload, { headers });
  }

  downloadReportBlob(downloadUrl: string): Observable<Blob> {
    return this.http.get(this.resolveUrl(downloadUrl), { responseType: 'blob' });
  }

  getPrediction(runId: string): Observable<Record<string, unknown>> {
    return this.http.get<Record<string, unknown>>(`${this.base}/analysis-runs/${runId}/prediction`);
  }

  trainPrediction(payload: DelayRiskTrainRequest): Observable<Record<string, unknown>> {
    return this.http.post<Record<string, unknown>>(`${this.base}/prediction/train`, payload);
  }

  rollbackPrediction(modelId: string): Observable<Record<string, unknown>> {
    return this.http.post<Record<string, unknown>>(`${this.base}/prediction/${modelId}/rollback`, {});
  }

  runSimulation(payload: ScenarioRunRequest): Observable<Record<string, unknown>> {
    return this.http.post<Record<string, unknown>>(`${this.base}/simulation/run`, payload);
  }

  listSimulations(runId: string): Observable<Record<string, unknown>[]> {
    return this.http.get<Record<string, unknown>[]>(`${this.base}/analysis-runs/${runId}/simulations`);
  }

  listKnowledgeDocs(workspaceId: string): Observable<KnowledgeDocOut[]> {
    return this.http.get<KnowledgeDocOut[]>(`${this.base}/workspaces/${workspaceId}/knowledge-docs`);
  }

  createKnowledgeDoc(workspaceId: string, payload: KnowledgeDocCreate): Observable<KnowledgeDocOut> {
    return this.http.post<KnowledgeDocOut>(`${this.base}/workspaces/${workspaceId}/knowledge-docs`, payload);
  }

  approveKnowledgeDoc(docId: string): Observable<KnowledgeDocOut> {
    return this.http.post<KnowledgeDocOut>(`${this.base}/knowledge-docs/${docId}/approve`, {});
  }

  searchKnowledgeDocs(workspaceId: string, query: string): Observable<KnowledgeSearchHit[]> {
    const params = new HttpParams().set('q', query);
    return this.http.get<KnowledgeSearchHit[]>(`${this.base}/workspaces/${workspaceId}/knowledge-docs/search`, { params });
  }

  askProjectGuide(payload: RagChatRequest): Observable<RagChatResponse> {
    return this.http.post<RagChatResponse>(`${this.base}/assistant/ask`, payload);
  }

  getAiStatus(): Observable<AiStatusResponse> {
    return this.http.get<AiStatusResponse>(`${this.base}/ai/status`);
  }

  askAi(payload: AiAskRequest): Observable<AiAskResponse> {
    return this.http.post<AiAskResponse>(`${this.base}/ai/ask`, payload);
  }

  listAiThreads(workspaceId: string, runId?: string): Observable<AiThreadOut[]> {
    let params = new HttpParams().set('workspace_id', workspaceId);
    if (runId) {
      params = params.set('run_id', runId);
    }
    return this.http.get<AiThreadOut[]>(`${this.base}/ai/threads`, { params });
  }

  decideAiThread(
    threadId: string,
    payload: AiApprovalDecisionRequest,
    idempotencyKey?: string
  ): Observable<AiDecisionOut> {
    let headers = new HttpHeaders();
    if (idempotencyKey) {
      headers = headers.set('Idempotency-Key', idempotencyKey);
    }
    return this.http.post<AiDecisionOut>(`${this.base}/ai/threads/${threadId}/decision`, payload, { headers });
  }

  private toParams(obj: Record<string, string>): HttpParams {
    let params = new HttpParams();
    for (const [k, v] of Object.entries(obj)) {
      if (v) {
        params = params.set(k, v);
      }
    }
    return params;
  }
}
