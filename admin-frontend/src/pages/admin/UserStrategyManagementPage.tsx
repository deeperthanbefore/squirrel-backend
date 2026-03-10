import { useState, useEffect, useCallback } from 'react';
import AdminLayout from '../../components/admin/AdminLayout';
import { adminUserStrategyService } from '../../services/adminUserStrategyService';
import type { AdminUserStrategyItem, AdminUserStrategyStats } from '../../types/admin';

export default function UserStrategyManagementPage() {
  const [items, setItems] = useState<AdminUserStrategyItem[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [limit, setLimit] = useState(10);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [stats, setStats] = useState<AdminUserStrategyStats | null>(null);

  // 筛选状态
  const [filterEmail, setFilterEmail] = useState('');
  const [filterAveragingDownStatus, setFilterAveragingDownStatus] = useState<number | ''>('');
  const [filterStrategyStatus, setFilterStrategyStatus] = useState<number | ''>('');
  const [filterDeleteStatus, setFilterDeleteStatus] = useState<number | ''>('');
  const [filterStartTime, setFilterStartTime] = useState<string>('');
  const [filterEndTime, setFilterEndTime] = useState<string>('');

  // 实际查询条件
  const [activeEmail, setActiveEmail] = useState('');
  const [activeAveragingDownStatus, setActiveAveragingDownStatus] = useState<number | ''>('');
  const [activeStrategyStatus, setActiveStrategyStatus] = useState<number | ''>('');
  const [activeDeleteStatus, setActiveDeleteStatus] = useState<number | ''>('');
  const [activeStartTime, setActiveStartTime] = useState<string>('');
  const [activeEndTime, setActiveEndTime] = useState<string>('');

  const load = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const resp = await adminUserStrategyService.getUserStrategies({
        page,
        limit,
        email: activeEmail.trim() || undefined,
        averaging_down_status: activeAveragingDownStatus !== '' ? Number(activeAveragingDownStatus) : undefined,
        strategy_status: activeStrategyStatus !== '' ? Number(activeStrategyStatus) : undefined,
        delete_status: activeDeleteStatus !== '' ? Number(activeDeleteStatus) : undefined,
        start_time: activeStartTime || undefined,
        end_time: activeEndTime || undefined,
      });
      setItems(resp.items);
      setTotal(resp.total);
      if (resp.stats) {
        setStats(resp.stats);
      }
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : '加载失败');
    } finally {
      setIsLoading(false);
    }
  }, [page, limit, activeEmail, activeAveragingDownStatus, activeStrategyStatus, activeDeleteStatus, activeStartTime, activeEndTime]);

  useEffect(() => { load(); }, [load]);

  const handleSearch = () => {
    setActiveEmail(filterEmail);
    setActiveAveragingDownStatus(filterAveragingDownStatus);
    setActiveStrategyStatus(filterStrategyStatus);
    setActiveDeleteStatus(filterDeleteStatus);
    setActiveStartTime(filterStartTime);
    setActiveEndTime(filterEndTime);
    setPage(1);
  };

  const handleReset = () => {
    setFilterEmail('');
    setFilterAveragingDownStatus('');
    setFilterStrategyStatus('');
    setFilterDeleteStatus('');
    setFilterStartTime('');
    setFilterEndTime('');
    
    setActiveEmail('');
    setActiveAveragingDownStatus('');
    setActiveStrategyStatus('');
    setActiveDeleteStatus('');
    setActiveStartTime('');
    setActiveEndTime('');
    setPage(1);
  };

  // 格式化函数
  const formatPlatform = (type: number) => {
    const map: Record<number, string> = {
      0: '欧易',
      1: '火币',
      2: 'Gate.io',
      3: '币安'
    };
    return map[type] || '未知';
  };

  const formatStatus = (status: number) => {
    const map: Record<number, string> = {
      0: '暂停中',
      1: '已启用',
      2: '已结束'
    };
    return map[status] || '未知';
  };

  const formatAveragingDownStatus = (status: number) => {
    return status === 1 ? '已启用' : '暂停中';
  };

  const formatDeleteStatus = (status: number) => {
    return status === 1 ? '已删除' : '未删除';
  };

  // 辅助函数：将 ISO 时间转换为 datetime-local 输入框需要的格式 (YYYY-MM-DDThh:mm)
  const formatDateForInput = (isoString: string) => {
    if (!isoString) return '';
    try {
      const date = new Date(isoString);
      const offset = date.getTimezoneOffset() * 60000;
      const localDate = new Date(date.getTime() - offset);
      return localDate.toISOString().slice(0, 16);
    } catch (e) {
      return '';
    }
  };

  const totalPages = Math.ceil(total / limit);

  return (
    <AdminLayout title="用户策略管理">
      <div className="space-y-6">
        {/* 统计区域 */}
        <div className="bg-gray-800 p-4 rounded-lg border border-gray-700">
          <div className="grid grid-cols-2 md:grid-cols-3 gap-4">
            <div className="bg-gray-900/40 rounded-md p-3 border border-gray-700">
              <p className="text-sm text-gray-400">今日盈利佣金</p>
              <p className="text-lg font-semibold text-gray-200">{stats ? stats.today_commission : '-'}</p>
              <p className="text-xs text-gray-500">今日盈利笔数：{stats ? stats.today_count : '-'}</p>
            </div>
            <div className="bg-gray-900/40 rounded-md p-3 border border-gray-700">
              <p className="text-sm text-gray-400">本月盈利佣金</p>
              <p className="text-lg font-semibold text-gray-200">{stats ? stats.month_commission : '-'}</p>
              <p className="text-xs text-gray-500">本月盈利笔数：{stats ? stats.month_count : '-'}</p>
            </div>
            <div className="bg-gray-900/40 rounded-md p-3 border border-gray-700">
              <p className="text-sm text-gray-400">总盈利佣金</p>
              <p className="text-lg font-semibold text-gray-200">{stats ? stats.total_commission : '-'}</p>
              <p className="text-xs text-gray-500">总盈利笔数：{stats ? stats.total_count : '-'}</p>
            </div>
          </div>
        </div>

        {/* 筛选区域 */}
        <div className="bg-gray-800 p-4 rounded-lg border border-gray-700">
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-400 mb-1">用户邮箱</label>
              <input
                type="text"
                value={filterEmail}
                onChange={(e) => setFilterEmail(e.target.value)}
                placeholder="搜索邮箱..."
                className="w-full bg-gray-700 border border-gray-600 rounded-md px-3 py-2 text-gray-200 focus:outline-none focus:border-indigo-500"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-400 mb-1">补仓状态</label>
              <select
                value={filterAveragingDownStatus}
                onChange={(e) => setFilterAveragingDownStatus(e.target.value === '' ? '' : Number(e.target.value))}
                className="w-full bg-gray-700 border border-gray-600 rounded-md px-3 py-2 text-gray-200 focus:outline-none focus:border-indigo-500"
              >
                <option value="">全部</option>
                <option value={1}>已启用</option>
                <option value={0}>暂停中</option>
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-400 mb-1">策略状态</label>
              <select
                value={filterStrategyStatus}
                onChange={(e) => setFilterStrategyStatus(e.target.value === '' ? '' : Number(e.target.value))}
                className="w-full bg-gray-700 border border-gray-600 rounded-md px-3 py-2 text-gray-200 focus:outline-none focus:border-indigo-500"
              >
                <option value="">全部</option>
                <option value={1}>已启用</option>
                <option value={0}>暂停中</option>
                <option value={2}>已结束</option>
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-400 mb-1">删除状态</label>
              <select
                value={filterDeleteStatus}
                onChange={(e) => setFilterDeleteStatus(e.target.value === '' ? '' : Number(e.target.value))}
                className="w-full bg-gray-700 border border-gray-600 rounded-md px-3 py-2 text-gray-200 focus:outline-none focus:border-indigo-500"
              >
                <option value="">全部</option>
                <option value={0}>未删除</option>
                <option value={1}>已删除</option>
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-400 mb-1">开始时间</label>
              <input
                type="datetime-local"
                value={formatDateForInput(filterStartTime)}
                onChange={(e) => setFilterStartTime(e.target.value ? new Date(e.target.value).toISOString() : '')}
                className="w-full bg-gray-700 border border-gray-600 rounded-md px-3 py-2 text-gray-200 focus:outline-none focus:border-indigo-500"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-400 mb-1">结束时间</label>
              <input
                type="datetime-local"
                value={formatDateForInput(filterEndTime)}
                onChange={(e) => setFilterEndTime(e.target.value ? new Date(e.target.value).toISOString() : '')}
                className="w-full bg-gray-700 border border-gray-600 rounded-md px-3 py-2 text-gray-200 focus:outline-none focus:border-indigo-500"
              />
            </div>
          </div>
          <div className="mt-4 flex justify-end gap-3">
            <button
              onClick={handleReset}
              className="px-4 py-2 bg-gray-700 text-gray-300 rounded-md hover:bg-gray-600 transition-colors"
            >
              重置
            </button>
            <button
              onClick={handleSearch}
              className="px-4 py-2 bg-indigo-600 text-white rounded-md hover:bg-indigo-500 transition-colors"
            >
              查询
            </button>
          </div>
        </div>

        {/* 列表区域 */}
        {error ? (
          <div className="bg-red-900/50 border border-red-700 text-red-200 p-4 rounded-lg">
            {error}
          </div>
        ) : (
          <div className="bg-gray-800 rounded-lg border border-gray-700 overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-left">
                <thead>
                  <tr className="bg-gray-900/50 border-b border-gray-700">
                    <th className="px-4 py-3 text-gray-400 font-medium">用户邮箱</th>
                    <th className="px-4 py-3 text-gray-400 font-medium">平台类型</th>
                    <th className="px-4 py-3 text-gray-400 font-medium">币种</th>
                    <th className="px-4 py-3 text-gray-400 font-medium">盈亏</th>
                    <th className="px-4 py-3 text-gray-400 font-medium">盈利佣金</th>
                    <th className="px-4 py-3 text-gray-400 font-medium">补仓状态</th>
                    <th className="px-4 py-3 text-gray-400 font-medium">策略状态</th>
                    <th className="px-4 py-3 text-gray-400 font-medium">删除状态</th>
                    <th className="px-4 py-3 text-gray-400 font-medium">更新时间</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-700">
                  {isLoading ? (
                    <tr>
                      <td colSpan={8} className="px-4 py-8 text-center text-gray-400">
                        加载中...
                      </td>
                    </tr>
                  ) : items.length === 0 ? (
                    <tr>
                      <td colSpan={8} className="px-4 py-8 text-center text-gray-400">
                        暂无数据
                      </td>
                    </tr>
                  ) : items.map((item) => (
                    <tr key={item.id} className="hover:bg-gray-700/50 transition-colors">
                      <td className="px-4 py-3 text-gray-300">{item.email}</td>
                      <td className="px-4 py-3 text-gray-300">{formatPlatform(item.platform_type)}</td>
                      <td className="px-4 py-3 text-gray-300">{item.symbol || '-'}</td>
                      <td className={`px-4 py-3 ${Number(item.profit_loss) >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                        {Number(item.profit_loss).toFixed(4)}
                      </td>
                      <td className="px-4 py-3 text-gray-300">
                        {Number(item.profit_commission).toFixed(4)}
                      </td>
                      <td className="px-4 py-3 text-gray-300">{formatAveragingDownStatus(item.averaging_down_status)}</td>
                      <td className="px-4 py-3 text-gray-300">{formatStatus(item.strategy_status)}</td>
                      <td className={`px-4 py-3 ${item.delete_status === 1 ? 'text-red-400' : 'text-gray-300'}`}>
                        {formatDeleteStatus(item.delete_status)}
                      </td>
                      <td className="px-4 py-3 text-gray-400">
                        {new Date(item.updated_at * 1000).toLocaleString()}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            
            {/* 分页 */}
            <div className="flex items-center justify-between p-4 border-t border-gray-700">
              <p className="text-sm text-gray-400">
                共 {total} 条记录，第 {page} / {totalPages || 1} 页
              </p>
              <div className="flex items-center gap-3">
                <select
                  value={limit}
                  onChange={(e) => { setLimit(Number(e.target.value)); setPage(1); }}
                  className="bg-gray-700 border border-gray-600 rounded px-2 py-1 text-gray-200 text-sm focus:outline-none"
                >
                  <option value={10}>10条/页</option>
                  <option value={20}>20条/页</option>
                  <option value={50}>50条/页</option>
                  <option value={100}>100条/页</option>
                </select>
                <div className="flex gap-2">
                  <button
                    onClick={() => setPage(1)}
                    disabled={page === 1}
                    className="px-3 py-1 rounded bg-gray-700 text-gray-200 disabled:opacity-50 text-sm hover:bg-gray-600"
                  >首页</button>
                  <button
                    onClick={() => setPage(p => Math.max(1, p - 1))}
                    disabled={page === 1}
                    className="px-3 py-1 rounded bg-gray-700 text-gray-200 disabled:opacity-50 text-sm hover:bg-gray-600"
                  >上一页</button>
                  <button
                    onClick={() => setPage(p => Math.min(totalPages, p + 1))}
                    disabled={page === totalPages || totalPages === 0}
                    className="px-3 py-1 rounded bg-gray-700 text-gray-200 disabled:opacity-50 text-sm hover:bg-gray-600"
                  >下一页</button>
                  <button
                    onClick={() => setPage(totalPages)}
                    disabled={page === totalPages || totalPages === 0}
                    className="px-3 py-1 rounded bg-gray-700 text-gray-200 disabled:opacity-50 text-sm hover:bg-gray-600"
                  >末页</button>
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    </AdminLayout>
  );
}
