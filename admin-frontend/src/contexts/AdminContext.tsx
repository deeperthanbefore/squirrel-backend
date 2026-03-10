import React, { createContext, useState, useEffect, useCallback } from 'react';
import type { ReactNode } from 'react';
import type { AdminState, AdminContextValue } from '../types/admin';
import { adminAuthService } from '../services/adminAuthService';
import { AdminApiError } from '../services/adminApiClient';

/**
 * 初始管理员状态
 */
const initialState: AdminState = {
  admin: null,
  isAuthenticated: false,
  isLoading: false,
  error: null,
};

/**
 * 创建管理员上下文
 * 与主用户上下文（WalletContext）完全隔离
 */
export const AdminContext = createContext<AdminContextValue | undefined>(undefined);

/**
 * AdminProvider 组件属性
 */
interface AdminProviderProps {
  children: ReactNode;
}

/**
 * AdminProvider 组件
 * 提供全局管理员认证状态管理
 * 与主用户界面的认证状态完全隔离
 */
export const AdminProvider: React.FC<AdminProviderProps> = ({ children }) => {
  const [state, setState] = useState<AdminState>(initialState);

  /**
   * 管理员登录（用户名+密码）
   */
  const login = useCallback(async (username: string, password: string) => {
    setState(prev => ({
      ...prev,
      isLoading: true,
      error: null,
    }));

    try {
      const response = await adminAuthService.login({
        username,
        password,
      });

      setState({
        admin: response.admin,
        isAuthenticated: true,
        isLoading: false,
        error: null,
      });
    } catch (error) {
      let errorMessage = '登录失败，请重试';
      
      if (error instanceof AdminApiError) {
        if (error.type === 'FORBIDDEN') {
          errorMessage = '管理员账户已被禁用';
        } else {
          errorMessage = error.message;
        }
      }

      setState(prev => ({
        ...prev,
        isLoading: false,
        error: errorMessage,
      }));

      throw error;
    }
  }, []);

  /**
   * 管理员登出
   * 清除管理员会话并重置状态
   */
  const logout = useCallback(() => {
    adminAuthService.logout();
    setState(initialState);
  }, []);

  /**
   * 清除错误信息
   */
  const clearError = useCallback(() => {
    setState(prev => ({
      ...prev,
      error: null,
    }));
  }, []);

  /**
   * 刷新管理员信息
   */
  const refreshAdmin = useCallback(async () => {
    if (!adminAuthService.isAuthenticated()) {
      return;
    }

    setState(prev => ({
      ...prev,
      isLoading: true,
    }));

    try {
      const admin = await adminAuthService.getCurrentAdmin();
      setState(prev => ({
        ...prev,
        admin,
        isAuthenticated: true,
        isLoading: false,
      }));
    } catch (error) {
      // Token 无效，清除状态
      if (error instanceof AdminApiError && error.type === 'UNAUTHORIZED') {
        adminAuthService.logout();
        setState(initialState);
      } else {
        setState(prev => ({
          ...prev,
          isLoading: false,
          error: error instanceof Error ? error.message : '获取管理员信息失败',
        }));
      }
    }
  }, []);

  /**
   * 恢复管理员认证状态
   * 在组件挂载时执行
   */
  useEffect(() => {
    const restoreAuth = async () => {
      // 检查是否有存储的管理员 Token
      if (!adminAuthService.isAuthenticated()) {
        return;
      }

      setState(prev => ({
        ...prev,
        isLoading: true,
      }));

      try {
        // 尝试获取当前管理员信息
        const admin = await adminAuthService.getCurrentAdmin();
        setState({
          admin,
          isAuthenticated: true,
          isLoading: false,
          error: null,
        });
      } catch (error) {
        // Token 无效，清除状态
        adminAuthService.logout();
        setState(initialState);
      }
    };

    restoreAuth();
  }, []);

  const value: AdminContextValue = {
    ...state,
    login,
    logout,
    clearError,
    refreshAdmin,
  };

  return (
    <AdminContext.Provider value={value}>
      {children}
    </AdminContext.Provider>
  );
};

/**
 * 管理员钱包登录辅助函数
 * 用于在登录页面中处理完整的钱包签名流程
 */
export async function adminWalletLogin(): Promise<void> {
  throw new Error('当前登录方式已改为用户名+密码');
}
