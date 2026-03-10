import { adminApiClient } from './adminApiClient'
import type { AdminRechargeRecordListResponse } from '../types/admin'

class AdminRechargeRecordService {
  async getRechargeRecords(params?: { 
    page?: number; 
    limit?: number; 
    email?: string;
    start_time?: string;
    end_time?: string;
  }): Promise<AdminRechargeRecordListResponse> {
    const query = new URLSearchParams()
    if (params?.page) query.append('page', String(params.page))
    if (params?.limit) query.append('limit', String(params.limit))
    if (params?.email) query.append('email', params.email)
    if (params?.start_time) query.append('start_time', params.start_time)
    if (params?.end_time) query.append('end_time', params.end_time)
    const endpoint = `/admin/recharge-records${query.toString() ? `?${query.toString()}` : ''}`
    return adminApiClient.get<AdminRechargeRecordListResponse>(endpoint)
  }
}

export const adminRechargeRecordService = new AdminRechargeRecordService()
