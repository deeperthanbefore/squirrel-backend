import { adminApiClient } from './adminApiClient'
import type { AdminUserStatisticsListResponse } from '../types/admin'

class AdminUserStatisticsService {
  async getUserStatistics(params?: { page?: number; limit?: number; email?: string }): Promise<AdminUserStatisticsListResponse> {
    const query = new URLSearchParams()
    if (params?.page) query.append('page', String(params.page))
    if (params?.limit) query.append('limit', String(params.limit))
    if (params?.email) query.append('email', params.email)
    const endpoint = `/admin/user-statistics${query.toString() ? `?${query.toString()}` : ''}`
    return adminApiClient.get<AdminUserStatisticsListResponse>(endpoint)
  }
}

export const adminUserStatisticsService = new AdminUserStatisticsService()
