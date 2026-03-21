/**
 * Bridge file: re-exports OpenAPI-generated types with stable frontend names.
 *
 * All API types consumed by the frontend should be imported from "@/api/types".
 * Frontend-only types (TabId, UI helpers, diagram types...) stay in their
 * respective module types.ts files.
 */
import type { components } from "./types.generated";

// ---------------------------------------------------------------------------
// Shared (auth / users)
// ---------------------------------------------------------------------------
export type UserResponse = components["schemas"]["UserResponse"];
export type LoginResponse = components["schemas"]["LoginResponse"];

// ---------------------------------------------------------------------------
// Discovery Engine
// ---------------------------------------------------------------------------
export type POIStatus = components["schemas"]["POIStatus"];
export type RulePriority = components["schemas"]["RulePriority"];
export type RuleCondition = components["schemas"]["RuleConditionSchema"];
export type RuleCreate = components["schemas"]["DiscoveryRuleCreate"];
export type RuleUpdate = components["schemas"]["DiscoveryRuleUpdate"];
export type ScanRequest = components["schemas"]["ScanRequest"];
export type StatusUpdateRequest = components["schemas"]["StatusUpdateRequest"];
export type ExternalMatch = components["schemas"]["ExternalMatchResponse"];
export type RuleResponse = components["schemas"]["DiscoveryRuleResponse"];
export type POIResponse = components["schemas"]["POIResponse"];
export type POIListResponse = components["schemas"]["POIListResponse"];
export type ScanResponse = components["schemas"]["ScanResponse"];
export type StatsResponse = components["schemas"]["POIStatsResponse"];
export type InterpretResponse = components["schemas"]["InterpretResponse"];
export type BatchPOIItem = components["schemas"]["BatchPOIItem"];
export type BatchCreateResponse = components["schemas"]["BatchCreateResponse"];

// ---------------------------------------------------------------------------
// Launch Risk
// ---------------------------------------------------------------------------
export type RiskAssessmentRequest = components["schemas"]["RiskAssessmentRequest"];
export type RiskFactors = components["schemas"]["RiskFactorsSchema"];
export type HighRiskObject = components["schemas"]["HighRiskObjectSchema"];
export type LaunchSite = components["schemas"]["LaunchSiteSchema"];
export type TargetOrbit = components["schemas"]["TargetOrbitSchema"];
export type Recommendation = components["schemas"]["RecommendationSchema"];
export type OptimalWindowSchema = components["schemas"]["OptimalWindowSchema"];
export type DensityAnalysisSchema = components["schemas"]["DensityAnalysisSchema"];
export type CelestrakStatusSchema = components["schemas"]["CelestrakStatusSchema"];
export type SpaceTrackStatusSchema = components["schemas"]["SpaceTrackStatusSchema"];
export type RiskAssessmentResponse = components["schemas"]["RiskAssessmentResponse"];
export type LaunchSitesResponse = components["schemas"]["LaunchSitesResponse"];
export type TargetOrbitsResponse = components["schemas"]["TargetOrbitsResponse"];
export type AssessmentDetailResponse = components["schemas"]["AssessmentDetailResponse"];
export type AssessmentHistoryItem = components["schemas"]["AssessmentHistoryItem"];
export type AssessmentHistoryResponse = components["schemas"]["AssessmentHistoryResponse"];
export type DataSourcesStatusResponse = components["schemas"]["DataSourcesStatusResponse"];

// ---------------------------------------------------------------------------
// Cosmic Queries
// ---------------------------------------------------------------------------
export type AnomalyRequest = components["schemas"]["AnomalyRequest"];
export type SavedQueryCreate = components["schemas"]["SavedQueryCreate"];
export type QueryResponse = components["schemas"]["QueryResponse"];
export type ObjectResolveResponse = components["schemas"]["ObjectResolveResponse"];
export type AnomalyResponse = components["schemas"]["AnomalyResponse"];
export type InterpretAnomalyResponse = components["schemas"]["InterpretAnomalyResponse"];
export type LLMStatusResponse = components["schemas"]["LLMStatusResponse"];
export type QueryHistoryEntry = components["schemas"]["QueryHistoryResponse"];
export type SavedQueryEntry = components["schemas"]["SavedQueryResponse"];
export type InterpretQueryRequest = components["schemas"]["InterpretQueryRequest"];
export type InterpretQueryResponse = components["schemas"]["InterpretQueryResponse"];
export type SEDMagnitude = components["schemas"]["SEDMagnitude"];
export type SEDRequest = components["schemas"]["SEDRequest"];
export type SEDResponse = components["schemas"]["SEDResponse"];
export type CatalogInfoSchema = components["schemas"]["CatalogInfoSchema"];
export type CatalogsResponse = components["schemas"]["CatalogsResponse"];

// ---------------------------------------------------------------------------
// Globe 3D
// ---------------------------------------------------------------------------
export type CameraPosition = components["schemas"]["CameraPosition"];
export type CZMLGenerateRequest = components["schemas"]["CZMLGenerateRequest"];
export type TrackedObjectCreate = components["schemas"]["TrackedObjectCreate"];
export type TrackedObjectUpdate = components["schemas"]["TrackedObjectUpdate"];
export type SavedViewCreate = components["schemas"]["SavedViewCreate"];
export type SavedViewUpdate = components["schemas"]["SavedViewUpdate"];
export type CZMLResponse = components["schemas"]["CZMLResponse"];
export type OrbitalInfoResponse = components["schemas"]["OrbitalInfoResponse"];
export type TrackedObjectResponse = components["schemas"]["TrackedObjectResponse"];
export type SavedViewResponse = components["schemas"]["SavedViewResponse"];
export type GroundTrackPoint = components["schemas"]["GroundTrackPoint"];
export type GroundTrackResponse = components["schemas"]["GroundTrackResponse"];
export type VisibilityParams = components["schemas"]["VisibilityParams"];
export type VisibilityResponse = components["schemas"]["VisibilityResponse"];

// ---------------------------------------------------------------------------
// Formulas
// ---------------------------------------------------------------------------
export type FormulaResponse = components["schemas"]["FormulaResponse"];
export type FormulaListResponse = components["schemas"]["FormulaListResponse"];
export type UserFormulaOverrideResponse = components["schemas"]["UserFormulaOverrideResponse"];
export type FormulaVersionResponse = components["schemas"]["FormulaVersionResponse"];
export type FormulaVersionListResponse = components["schemas"]["FormulaVersionListResponse"];
export type FormulaUpdateRequest = components["schemas"]["FormulaUpdateRequest"];
export type FormulaPreviewRequest = components["schemas"]["FormulaPreviewRequest"];
export type FormulaPreviewResponse = components["schemas"]["FormulaPreviewResponse"];

// ---------------------------------------------------------------------------
// Admin
// ---------------------------------------------------------------------------
export type PipelineRunResponse = components["schemas"]["PipelineRunResponse"];
export type PipelineJobStatusResponse = components["schemas"]["PipelineJobStatusResponse"];
export type PipelineHistoryResponse = components["schemas"]["PipelineHistoryResponse"];
export type DataSourceHealthResponse = components["schemas"]["DataSourceHealthResponse"];
export type CacheStatsResponse = components["schemas"]["CacheStatsResponse"];
export type UserListResponse = components["schemas"]["UserListResponse"];
export type ModuleUsageResponse = components["schemas"]["ModuleUsageResponse"];
export type PendingDeletionsResponse = components["schemas"]["PendingDeletionsResponse"];
