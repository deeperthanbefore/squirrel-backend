import { adminApiClient } from './adminApiClient';
import type { AdminUserListResponse, AdminUserBalanceItem, TeamDetailListResponse } from '../types/admin';

class AdminUserService {
  async getUsers(params?: { page?: number; limit?: number; email?: string; referrer_email?: string; nickname?: string }): Promise<AdminUserListResponse> {
    const query = new URLSearchParams();
    if (params?.page) query.append('page', String(params.page));
    if (params?.limit) query.append('limit', String(params.limit));
    if (params?.email) query.append('email', params.email);
    if (params?.referrer_email) query.append('referrer_email', params.referrer_email);
    if (params?.nickname) query.append('nickname', params.nickname);
    const endpoint = `/admin/users${query.toString() ? `?${query.toString()}` : ''}`;
    return adminApiClient.get<AdminUserListResponse>(endpoint);
  }

  async getUserBalances(userId: number): Promise<AdminUserBalanceItem[]> {
    const resp = await adminApiClient.get<{ items: AdminUserBalanceItem[] }>(`/admin/users/${userId}/balances`);
    return resp.items;
  }

  async updateUser(userId: number, data: { rebate_ratio?: number; rebate_ratio_type?: number; enable_status?: number }): Promise<void> {
    return adminApiClient.put(`/admin/users/${userId}`, data);
  }

  async getTeamDetails(userId: number, page: number = 1, limit: number = 10): Promise<TeamDetailListResponse> {
    return adminApiClient.get<TeamDetailListResponse>(`/admin/users/${userId}/team-details?page=${page}&limit=${limit}`);
  }

  async adjustUserBalance(userId: number, data: { operation_type: number; amount: string; remark?: string }): Promise<void> {
    return adminApiClient.post(`/admin/users/${userId}/balance`, data);
  }
}

export const adminUserService = new AdminUserService();
