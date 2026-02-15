export interface UserResponse {
  id: string;
  email: string;
  role: "user" | "premium" | "admin";
  is_active: boolean;
  created_at: string;
  consented_at: string | null;
  newsletter_opt_in: boolean;
  deletion_requested_at: string | null;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: "bearer";
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface RegisterRequest {
  email: string;
  password: string;
  consent: boolean;
  newsletter_opt_in: boolean;
}

export interface RefreshRequest {
  refresh_token: string;
}

export interface ApiError {
  detail: string;
}
