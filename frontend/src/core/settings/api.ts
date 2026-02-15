import { useMutation } from "@tanstack/react-query";
import { apiClient } from "@/api/client";

export function useExportData() {
  return useMutation({
    mutationFn: async () => {
      const { data } = await apiClient.get("/auth/export");
      return data;
    },
  });
}

export function useDeleteAccount() {
  return useMutation({
    mutationFn: async () => {
      await apiClient.post("/auth/delete-account");
    },
  });
}

export function useCancelDeletion() {
  return useMutation({
    mutationFn: async () => {
      await apiClient.post("/auth/cancel-deletion");
    },
  });
}

export function useUpdateProfile() {
  return useMutation({
    mutationFn: async (payload: { newsletter_opt_in: boolean }) => {
      const { data } = await apiClient.patch("/auth/profile", payload);
      return data;
    },
  });
}
