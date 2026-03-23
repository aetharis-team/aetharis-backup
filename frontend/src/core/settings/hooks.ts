import { useMutation } from "@tanstack/react-query";
import { exportData, deleteAccount, cancelDeletion, updateProfile } from "./api";

export function useExportData() {
  return useMutation({
    mutationFn: exportData,
    meta: { handlesError: true },
  });
}

export function useDeleteAccount() {
  return useMutation({
    mutationFn: deleteAccount,
    meta: { handlesError: true },
  });
}

export function useCancelDeletion() {
  return useMutation({
    mutationFn: cancelDeletion,
    meta: { handlesError: true },
  });
}

export function useUpdateProfile() {
  return useMutation({
    mutationFn: (payload: { newsletter_opt_in: boolean }) => updateProfile(payload),
    meta: { handlesError: true },
  });
}
