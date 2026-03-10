/**
 * 管理员认证服务
 * 处理管理员登录、Token 刷新和管理员信息获取
 */

import { adminApiClient } from './adminApiClient';
import type { AdminInfo, AdminLoginRequest, AdminLoginResponse, AdminTokenRefreshResponse, ChangePasswordRequest } from '../types/admin';

/**
 * 管理员认证服务类
 */
class AdminAuthService {

  /**
   * 管理员登录
   * @param request 登录请求参数
   * @returns 登录响应，包含 Token 和管理员信息
   */
  async login(request: AdminLoginRequest): Promise<AdminLoginResponse> {
    const response = await adminApiClient.post<AdminLoginResponse>(
      '/admin/auth/login',
      request,
      { skipAuth: true }
    );

    // 保存管理员 Token
    adminApiClient.saveToken(response.access_token, response.expires_in);

    return response;
  }

  /**
   * 刷新管理员 Token
   * @returns 新的 Token 信息
   */
  async refreshToken(): Promise<AdminTokenRefreshResponse> {
    const response = await adminApiClient.post<AdminTokenRefreshResponse>(
      '/admin/auth/refresh',
      undefined,
      { skipRefresh: true }
    );

    // 保存新 Token
    adminApiClient.saveToken(response.access_token, response.expires_in);

    return response;
  }

  /**
   * 获取当前管理员信息
   * @returns 当前管理员信息
   */
  async getCurrentAdmin(): Promise<AdminInfo> {
    return adminApiClient.get<AdminInfo>('/admin/auth/me');
  }

  /**
   * 修改管理员密码
   */
  async changePassword(request: ChangePasswordRequest): Promise<void> {
    await adminApiClient.post('/admin/auth/change-password', request);
  }

  /**
   * 管理员登出
   * 清除本地存储的管理员 Token
   */
  logout(): void {
    adminApiClient.clearToken();
  }

  /**
   * 检查管理员是否已登录
   * @returns 是否存在有效的管理员 Token
   */
  isAuthenticated(): boolean {
    return adminApiClient.getToken() !== null;
  }
}

// 导出单例实例
export const adminAuthService = new AdminAuthService();
