export interface HealthStatus {
  status: string;
  app_name: string;
  environment: string;
  database_dialect: string;
}

export interface ApiErrorBody {
  detail: string;
}
