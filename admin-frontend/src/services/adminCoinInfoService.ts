
import { adminApiClient } from './adminApiClient';
import type {
  AdminCoinInfoListResponse,
  AdminCoinInfoItem,
  CreateUpdateCoinInfoRequest,
} from '../types/admin';

class AdminCoinInfoService {
  /**
   * 获取币种列表
   */
  async getList(params?: {
    page?: number;
    page_size?: number;
    name?: string;
    platform_type?: number;
  }): Promise<AdminCoinInfoListResponse> {
    const query = new URLSearchParams();
    if (params?.page) query.append('page', String(params.page));
    if (params?.page_size) query.append('page_size', String(params.page_size));
    if (params?.name) query.append('name', params.name);
    if (params?.platform_type !== undefined) query.append('platform_type', String(params.platform_type));
    
    return adminApiClient.get<AdminCoinInfoListResponse>(`/admin/coin-info?${query.toString()}`);
  }

  /**
   * 创建币种
   */
  async create(data: CreateUpdateCoinInfoRequest): Promise<AdminCoinInfoItem> {
    return adminApiClient.post<AdminCoinInfoItem>('/admin/coin-info', data);
  }

  /**
   * 更新币种
   */
  async update(id: number, data: Partial<CreateUpdateCoinInfoRequest>): Promise<AdminCoinInfoItem> {
    return adminApiClient.put<AdminCoinInfoItem>(`/admin/coin-info/${id}`, data);
  }

  /**
   * 删除币种
   */
  async delete(id: number): Promise<void> {
    return adminApiClient.delete(`/admin/coin-info/${id}`);
  }
}

export const adminCoinInfoService = new AdminCoinInfoService();
