import axios from "axios";

const apiBaseUrl = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api/v1";

export const api = axios.create({
  baseURL: apiBaseUrl,
  timeout: 15000,
});

export function setAuthToken(token: string | null): void {
  if (token) {
    api.defaults.headers.common.Authorization = `Bearer ${token}`;
    return;
  }
  delete api.defaults.headers.common.Authorization;
}

export type AuthUser = {
  username: string;
  role: "employee" | "manager" | "admin";
};

export async function registerUser(input: {
  username: string;
  password: string;
  role: AuthUser["role"];
}): Promise<void> {
  await api.post("/auth/register", input);
}

export async function loginUser(input: {
  username: string;
  password: string;
}): Promise<string> {
  const body = new URLSearchParams();
  body.set("username", input.username);
  body.set("password", input.password);
  const response = await api.post<{ access_token: string }>("/auth/token", body, {
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
  });
  return response.data.access_token;
}

export async function getMe(): Promise<AuthUser> {
  const response = await api.get<AuthUser>("/auth/me");
  return response.data;
}

export async function clockIn(employeeId: string): Promise<void> {
  await api.post("/time/clock-in", { employee_id: employeeId });
}

export async function clockOut(employeeId: string): Promise<void> {
  await api.post("/time/clock-out", { employee_id: employeeId });
}

export async function createSchedule(input: { location: string; shift: string }): Promise<void> {
  await api.post("/schedules/", input);
}

export async function getPayrollPreview(period: string): Promise<{
  period: string;
  employees: Array<{ employee_id: string; hours: number; gross_estimate: number }>;
}> {
  const response = await api.get("/payroll/preview", { params: { period } });
  return response.data;
}

export type ScheduleRecord = {
  id: number;
  location: string;
  shift: string;
  created_by: string;
  created_at: string | null;
};

export async function getSchedules(): Promise<{ schedules: ScheduleRecord[] }> {
  const response = await api.get<{ schedules: ScheduleRecord[] }>("/schedules/");
  return response.data;
}

export type TimeEntryRecord = {
  id: number;
  employee_id: string;
  clock_in: string | null;
  clock_out: string | null;
  approved: boolean;
};

export async function getMyTimeEntries(): Promise<{ entries: TimeEntryRecord[] }> {
  const response = await api.get<{ entries: TimeEntryRecord[] }>("/time/me");
  return response.data;
}

export async function getPendingTimeEntries(): Promise<{ entries: TimeEntryRecord[] }> {
  const response = await api.get<{ entries: TimeEntryRecord[] }>("/time/pending");
  return response.data;
}

export async function approveTimeEntry(entryId: number): Promise<void> {
  await api.post(`/time/${entryId}/approve`);
}

export async function rejectTimeEntry(entryId: number): Promise<void> {
  await api.post(`/time/${entryId}/reject`);
}

export async function requestPasswordReset(username: string): Promise<{ accepted: boolean; reset_token: string | null }> {
  const response = await api.post<{ accepted: boolean; reset_token: string | null }>("/auth/password-reset/request", { username });
  return response.data;
}

export async function confirmPasswordReset(input: {
  username: string;
  token: string;
  new_password: string;
}): Promise<void> {
  await api.post("/auth/password-reset/confirm", input);
}
