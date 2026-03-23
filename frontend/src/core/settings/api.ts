import { apiClient } from "@/api/client";

export async function exportData() {
  const { data } = await apiClient.get("/auth/export");
  return data;
}

export async function deleteAccount(): Promise<void> {
  await apiClient.post("/auth/delete-account");
}

export async function cancelDeletion(): Promise<void> {
  await apiClient.post("/auth/cancel-deletion");
}

export async function updateProfile(payload: { newsletter_opt_in: boolean }) {
  const { data } = await apiClient.patch("/auth/profile", payload);
  return data;
}
