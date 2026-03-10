import { useState, useEffect, useCallback } from 'react';
import AdminLayout from '../../components/admin/AdminLayout';
import { adminUserService } from '../../services/adminUserService';
import type { AdminUserItem, TeamDetailItem } from '../../types/admin';

export default function UserManagementPage() {
  const [items, setItems] = useState<AdminUserItem[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [limit, setLimit] = useState(10);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [filterEmail, setFilterEmail] = useState('');
  const [filterReferrerEmail, setFilterReferrerEmail] = useState('');
  const [filterNickname, setFilterNickname] = useState('');

  // 实际查询使用的过滤条件（点击查询按钮时更新）
  const [activeEmail, setActiveEmail] = useState('');
  const [activeReferrerEmail, setActiveReferrerEmail] = useState('');
  const [activeNickname, setActiveNickname] = useState('');

  // 编辑相关状态
  const [isEditModalOpen, setIsEditModalOpen] = useState(false);
  const [editingUser, setEditingUser] = useState<AdminUserItem | null>(null);
  const [editRebateRatio, setEditRebateRatio] = useState<string>('');
  const [editRebateType, setEditRebateType] = useState<number>(1);
  const [isSaving, setIsSaving] = useState(false);

  // 团队详情相关状态
  const [isTeamModalOpen, setIsTeamModalOpen] = useState(false);
  const [teamDetails, setTeamDetails] = useState<TeamDetailItem[]>([]);
  const [teamLoading, setTeamLoading] = useState(false);
  const [teamPage, setTeamPage] = useState(1);
  const [teamLimit, setTeamLimit] = useState(10);
  const [teamTotal, setTeamTotal] = useState(0);
  const [currentTeamUserId, setCurrentTeamUserId] = useState<number | null>(null);

  // 积分调整相关状态
  const [isBalanceModalOpen, setIsBalanceModalOpen] = useState(false);
  const [balanceUser, setBalanceUser] = useState<AdminUserItem | null>(null);
  const [balanceOpType, setBalanceOpType] = useState(0); // 0: add, 1: subtract
  const [balanceAmount, setBalanceAmount] = useState('');
  const [balanceRemark, setBalanceRemark] = useState('');
  const [isBalanceSaving, setIsBalanceSaving] = useState(false);


  const load = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const resp = await adminUserService.getUsers({
        page,
        limit,
        email: activeEmail.trim() || undefined,
        referrer_email: activeReferrerEmail.trim() || undefined,
        nickname: activeNickname.trim() || undefined,
      });
      setItems(resp.items);
      setTotal(resp.total);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : '加载失败');
    } finally {
      setIsLoading(false);
    }
  }, [page, limit, activeEmail, activeReferrerEmail, activeNickname]);

  useEffect(() => { load(); }, [load]);

  const formatAddress = (address: string | null) => {
    if (!address) return '-';
    if (address.length <= 10) return address;
    return `${address.substring(0, 6)}...${address.substring(address.length - 4)}`;
  };

  const handleCopyAddress = async (address: string | null) => {
    if (!address) return;
    try {
      await navigator.clipboard.writeText(address);
      alert('钱包地址已复制');
    } catch (err) {
      console.error('复制失败:', err);
    }
  };

  const handleSearch = () => {
    setActiveEmail(filterEmail);
    setActiveReferrerEmail(filterReferrerEmail);
    setActiveNickname(filterNickname);
    setPage(1);
  };

  const handleReset = () => {
    setFilterEmail('');
    setFilterReferrerEmail('');
    setFilterNickname('');
    setActiveEmail('');
    setActiveReferrerEmail('');
    setActiveNickname('');
    setPage(1);
  };

  const openEditModal = (user: AdminUserItem) => {
    setEditingUser(user);
    setEditRebateRatio(String(user.rebate_ratio));
    setEditRebateType(user.rebate_ratio_type);
    setIsEditModalOpen(true);
  };

  const closeEditModal = () => {
    setIsEditModalOpen(false);
    setEditingUser(null);
  };

  const handleSaveUser = async () => {
    if (!editingUser) return;
    setIsSaving(true);
    try {
      await adminUserService.updateUser(editingUser.id, {
        rebate_ratio: parseFloat(editRebateRatio),
        rebate_ratio_type: editRebateType,
      });
      closeEditModal();
      load();
    } catch (e: unknown) {
      alert(e instanceof Error ? e.message : '保存失败');
    } finally {
      setIsSaving(false);
    }
  };

  const loadTeamDetails = async (userId: number, page: number, limit: number) => {
    setTeamLoading(true);
    try {
      const resp = await adminUserService.getTeamDetails(userId, page, limit);
      setTeamDetails(resp.items);
      setTeamTotal(resp.total);
      setTeamPage(resp.page);
      setTeamLimit(resp.limit);
    } catch (e: unknown) {
      alert(e instanceof Error ? e.message : '获取团队详情失败');
    } finally {
      setTeamLoading(false);
    }
  };

  const handleViewTeam = async (userId: number) => {
    setCurrentTeamUserId(userId);
    setTeamPage(1);
    setTeamLimit(10);
    setIsTeamModalOpen(true);
    setTeamDetails([]);
    await loadTeamDetails(userId, 1, 10);
  };

  const openBalanceModal = (user: AdminUserItem) => {
    setBalanceUser(user);
    setBalanceOpType(0);
    setBalanceAmount('');
    setBalanceRemark('');
    setIsBalanceModalOpen(true);
  };

  const closeBalanceModal = () => {
    setIsBalanceModalOpen(false);
    setBalanceUser(null);
  };

  const handleSaveBalance = async () => {
    if (!balanceUser || !balanceAmount) return;
    setIsBalanceSaving(true);
    try {
      await adminUserService.adjustUserBalance(balanceUser.id, {
        operation_type: balanceOpType,
        amount: balanceAmount,
        remark: balanceRemark,
      });
      alert('调整成功');
      closeBalanceModal();
      load(); // Reload to update balance
    } catch (e: unknown) {
      alert(e instanceof Error ? e.message : '调整失败');
    } finally {
      setIsBalanceSaving(false);
    }
  };

  const handleToggleStatus = async (user: AdminUserItem) => {
    const newStatus = user.enable_status === 1 ? 0 : 1;
    try {
      await adminUserService.updateUser(user.id, {
        enable_status: newStatus,
      });
      // Optimistically update the UI or reload
      setItems(items.map(item => 
        item.id === user.id ? { ...item, enable_status: newStatus } : item
      ));
    } catch (e: unknown) {
      alert(e instanceof Error ? e.message : '状态修改失败');
    }
  };

  const totalPages = Math.max(1, Math.ceil(total / limit));

  const formatRebateType = (t: number) => (t === 1 ? '系统' : '用户');

  const formatAmount6 = (val: string | null) => {
    if (!val) return '0.000000';
    const s = String(val);
    const parts = s.split('.');
    const int = parts[0] || '0';
    const fracRaw = parts[1] || '';
    const frac = (fracRaw + '000000').slice(0, 6);
    return `${int}.${frac}`;
  };

  return (
    <AdminLayout>
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <h1 className="text-xl font-semibold text-white">用户管理</h1>
        </div>

        {error && <div className="text-red-400">{error}</div>}
        {isLoading ? (
          <div className="text-gray-400">加载中...</div>
        ) : (
          <div className="bg-gray-800 rounded-lg border border-gray-700">
            <div className="p-4 border-b border-gray-700 space-y-3">
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-3">
                <div>
                  <label className="block text-sm text-gray-400 mb-1">邮箱</label>
                  <input
                    value={filterEmail}
                    onChange={(e) => setFilterEmail(e.target.value)}
                    placeholder="支持模糊查询"
                    className="w-full px-3 py-2 bg-gray-700 border border-gray-600 rounded-md text-gray-200"
                  />
                </div>
                <div>
                  <label className="block text-sm text-gray-400 mb-1">推荐人邮箱</label>
                  <input
                    value={filterReferrerEmail}
                    onChange={(e) => setFilterReferrerEmail(e.target.value)}
                    placeholder="支持模糊查询"
                    className="w-full px-3 py-2 bg-gray-700 border border-gray-600 rounded-md text-gray-200"
                  />
                </div>
                <div>
                  <label className="block text-sm text-gray-400 mb-1">昵称</label>
                  <input
                    value={filterNickname}
                    onChange={(e) => setFilterNickname(e.target.value)}
                    placeholder="支持模糊查询"
                    className="w-full px-3 py-2 bg-gray-700 border border-gray-600 rounded-md text-gray-200"
                  />
                </div>
              </div>
              <div className="flex gap-2">
                <button
                  onClick={handleSearch}
                  className="px-4 py-2 rounded-md bg-indigo-600 text-white"
                >查询</button>
                <button
                  onClick={handleReset}
                  className="px-4 py-2 rounded-md bg-gray-700 text-gray-200"
                >重置</button>
              </div>
            </div>
            <table className="min-w-full divide-y divide-gray-700">
                <thead>
                  <tr>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-400">邮箱</th>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-400">昵称</th>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-400">推荐人邮箱</th>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-400">推荐码</th>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-400">钱包地址</th>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-400">返佣比例%</th>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-400">返佣类型</th>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-400">状态</th>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-400">可用余额</th>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-400">创建时间</th>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-400">操作</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-700">
                  {items.map((item) => (
                    <tr key={item.id}>
                      <td className="px-4 py-3 text-gray-200">{item.email}</td>
                      <td className="px-4 py-3 text-gray-300">{item.nickname || '-'}</td>
                      <td className="px-4 py-3 text-gray-300">{item.referrer_email || '-'}</td>
                      <td className="px-4 py-3 text-gray-300">{item.referrer_code || '-'}</td>
                      <td 
                        className="px-4 py-3 text-gray-300 cursor-pointer hover:text-white"
                        onClick={() => handleCopyAddress(item.wallet_address)}
                        title="点击复制完整地址"
                      >
                        {formatAddress(item.wallet_address)}
                      </td>
                      <td className="px-4 py-3 text-gray-300">{item.rebate_ratio}</td>
                      <td className="px-4 py-3 text-gray-300">{formatRebateType(item.rebate_ratio_type)}</td>
                      <td className="px-4 py-3">
                        <button
                          onClick={() => handleToggleStatus(item)}
                          className={`relative inline-flex h-6 w-11 items-center rounded-full transition-colors focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:ring-offset-2 ${
                            item.enable_status === 1 ? 'bg-indigo-600' : 'bg-gray-600'
                          }`}
                        >
                          <span
                            className={`${
                              item.enable_status === 1 ? 'translate-x-6' : 'translate-x-1'
                            } inline-block h-4 w-4 transform rounded-full bg-white transition-transform`}
                          />
                        </button>
                      </td>
                      <td className="px-4 py-3 text-gray-300">{formatAmount6(item.available_balance)}</td>
                      <td className="px-4 py-3 text-gray-400">{new Date(item.created_at).toLocaleString()}</td>
                      <td className="px-4 py-3 flex items-center gap-3">
                        <button
                          onClick={() => openEditModal(item)}
                          className="text-indigo-400 hover:text-indigo-300"
                        >编辑</button>
                        <button
                          onClick={() => handleViewTeam(item.id)}
                          className="text-teal-400 hover:text-teal-300"
                        >团队详情</button>
                        <button
                          onClick={() => openBalanceModal(item)}
                          className="text-yellow-400 hover:text-yellow-300"
                        >积分</button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            <div className="flex items-center justify-between p-4">
              <p className="text-sm text-gray-400">共 {total} 条记录，第 {page} / {totalPages} 页</p>
              <div className="flex items-center gap-3">
                <label className="text-sm text-gray-400">每页</label>
                <select
                  value={limit}
                  onChange={(e) => { setLimit(parseInt(e.target.value || '10')); setPage(1); }}
                  className="px-2 py-1 bg-gray-700 border border-gray-600 rounded-md text-gray-200"
                >
                  <option value={10}>10</option>
                  <option value={20}>20</option>
                  <option value={50}>50</option>
                  <option value={100}>100</option>
                </select>
                <div className="flex items-center gap-2 ml-2">
                  <button onClick={() => setPage(1)} disabled={page === 1} className="px-3 py-2 rounded-md bg-gray-700 text-gray-200 disabled:opacity-50">首页</button>
                  <button onClick={() => setPage(p => Math.max(1, p - 1))} disabled={page === 1} className="px-3 py-2 rounded-md bg-gray-700 text-gray-200 disabled:opacity-50">上一页</button>
                  <button onClick={() => setPage(p => Math.min(totalPages, p + 1))} disabled={page === totalPages} className="px-3 py-2 rounded-md bg-gray-700 text-gray-200 disabled:opacity-50">下一页</button>
                  <button onClick={() => setPage(totalPages)} disabled={page === totalPages} className="px-3 py-2 rounded-md bg-gray-700 text-gray-200 disabled:opacity-50">末页</button>
                </div>
              </div>
            </div>
          </div>
        )}
      </div>

      {isEditModalOpen && editingUser && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black bg-opacity-50">
          <div className="bg-gray-800 rounded-lg p-6 w-full max-w-md border border-gray-700">
            <h2 className="text-xl font-semibold text-white mb-4">修改用户信息</h2>
            <div className="space-y-4">
              <div>
                <label className="block text-sm text-gray-400 mb-1">邮箱</label>
                <div className="text-gray-200">{editingUser.email}</div>
              </div>
              <div>
                <label className="block text-sm text-gray-400 mb-1">返佣比例 (%)</label>
                <input
                  type="number"
                  step="0.01"
                  value={editRebateRatio}
                  onChange={(e) => setEditRebateRatio(e.target.value)}
                  className="w-full px-3 py-2 bg-gray-700 border border-gray-600 rounded-md text-gray-200"
                />
              </div>
              <div>
                <label className="block text-sm text-gray-400 mb-1">返佣比例类型</label>
                <select
                  value={editRebateType}
                  onChange={(e) => setEditRebateType(parseInt(e.target.value))}
                  className="w-full px-3 py-2 bg-gray-700 border border-gray-600 rounded-md text-gray-200"
                >
                  <option value={0}>用户</option>
                  <option value={1}>系统</option>
                </select>
              </div>
            </div>
            <div className="flex justify-end gap-3 mt-6">
              <button
                onClick={closeEditModal}
                className="px-4 py-2 rounded-md bg-gray-700 text-gray-200 hover:bg-gray-600"
              >取消</button>
              <button
                onClick={handleSaveUser}
                disabled={isSaving}
                className="px-4 py-2 rounded-md bg-indigo-600 text-white hover:bg-indigo-500 disabled:opacity-50"
              >
                {isSaving ? '保存中...' : '保存'}
              </button>
            </div>
          </div>
        </div>
      )}

      {isBalanceModalOpen && balanceUser && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black bg-opacity-50">
          <div className="bg-gray-800 rounded-lg p-6 w-full max-w-md border border-gray-700">
            <h2 className="text-xl font-semibold text-white mb-4">积分调整 - {balanceUser.email}</h2>
            <div className="space-y-4">
              <div>
                <label className="block text-sm text-gray-400 mb-1">操作类型</label>
                <div className="flex gap-4">
                  <label className="flex items-center text-gray-200 cursor-pointer">
                    <input
                      type="radio"
                      name="opType"
                      checked={balanceOpType === 0}
                      onChange={() => setBalanceOpType(0)}
                      className="mr-2"
                    />
                    增加
                  </label>
                  <label className="flex items-center text-gray-200 cursor-pointer">
                    <input
                      type="radio"
                      name="opType"
                      checked={balanceOpType === 1}
                      onChange={() => setBalanceOpType(1)}
                      className="mr-2"
                    />
                    减少
                  </label>
                </div>
              </div>
              <div>
                <label className="block text-sm text-gray-400 mb-1">金额</label>
                <input
                  type="number"
                  step="0.000001"
                  value={balanceAmount}
                  onChange={(e) => setBalanceAmount(e.target.value)}
                  placeholder="请输入金额"
                  className="w-full px-3 py-2 bg-gray-700 border border-gray-600 rounded-md text-gray-200"
                />
              </div>
              <div>
                <label className="block text-sm text-gray-400 mb-1">备注</label>
                <textarea
                  value={balanceRemark}
                  onChange={(e) => setBalanceRemark(e.target.value)}
                  placeholder="请输入备注（可选）"
                  className="w-full px-3 py-2 bg-gray-700 border border-gray-600 rounded-md text-gray-200"
                  rows={3}
                />
              </div>
            </div>
            <div className="flex justify-end gap-3 mt-6">
              <button
                onClick={closeBalanceModal}
                className="px-4 py-2 bg-gray-600 hover:bg-gray-500 text-white rounded-md"
              >取消</button>
              <button
                onClick={handleSaveBalance}
                disabled={isBalanceSaving}
                className="px-4 py-2 bg-yellow-600 hover:bg-yellow-500 text-white rounded-md disabled:opacity-50"
              >
                {isBalanceSaving ? '保存中...' : '保存'}
              </button>
            </div>
          </div>
        </div>
      )}

      {isTeamModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black bg-opacity-50">
          <div className="bg-gray-800 rounded-lg p-6 w-full max-w-2xl border border-gray-700 max-h-[80vh] flex flex-col">
            <h2 className="text-xl font-semibold text-white mb-4">团队详情</h2>
            
            <div className="flex-1 overflow-y-auto min-h-0">
              {teamLoading ? (
                <div className="text-gray-400 text-center py-4">加载中...</div>
              ) : teamDetails.length === 0 ? (
                <div className="text-gray-400 text-center py-4">暂无数据</div>
              ) : (
                <table className="w-full text-left">
                  <thead>
                    <tr className="border-b border-gray-700">
                      <th className="px-4 py-2 text-gray-400 font-medium">团队层级</th>
                      <th className="px-4 py-2 text-gray-400 font-medium">用户邮箱</th>
                      <th className="px-4 py-2 text-gray-400 font-medium">充值总额</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-700">
                    {teamDetails.map((item, index) => (
                      <tr key={index}>
                        <td className="px-4 py-2 text-gray-300">{item.level}</td>
                        <td className="px-4 py-2 text-gray-300">{item.email}</td>
                        <td className="px-4 py-2 text-gray-300">{item.total_recharge}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>

            <div className="flex items-center justify-between p-4 border-t border-gray-700">
              <p className="text-sm text-gray-400">共 {teamTotal} 条记录，第 {teamPage} / {Math.ceil(teamTotal / teamLimit)} 页</p>
              <div className="flex items-center gap-2">
                 <button 
                   onClick={() => currentTeamUserId && loadTeamDetails(currentTeamUserId, Math.max(1, teamPage - 1), teamLimit)} 
                   disabled={teamPage === 1 || teamLoading}
                   className="px-3 py-1 rounded-md bg-gray-700 text-gray-200 disabled:opacity-50 text-sm"
                 >上一页</button>
                 <button 
                   onClick={() => currentTeamUserId && loadTeamDetails(currentTeamUserId, Math.min(Math.ceil(teamTotal / teamLimit), teamPage + 1), teamLimit)} 
                   disabled={teamPage >= Math.ceil(teamTotal / teamLimit) || teamLoading}
                   className="px-3 py-1 rounded-md bg-gray-700 text-gray-200 disabled:opacity-50 text-sm"
                 >下一页</button>
              </div>
            </div>

            <div className="flex justify-end pt-4 border-t border-gray-700">
              <button
                onClick={() => setIsTeamModalOpen(false)}
                className="px-4 py-2 rounded-md bg-gray-700 text-gray-200 hover:bg-gray-600"
              >关闭</button>
            </div>
          </div>
        </div>
      )}
    </AdminLayout>
  );
}
