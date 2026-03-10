import { useState, useEffect } from 'react';
import AdminLayout from '../../components/admin/AdminLayout';
import { adminCoinInfoService } from '../../services/adminCoinInfoService';
import type { AdminCoinInfoItem, CreateUpdateCoinInfoRequest } from '../../types/admin';

export default function CoinInfoManagementPage() {
  const [items, setItems] = useState<AdminCoinInfoItem[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [loading, setLoading] = useState(false);
  
  // Filter states
  const [filterName, setFilterName] = useState('');
  const [filterPlatform, setFilterPlatform] = useState<number | undefined>(undefined);

  // Active filter states (applied on search)
  const [activeName, setActiveName] = useState('');
  const [activePlatform, setActivePlatform] = useState<number | undefined>(undefined);

  // Modal states
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [editingItem, setEditingItem] = useState<AdminCoinInfoItem | null>(null);
  const [formData, setFormData] = useState<CreateUpdateCoinInfoRequest>({
    platform_type: 0,
    name: '',
    symbol: '',
    icon_url: '',
    sort: 0,
    ranking: 0,
  });
  const [isSaving, setIsSaving] = useState(false);

  const loadData = async () => {
    setLoading(true);
    try {
      const res = await adminCoinInfoService.getList({
        page,
        page_size: pageSize,
        name: activeName || undefined,
        platform_type: activePlatform,
      });
      setItems(res.items);
      setTotal(res.total);
    } catch (error) {
      console.error('Failed to load coin info:', error);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [page, pageSize, activeName, activePlatform]);

  const handleSearch = () => {
    setActiveName(filterName);
    setActivePlatform(filterPlatform);
    setPage(1);
  };

  const handleReset = () => {
    setFilterName('');
    setFilterPlatform(undefined);
    setActiveName('');
    setActivePlatform(undefined);
    setPage(1);
  };

  const handleDelete = async (id: number) => {
    if (!window.confirm('确定要删除该币种吗？')) return;
    try {
      await adminCoinInfoService.delete(id);
      loadData();
    } catch (error) {
      alert('删除失败');
    }
  };

  const openCreateModal = () => {
    setEditingItem(null);
    setFormData({
      platform_type: 0,
      name: '',
      symbol: '',
      icon_url: '',
      sort: 0,
      ranking: 0,
    });
    setIsModalOpen(true);
  };

  const openEditModal = (item: AdminCoinInfoItem) => {
    setEditingItem(item);
    setFormData({
      platform_type: item.platform_type,
      name: item.name,
      symbol: item.symbol,
      icon_url: item.icon_url || '',
      sort: item.sort,
      ranking: item.ranking,
    });
    setIsModalOpen(true);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSaving(true);
    try {
      if (editingItem) {
        await adminCoinInfoService.update(editingItem.id, formData);
      } else {
        await adminCoinInfoService.create(formData);
      }
      setIsModalOpen(false);
      loadData();
    } catch (error) {
      alert('保存失败');
    } finally {
      setIsSaving(false);
    }
  };

  const platformMap: Record<number, string> = {
    0: '欧易',
    1: '火币',
    2: 'Gate.io',
    3: '币安',
  };

  const totalPages = Math.max(1, Math.ceil(total / pageSize));

  return (
    <AdminLayout>
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <h1 className="text-xl font-semibold text-white">币种管理</h1>
          <button
            onClick={openCreateModal}
            className="px-4 py-2 bg-indigo-600 text-white rounded-md hover:bg-indigo-700 focus:outline-none"
          >
            添加币种
          </button>
        </div>

        <div className="bg-gray-800 rounded-lg border border-gray-700">
          {/* Filters */}
          <div className="p-4 border-b border-gray-700 space-y-3">
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-3">
              <div>
                <label className="block text-sm text-gray-400 mb-1">名称</label>
                <input
                  type="text"
                  value={filterName}
                  onChange={(e) => setFilterName(e.target.value)}
                  className="w-full px-3 py-2 bg-gray-700 border border-gray-600 rounded-md text-gray-200"
                  placeholder="输入币种名称"
                />
              </div>
              <div>
                <label className="block text-sm text-gray-400 mb-1">平台类型</label>
                <select
                  value={filterPlatform === undefined ? '' : filterPlatform}
                  onChange={(e) => setFilterPlatform(e.target.value === '' ? undefined : Number(e.target.value))}
                  className="w-full px-3 py-2 bg-gray-700 border border-gray-600 rounded-md text-gray-200"
                >
                  <option value="">全部</option>
                  <option value="0">欧易</option>
                  <option value="1">火币</option>
                  <option value="2">Gate.io</option>
                  <option value="3">币安</option>
                </select>
              </div>
            </div>
            <div className="flex gap-2">
              <button
                onClick={handleSearch}
                className="px-4 py-2 rounded-md bg-indigo-600 text-white hover:bg-indigo-500"
              >
                查询
              </button>
              <button
                onClick={handleReset}
                className="px-4 py-2 rounded-md bg-gray-700 text-gray-200 hover:bg-gray-600"
              >
                重置
              </button>
            </div>
          </div>

          {/* Table */}
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-gray-700">
              <thead>
                <tr>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-400">ID</th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-400">平台</th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-400">名称</th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-400">符号</th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-400">图标</th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-400">排序</th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-400">排名</th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-400">操作</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-700">
                {loading ? (
                  <tr>
                    <td colSpan={8} className="px-4 py-3 text-center text-gray-400">加载中...</td>
                  </tr>
                ) : items.length === 0 ? (
                  <tr>
                    <td colSpan={8} className="px-4 py-3 text-center text-gray-400">暂无数据</td>
                  </tr>
                ) : (
                  items.map((item) => (
                    <tr key={item.id}>
                      <td className="px-4 py-3 text-gray-200">{item.id}</td>
                      <td className="px-4 py-3 text-gray-200">{platformMap[item.platform_type] || item.platform_type}</td>
                      <td className="px-4 py-3 text-gray-200">{item.name}</td>
                      <td className="px-4 py-3 text-gray-300">{item.symbol}</td>
                      <td className="px-4 py-3 text-gray-300">
                        {item.icon_url && <img src={item.icon_url} alt={item.name} className="h-8 w-8 rounded-full" />}
                      </td>
                      <td className="px-4 py-3 text-gray-300">{item.sort}</td>
                      <td className="px-4 py-3 text-gray-300">{item.ranking}</td>
                      <td className="px-4 py-3">
                        <button
                          onClick={() => openEditModal(item)}
                          className="text-indigo-400 hover:text-indigo-300 mr-3"
                        >
                          编辑
                        </button>
                        <button
                          onClick={() => handleDelete(item.id)}
                          className="text-red-400 hover:text-red-300"
                        >
                          删除
                        </button>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>

          {/* Pagination */}
          <div className="flex items-center justify-between p-4 border-t border-gray-700">
            <p className="text-sm text-gray-400">
              共 {total} 条记录，第 {page} / {totalPages} 页
            </p>
            <div className="flex items-center gap-3">
              <label className="text-sm text-gray-400">每页</label>
              <select
                value={pageSize}
                onChange={(e) => { setPageSize(parseInt(e.target.value || '10')); setPage(1); }}
                className="px-2 py-1 bg-gray-700 border border-gray-600 rounded-md text-gray-200"
              >
                <option value={10}>10</option>
                <option value={20}>20</option>
                <option value={50}>50</option>
                <option value={100}>100</option>
              </select>
              <div className="flex items-center gap-2 ml-2">
                <button
                  onClick={() => setPage(1)}
                  disabled={page === 1}
                  className="px-3 py-2 rounded-md bg-gray-700 text-gray-200 disabled:opacity-50 hover:bg-gray-600"
                >
                  首页
                </button>
                <button
                  onClick={() => setPage(p => Math.max(1, p - 1))}
                  disabled={page === 1}
                  className="px-3 py-2 rounded-md bg-gray-700 text-gray-200 disabled:opacity-50 hover:bg-gray-600"
                >
                  上一页
                </button>
                <button
                  onClick={() => setPage(p => Math.min(totalPages, p + 1))}
                  disabled={page === totalPages}
                  className="px-3 py-2 rounded-md bg-gray-700 text-gray-200 disabled:opacity-50 hover:bg-gray-600"
                >
                  下一页
                </button>
                <button
                  onClick={() => setPage(totalPages)}
                  disabled={page === totalPages}
                  className="px-3 py-2 rounded-md bg-gray-700 text-gray-200 disabled:opacity-50 hover:bg-gray-600"
                >
                  末页
                </button>
              </div>
            </div>
          </div>
        </div>

        {/* Modal */}
        {isModalOpen && (
          <div className="fixed inset-0 z-50 flex items-center justify-center bg-black bg-opacity-50">
            <div className="bg-gray-800 rounded-lg p-6 w-full max-w-md border border-gray-700">
              <h2 className="text-xl font-semibold text-white mb-4">
                {editingItem ? '编辑币种' : '添加币种'}
              </h2>
              <form onSubmit={handleSave}>
                <div className="space-y-4">
                  <div>
                    <label className="block text-sm text-gray-400 mb-1">平台类型</label>
                    <select
                      value={formData.platform_type}
                      onChange={(e) => setFormData({ ...formData, platform_type: Number(e.target.value) })}
                      className="w-full px-3 py-2 bg-gray-700 border border-gray-600 rounded-md text-gray-200"
                    >
                      <option value="0">欧易</option>
                      <option value="1">火币</option>
                      <option value="2">Gate.io</option>
                      <option value="3">币安</option>
                    </select>
                  </div>
                  <div>
                    <label className="block text-sm text-gray-400 mb-1">名称</label>
                    <input
                      type="text"
                      required
                      value={formData.name}
                      onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                      className="w-full px-3 py-2 bg-gray-700 border border-gray-600 rounded-md text-gray-200"
                    />
                  </div>
                  <div>
                    <label className="block text-sm text-gray-400 mb-1">符号</label>
                    <input
                      type="text"
                      required
                      value={formData.symbol}
                      onChange={(e) => setFormData({ ...formData, symbol: e.target.value })}
                      className="w-full px-3 py-2 bg-gray-700 border border-gray-600 rounded-md text-gray-200"
                    />
                  </div>
                  <div>
                    <label className="block text-sm text-gray-400 mb-1">图标URL</label>
                    <input
                      type="text"
                      value={formData.icon_url || ''}
                      onChange={(e) => setFormData({ ...formData, icon_url: e.target.value })}
                      className="w-full px-3 py-2 bg-gray-700 border border-gray-600 rounded-md text-gray-200"
                    />
                  </div>
                  <div>
                    <label className="block text-sm text-gray-400 mb-1">排序</label>
                    <input
                      type="number"
                      value={formData.sort || 0}
                      onChange={(e) => setFormData({ ...formData, sort: Number(e.target.value) })}
                      className="w-full px-3 py-2 bg-gray-700 border border-gray-600 rounded-md text-gray-200"
                    />
                  </div>
                  <div>
                    <label className="block text-sm text-gray-400 mb-1">排名</label>
                    <input
                      type="number"
                      value={formData.ranking || 0}
                      onChange={(e) => setFormData({ ...formData, ranking: Number(e.target.value) })}
                      className="w-full px-3 py-2 bg-gray-700 border border-gray-600 rounded-md text-gray-200"
                    />
                  </div>
                </div>
                <div className="flex justify-end gap-3 mt-6">
                  <button
                    type="button"
                    onClick={() => setIsModalOpen(false)}
                    className="px-4 py-2 rounded-md bg-gray-700 text-gray-200 hover:bg-gray-600"
                  >
                    取消
                  </button>
                  <button
                    type="submit"
                    disabled={isSaving}
                    className="px-4 py-2 rounded-md bg-indigo-600 text-white hover:bg-indigo-500 disabled:opacity-50"
                  >
                    {isSaving ? '保存中...' : '保存'}
                  </button>
                </div>
              </form>
            </div>
          </div>
        )}
      </div>
    </AdminLayout>
  );
}
