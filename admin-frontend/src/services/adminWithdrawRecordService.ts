import { adminApiClient } from './adminApiClient'
import type { AdminWithdrawRecordListResponse } from '../types/admin'

class AdminWithdrawRecordService {
  async getWithdrawRecords(params?: { page?: number; limit?: number; email?: string; audit_status?: number; start_time?: string; end_time?: string }): Promise<AdminWithdrawRecordListResponse> {
    const query = new URLSearchParams()
    if (params?.page) query.append('page', String(params.page))
    if (params?.limit) query.append('limit', String(params.limit))
    if (params?.email) query.append('email', params.email)
    if (params?.audit_status !== undefined) query.append('audit_status', String(params.audit_status))
    if (params?.start_time) query.append('start_time', params.start_time)
    if (params?.end_time) query.append('end_time', params.end_time)
    const endpoint = `/admin/withdraw-records${query.toString() ? `?${query.toString()}` : ''}`
    return adminApiClient.get<AdminWithdrawRecordListResponse>(endpoint)
  }
}

export const adminWithdrawRecordService = new AdminWithdrawRecordService()
