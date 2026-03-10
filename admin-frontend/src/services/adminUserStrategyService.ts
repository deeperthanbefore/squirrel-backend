import { adminApiClient } from './adminApiClient';
import type { AdminUserStrategyListResponse } from '../types/admin';

class AdminUserStrategyService {
  async getUserStrategies(params?: {
    page?: number;
    limit?: number;
    email?: string;
    averaging_down_status?: number;
    strategy_status?: number;
    delete_status?: number;
    start_time?: string;
    end_time?: string;
  }): Promise<AdminUserStrategyListResponse> {
    const queryParams = new URLSearchParams();
    if (params) {
      if (params.page) queryParams.append('page', params.page.toString());
      if (params.limit) queryParams.append('limit', params.limit.toString());
      if (params.email) queryParams.append('email', params.email);
      if (params.averaging_down_status !== undefined) queryParams.append('averaging_down_status', params.averaging_down_status.toString());
      if (params.strategy_status !== undefined) queryParams.append('strategy_status', params.strategy_status.toString());
      if (params.delete_status !== undefined) queryParams.append('delete_status', params.delete_status.toString());
      if (params.start_time) queryParams.append('start_time', params.start_time);
      if (params.end_time) queryParams.append('end_time', params.end_time);
    }
    return adminApiClient.get<AdminUserStrategyListResponse>(`/admin/user-strategies?${queryParams.toString()}`);
  }
}

export const adminUserStrategyService = new AdminUserStrategyService();
