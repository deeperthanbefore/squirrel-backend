/**
 * 管理员相关类型定义
 * 用于后台管理系统的类型安全
 */

/**
 * 管理员信息
 */
export interface AdminInfo {
  id: number;
  username: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

/**
 * 管理员 Nonce 请求
 */
export interface AdminLoginRequest {
  username: string;
  password: string;
}

/**
 * 管理员登录响应
 */
export interface AdminLoginResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  admin: AdminInfo;
}

/**
 * 管理员 Token 刷新响应
 */
export interface AdminTokenRefreshResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
}

/**
 * 管理员修改密码请求
 */
export interface ChangePasswordRequest {
  current_password: string;
  new_password: string;
}

/**
 * 管理员上下文状态
 */
export interface AdminState {
  admin: AdminInfo | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  error: string | null;
}

/**
 * 管理员上下文值
 */
export interface AdminContextValue extends AdminState {
  login: (username: string, password: string) => Promise<void>;
  logout: () => void;
  clearError: () => void;
  refreshAdmin: () => Promise<void>;
}

/**
 * 数据字典项
 */
export interface DataDictionaryItem {
  name: string;
  value: string;
  comment: string | null;
}

/**
 * 数据字典列表响应
 */
export interface DataDictionaryListResponse {
  items: DataDictionaryItem[];
  total: number;
  page: number;
  limit: number;
}

/**
 * 更新数据字典请求
 */
export interface UpdateDataDictionaryRequest {
  value: string;
  rich_text?: boolean;
}

/**
 * 管理员消息项
 */
export interface AdminMessageItem {
  id: number;
  message_category_id: number;
  message_category_name: string;
  title: string;
  content: string;
  language: string;
  updated_at: string;
}

/**
 * 管理员消息列表响应
 */
export interface AdminMessageListResponse {
  items: AdminMessageItem[];
  total: number;
  page: number;
  limit: number;
}

/**
 * 创建消息请求
 */
export interface CreateMessageRequest {
  title: string;
  content: string;
  message_category_id: number;
  language?: string | null;
}

/**
 * 更新消息请求
 */
export interface UpdateMessageRequest {
  title?: string;
  content?: string;
  message_category_id?: number;
  language?: string;
}

/**
 * 消息分类项
 */
export interface MessageCategoryItem {
  id: number;
  name: string;
  language: string;
}

export interface AdminUserItem {
  id: number;
  email: string;
  nickname: string | null;
  referrer_code: string | null;
  referrer_email: string | null;
  wallet_address: string | null;
  rebate_ratio: number;
  rebate_ratio_type: number;
  enable_status: number;
  created_at: string;
  balance: string;
  frozen_balance: string;
  available_balance: string;
}

export interface AdminUserListResponse {
  items: AdminUserItem[];
  total: number;
  page: number;
  limit: number;
}

export interface AdminUserBalanceItem {
  token_address: string | null;
  balance: string;
  frozen_balance: string;
  available_balance: string;
}

export interface AdminRechargeStatistics {
  today_amount: string;
  today_count: number;
  month_amount: string;
  month_count: number;
  total_amount: string;
  total_count: number;
}

export interface AdminRechargeRecordItem {
  id: number;
  user_id: number;
  user_wallet_address: string | null;
  user_email: string | null;
  from_address: string | null;
  to_address: string | null;
  token_symbol: string | null;
  value: string;
  hash: string | null;
  created_at: string;
}

export interface AdminRechargeRecordListResponse {
  items: AdminRechargeRecordItem[];
  total: number;
  page: number;
  limit: number;
  statistics?: AdminRechargeStatistics;
}

export interface CreateUpdateCoinInfoRequest {
  platform_type?: number;
  name: string;
  symbol: string;
  icon_url?: string;
  sort?: number;
  ranking?: number;
}

export interface AdminCoinInfoItem {
  id: number;
  platform_type: number;
  name: string;
  symbol: string;
  icon_url?: string;
  sort?: number;
  ranking?: number;
  created_at: string;
  updated_at: string;
}

export interface AdminCoinInfoListResponse {
  items: AdminCoinInfoItem[];
  total: number;
  page: number;
  page_size: number;
}

export interface AdminWithdrawRecordItem {
  id: number;
  user_id: number;
  user_wallet_address: string | null;
  user_email: string | null;
  address: string;
  value: string;
  poundage: string;
  actual_value: string;
  audit_status?: number | null;
  failed_reason?: string | null;
  arrived_time?: string | null;
  created_at: string;
}

export interface AdminWithdrawRecordListResponse {
  items: AdminWithdrawRecordItem[];
  total: number;
  page: number;
  limit: number;
}

export interface AdminUserStatisticsItem {
  id: number;
  user_id: number;
  user_email: string | null;
  user_nickname: string | null;
  direct_count: number;
  indirect_count: number;
  team_count: number;
  recharge_count: number;
  recharge_total_value: string;
  withdraw_count: number;
  withdraw_total_value: string;
}

export interface AdminUserStatisticsListResponse {
  items: AdminUserStatisticsItem[];
  total: number;
  page: number;
  limit: number;
}

export interface AdminOverviewResponse {
  total_users: number;
  today_users: number;
  total_recharge: string;
  today_recharge: string;
  total_withdraw: string;
  today_withdraw: string;
  total_profit: string;
  today_profit: string;
}

export interface TeamDetailItem {
  level: number;
  email: string;
  total_recharge: string;
}

export interface TeamDetailListResponse {
  items: TeamDetailItem[];
  total: number;
  page: number;
  limit: number;
}

export interface AdminUserStrategyStats {
  today_commission: string;
  today_count: number;
  month_commission: string;
  month_count: number;
  total_commission: string;
  total_count: number;
}

export interface AdminUserStrategyItem {
  id: number;
  email: string;
  platform_type: number;
  symbol: string | null;
  profit_loss: string;
  profit_commission: string;
  averaging_down_status: number;
  strategy_status: number;
  delete_status: number;
  created_at: number;
  updated_at: number;
}

export interface AdminUserStrategyListResponse {
  items: AdminUserStrategyItem[];
  total: number;
  page: number;
  limit: number;
  stats?: AdminUserStrategyStats;
}
