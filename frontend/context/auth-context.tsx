"use client";

import React, {
  createContext,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";

import { apiRequest, type ApiRequestOptions } from "@/services/api";
import {
  fetchCurrentUser,
  getCsrfToken,
  loginRequest,
  logoutRequest,
  refreshSessionRequest,
  type LoginPayload,
} from "@/services/auth";
import type { ApiResult } from "@/types/api";
import type { AuthTokenData, AuthUser, UserRole } from "@/types/auth";

export interface AuthContextValue {
  user: AuthUser | null;
  role: UserRole | null;
  accessToken: string | null;
  csrfToken: string | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  error: string | null;
  login: (payload: LoginPayload) => Promise<ApiResult<AuthTokenData>>;
  logout: () => Promise<void>;
  refreshSession: () => Promise<string | null>;
  reloadUser: () => Promise<void>;
  authorizedRequest: <T>(
    endpoint: string,
    options?: ApiRequestOptions
  ) => Promise<ApiResult<T>>;
  clearSessionState: () => void;
  clearError: () => void;
}

export const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [accessToken, setAccessToken] = useState<string | null>(null);
  const [csrfToken, setCsrfToken] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const csrfTokenRef = useRef<string | null>(null);
  const accessTokenRef = useRef<string | null>(null);
  const refreshInFlightRef = useRef<Promise<string | null> | null>(null);

  const applyAuthenticatedSession = useCallback((data: AuthTokenData) => {
    accessTokenRef.current = data.access_token;
    csrfTokenRef.current = data.csrf_token;
    setAccessToken(data.access_token);
    setCsrfToken(data.csrf_token);
    setUser(data.user);
    setError(null);
  }, []);

  const clearSessionState = useCallback(() => {
    accessTokenRef.current = null;
    setAccessToken(null);
    setUser(null);
  }, []);

  const clearError = useCallback(() => {
    setError(null);
  }, []);

  const ensureCsrfToken = useCallback(async (): Promise<string | null> => {
    if (csrfTokenRef.current) {
      return csrfTokenRef.current;
    }
    const csrfResult = await getCsrfToken();
    if (csrfResult.ok && csrfResult.data?.csrf_token) {
      csrfTokenRef.current = csrfResult.data.csrf_token;
      setCsrfToken(csrfResult.data.csrf_token);
      return csrfResult.data.csrf_token;
    }
    return null;
  }, []);

  const refreshSession = useCallback(async (): Promise<string | null> => {
    if (refreshInFlightRef.current) {
      return refreshInFlightRef.current;
    }

    const promise = (async () => {
      const token = await ensureCsrfToken();
      if (!token) {
        clearSessionState();
        return null;
      }

      const result = await refreshSessionRequest(token);
      if (result.ok && result.data) {
        applyAuthenticatedSession(result.data);
        return result.data.access_token;
      }

      clearSessionState();
      if (result.statusCode === 401 && result.errorMessage?.includes("reuse")) {
        setError("Your session was invalidated for security. Please log in again.");
      }
      return null;
    })();

    refreshInFlightRef.current = promise;
    try {
      return await promise;
    } finally {
      refreshInFlightRef.current = null;
    }
  }, [applyAuthenticatedSession, clearSessionState, ensureCsrfToken]);

  useEffect(() => {
    let active = true;
    const bootstrapSession = async () => {
      try {
        await refreshSession();
      } finally {
        if (active) {
          setIsLoading(false);
        }
      }
    };
    void bootstrapSession();
    return () => {
      active = false;
    };
  }, [refreshSession]);

  const login = useCallback(
    async (payload: LoginPayload): Promise<ApiResult<AuthTokenData>> => {
      setError(null);
      const result = await loginRequest(payload);
      if (result.ok && result.data) {
        applyAuthenticatedSession(result.data);
        return result;
      }
      setError(result.errorMessage || "Unable to sign in.");
      return result;
    },
    [applyAuthenticatedSession]
  );

  const logout = useCallback(async () => {
    const token = await ensureCsrfToken();
    await logoutRequest(token);
    csrfTokenRef.current = null;
    setCsrfToken(null);
    clearSessionState();
    setError(null);
  }, [clearSessionState, ensureCsrfToken]);

  const reloadUser = useCallback(async () => {
    const token = accessTokenRef.current;
    if (!token) {
      return;
    }
    const res = await fetchCurrentUser(token);
    if (res.ok && res.data) {
      setUser(res.data);
      return;
    }
    if (res.statusCode === 401) {
      const nextToken = await refreshSession();
      if (nextToken) {
        const retry = await fetchCurrentUser(nextToken);
        if (retry.ok && retry.data) {
          setUser(retry.data);
        }
      }
    }
  }, [refreshSession]);

  const authorizedRequest = useCallback(
    async <T,>(
      endpoint: string,
      options: ApiRequestOptions = {}
    ): Promise<ApiResult<T>> => {
      let token = accessTokenRef.current;
      if (!token) {
        token = await refreshSession();
      }
      if (!token) {
        return {
          ok: false,
          errorKind: "http",
          statusCode: 401,
          errorMessage: "Authentication required.",
        };
      }

      const first = await apiRequest<T>(endpoint, {
        ...options,
        accessToken: token,
      });

      if (first.statusCode === 401) {
        const refreshed = await refreshSession();
        if (!refreshed) {
          return first;
        }
        return apiRequest<T>(endpoint, {
          ...options,
          accessToken: refreshed,
        });
      }

      return first;
    },
    [refreshSession]
  );

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      role: user?.role ?? null,
      accessToken,
      csrfToken,
      isAuthenticated: Boolean(user && accessToken),
      isLoading,
      error,
      login,
      logout,
      refreshSession,
      reloadUser,
      authorizedRequest,
      clearSessionState,
      clearError,
    }),
    [
      user,
      accessToken,
      csrfToken,
      isLoading,
      error,
      login,
      logout,
      refreshSession,
      reloadUser,
      authorizedRequest,
      clearSessionState,
      clearError,
    ]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
