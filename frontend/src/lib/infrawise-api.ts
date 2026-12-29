
/* =========================================================
   INFRAWISE — SHARED BACKEND API CLIENT
   Next.js Server Component compatible
========================================================= */

const DEFAULT_API_BASE_URL = "http://127.0.0.1:8000";
const REQUEST_TIMEOUT_MS = 15_000;

function getApiBaseUrl(): string {
  const configuredUrl = process.env.INFRAWISE_API_BASE_URL;

  return (configuredUrl || DEFAULT_API_BASE_URL).replace(/\/+$/, "");
}

/* =========================================================
   API ERROR
========================================================= */

export class InfrawiseApiError extends Error {
  status: number;
  retryAfterSeconds?: number;
  details?: unknown;

  constructor(
    message: string,
    status: number,
    retryAfterSeconds?: number,
    details?: unknown
  ) {
    super(message);

    this.name = "InfrawiseApiError";
    this.status = status;
    this.retryAfterSeconds = retryAfterSeconds;
    this.details = details;
  }
}

/* =========================================================
   SHARED RESPONSE TYPES
========================================================= */

export type ApiRecord = Record<string, unknown>;

export interface TableResponse<T = ApiRecord> {
  dataset?: string;
  domain?: string;
  category?: string;
  forecast_type?: string;
  description?: string;
  file_name?: string;
  dataset_id?: string;
  total_rows: number;
  returned_rows: number;
  limit?: number;
  offset?: number;
  columns: string[];
  records: T[];
  methodological_notes?: string[];
}

export interface HealthResponse {
  status: string;
  platform: string;
  timestamp?: string;
}

export interface PlatformInfoResponse {
  platform: string;
  version: string;
  description?: string;
  api_documentation?: string;
  registered_api_groups?: number;
  rate_limit_per_minute?: number;
  cors_origins?: string[];
  security_headers_enabled?: boolean;
}

export interface Dataset {
  dataset_id: string;
  dataset_name: string;
  domain?: string;
  format?: string;
  file_size_bytes?: number;
}

export interface DatasetCatalogResponse {
  total: number;
  limit: number;
  offset: number;
  count: number;
  datasets: Dataset[];
}

export interface DataQualityCatalogResponse {
  json_reports?: unknown[];
  csv_reports?: unknown[];
  total_registered?: number;
  [key: string]: unknown;
}

export interface Source {
  source_id: string;
  name: string;
  organisation?: string;
  scope?: string;
  categories?: string[];
  source_url?: string;
  access_method?: string;
  status?: string;
}

export interface SourceRegistryResponse {
  scope?: string;
  total_sources: number;
  sources: Source[];
}

/* =========================================================
   CORE FETCH FUNCTION
========================================================= */

export async function infrawiseFetch<T>(
  endpoint: string,
  options: RequestInit = {}
): Promise<T> {
  const baseUrl = getApiBaseUrl();
  const url = `${baseUrl}${endpoint.startsWith("/") ? endpoint : `/${endpoint}`}`;

  let response: Response;

  try {
    response = await fetch(url, {
      ...options,
      cache: "no-store",
      signal: options.signal ?? AbortSignal.timeout(REQUEST_TIMEOUT_MS),
      headers: {
        Accept: "application/json",
        ...options.headers,
      },
    });
  } catch (error) {
    if (error instanceof Error && error.name === "TimeoutError") {
      throw new InfrawiseApiError(
        "The INFRAWISE backend request timed out.",
        408
      );
    }

    throw new InfrawiseApiError(
      "Unable to connect to the INFRAWISE backend. Check whether FastAPI is running.",
      503,
      undefined,
      error instanceof Error ? error.message : error
    );
  }

  const responseText = await response.text();

  let responseData: unknown = null;

  if (responseText) {
    try {
      responseData = JSON.parse(responseText);
    } catch {
      responseData = responseText;
    }
  }

  if (!response.ok) {
    const errorData =
      typeof responseData === "object" && responseData !== null
        ? (responseData as Record<string, unknown>)
        : {};

    const message =
      typeof errorData.detail === "string"
        ? errorData.detail
        : typeof errorData.message === "string"
          ? errorData.message
          : `INFRAWISE API request failed with HTTP ${response.status}.`;

    const retryHeader = response.headers.get("Retry-After");
    const retryBody = errorData.retry_after_seconds;

    const retryAfterSeconds =
      typeof retryBody === "number"
        ? retryBody
        : retryHeader && Number.isFinite(Number(retryHeader))
          ? Number(retryHeader)
          : undefined;

    throw new InfrawiseApiError(
      message,
      response.status,
      retryAfterSeconds,
      responseData
    );
  }

  return responseData as T;
}

/* =========================================================
   HEALTH & PLATFORM
========================================================= */

export function getPlatformHealth() {
  return infrawiseFetch<HealthResponse>("/api/health");
}

export function getPlatformInfo() {
  return infrawiseFetch<PlatformInfoResponse>("/api/info");
}

/* =========================================================
   DATA CATALOGS
========================================================= */

export function getDatasetCatalog(limit = 100, offset = 0) {
  const params = new URLSearchParams({
    limit: String(limit),
    offset: String(offset),
  });

  return infrawiseFetch<DatasetCatalogResponse>(
    `/api/datasets/?${params.toString()}`
  );
}

export function getDataQualityCatalog() {
  return infrawiseFetch<DataQualityCatalogResponse>(
    "/api/data-quality/catalog"
  );
}

export function getSourceRegistry() {
  return infrawiseFetch<SourceRegistryResponse>(
    "/api/sources/registry"
  );
}

/* =========================================================
   ANALYTICS
========================================================= */

export function getAnnualDemand() {
  return infrawiseFetch<TableResponse>(
    "/api/analytics/india/demand/annual"
  );
}

export function getSupplyForecast() {
  return infrawiseFetch<TableResponse>(
    "/api/forecasting/supply/forecast"
  );
}

export function getAnnualRiskSummary() {
  return infrawiseFetch<TableResponse>(
    "/api/risk/annual_summary"
  );
}

export function getAnnualReliabilitySummary() {
  return infrawiseFetch<TableResponse>(
    "/api/reliability/annual_summary"
  );
}

export function getRenewableCapacityGeneration() {
  return infrawiseFetch<TableResponse>(
    "/api/renewable/india_capacity_generation"
  );
}

export function getAnomalySummary() {
  return infrawiseFetch<TableResponse>(
    "/api/anomalies/detection_summary"
  );
}

export function getRegionalSummary() {
  return infrawiseFetch<TableResponse>(
    "/api/geospatial/india_region_summary"
  );
}
