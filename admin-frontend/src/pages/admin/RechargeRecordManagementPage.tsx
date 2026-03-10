import { useEffect, useState, useCallback } from 'react'
import AdminLayout from '../../components/admin/AdminLayout'
import { adminRechargeRecordService } from '../../services/adminRechargeRecordService'
import type { AdminRechargeRecordItem, AdminRechargeStatistics } from '../../types/admin'

export default function RechargeRecordManagementPage() {
  const shorten = (v: string | null | undefined) => {
    if (!v) return '-'
    const s = v.trim()
    if (s.length <= 14) return s
    return `${s.slice(0, 8)}...${s.slice(-6)}`
  }
  const [items, setItems] = useState<AdminRechargeRecordItem[]>([])
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(1)
  const [limit, setLimit] = useState(20)
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  
  const [filterEmail, setFilterEmail] = useState('')
  const [startTime, setStartTime] = useState('')
  const [endTime, setEndTime] = useState('')
  
  // Active filters applied on search
  const [activeEmail, setActiveEmail] = useState('')
  const [activeStartTime, setActiveStartTime] = useState('')
  const [activeEndTime, setActiveEndTime] = useState('')

  const [stats, setStats] = useState<AdminRechargeStatistics | null>(null)

  const load = useCallback(async () => {
    setIsLoading(true)
    setError(null)
    try {
      const resp = await adminRechargeRecordService.getRechargeRecords({ 
        page, 
        limit, 
        email: activeEmail || undefined,
        start_time: activeStartTime || undefined,
        end_time: activeEndTime || undefined
      })
      setItems(resp.items)
      setTotal(resp.total)
      if (resp.statistics) {
        setStats(resp.statistics)
      }
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : '加载失败')
    } finally {
      setIsLoading(false)
    }
  }, [page, limit, activeEmail, activeStartTime, activeEndTime])

  useEffect(() => { load() }, [load])

  const handleSearch = () => {
    setActiveEmail(filterEmail)
    setActiveStartTime(startTime)
    setActiveEndTime(endTime)
    setPage(1)
  }
  const handleReset = () => {
    setFilterEmail('')
    setStartTime('')
    setEndTime('')
    setActiveEmail('')
    setActiveStartTime('')
    setActiveEndTime('')
    setPage(1)
  }

  const totalPages = Math.max(1, Math.ceil(total / limit))

  return (
    <AdminLayout>
      <div className="space-y-6">
        <div className="flex flex-col gap-4">
          <div className="flex items-center justify-between">
            <h1 className="text-xl font-semibold text-white">充值记录</h1>
          </div>
          
          {/* Statistics Section */}
          {stats && (
            <div className="bg-gray-800 p-4 rounded-lg border border-gray-700">
              <div className="grid grid-cols-2 md:grid-cols-3 gap-4">
                <div className="bg-gray-900/40 rounded-md p-3 border border-gray-700">
                  <p className="text-sm text-gray-400">今日充值金额</p>
                  <p className="text-lg font-semibold text-gray-200">{stats.today_amount}</p>
                  <p className="text-xs text-gray-500">今日充值笔数：{stats.today_count}</p>
                </div>
                <div className="bg-gray-900/40 rounded-md p-3 border border-gray-700">
                  <p className="text-sm text-gray-400">本月充值金额</p>
                  <p className="text-lg font-semibold text-gray-200">{stats.month_amount}</p>
                  <p className="text-xs text-gray-500">本月充值笔数：{stats.month_count}</p>
                </div>
                <div className="bg-gray-900/40 rounded-md p-3 border border-gray-700">
                  <p className="text-sm text-gray-400">总充值金额</p>
                  <p className="text-lg font-semibold text-gray-200">{stats.total_amount}</p>
                  <p className="text-xs text-gray-500">总充值笔数：{stats.total_count}</p>
                </div>
              </div>
            </div>
          )}

          {/* Search Section */}
          <div className="bg-gray-800 p-4 rounded-lg border border-gray-700 flex flex-wrap gap-4 items-end">
            <div>
              <label className="block text-sm text-gray-400 mb-1">用户邮箱</label>
              <input
                value={filterEmail}
                onChange={(e) => setFilterEmail(e.target.value)}
                placeholder="用户邮箱"
                className="px-3 py-2 bg-gray-700 border border-gray-600 rounded-md text-white w-64"
              />
            </div>
            <div>
              <label className="block text-sm text-gray-400 mb-1">开始时间</label>
              <input
                type="datetime-local"
                value={startTime}
                onChange={(e) => setStartTime(e.target.value)}
                className="px-3 py-2 bg-gray-700 border border-gray-600 rounded-md text-white w-52"
              />
            </div>
            <div>
              <label className="block text-sm text-gray-400 mb-1">结束时间</label>
              <input
                type="datetime-local"
                value={endTime}
                onChange={(e) => setEndTime(e.target.value)}
                className="px-3 py-2 bg-gray-700 border border-gray-600 rounded-md text-white w-52"
              />
            </div>
            <button
              onClick={handleSearch}
              className="px-4 py-2 rounded-md bg-indigo-600 text-white hover:bg-indigo-500 mb-[1px]"
            >查询</button>
            <button
              onClick={handleReset}
              className="px-4 py-2 rounded-md bg-gray-700 text-gray-200 hover:bg-gray-600 mb-[1px]"
            >重置</button>
          </div>
        </div>

        {error && <div className="text-red-400">{error}</div>}
        {isLoading ? (
          <div className="text-gray-400">加载中...</div>
        ) : (
          <div className="bg-gray-800 rounded-lg border border-gray-700">
            <table className="min-w-full divide-y divide-gray-700">
              <thead>
                <tr>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-400">用户邮箱</th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-400">来源地址</th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-400">目标地址</th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-400">合约地址</th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-400">金额</th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-400">哈希</th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-400">创建时间</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-700">
                {items.map((item) => (
                  <tr key={item.id}>
                    <td className="px-4 py-3 text-gray-200">{item.user_email || '-'}</td>
                    <td className="px-4 py-3 text-gray-300">{shorten(item.from_address)}</td>
                    <td className="px-4 py-3 text-gray-300">{shorten(item.to_address)}</td>
                    <td className="px-4 py-3 text-gray-300">{item.token_symbol ?? '-'}</td>
                    <td className="px-4 py-3 text-gray-200">{item.value}</td>
                    <td className="px-4 py-3 text-gray-300 truncate max-w-[240px]">{shorten(item.hash)}</td>
                    <td className="px-4 py-3 text-gray-400">{new Date(item.created_at).toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <div className="flex items-center justify-between p-4">
              <p className="text-sm text-gray-400">共 {total} 条记录，第 {page} / {totalPages} 页</p>
              <div className="flex items-center gap-3">
                <label className="text-sm text-gray-400">每页</label>
                <select
                  value={String(limit)}
                  onChange={(e) => {
                    const next = parseInt(e.target.value)
                    setPage(1)
                    setLimit(next)
                  }}
                  className="px-2 py-2 bg-gray-700 border border-gray-600 rounded-md text-white"
                >
                  {[10, 20, 50, 100].map(n => (
                    <option key={n} value={n}>{n}</option>
                  ))}
                </select>
                <div className="flex gap-2">
                  <button
                    onClick={() => setPage(1)}
                    disabled={page === 1}
                    className={`px-3 py-2 rounded-md ${page === 1 ? 'bg-gray-800 text-gray-600 cursor-not-allowed' : 'bg-gray-700 text-gray-200'}`}
                  >首页</button>
                  <button
                    onClick={() => setPage(p => Math.max(1, p - 1))}
                    disabled={page === 1}
                    className={`px-3 py-2 rounded-md ${page === 1 ? 'bg-gray-800 text-gray-600 cursor-not-allowed' : 'bg-gray-700 text-gray-200'}`}
                  >上一页</button>
                  <button
                    onClick={() => setPage(p => Math.min(totalPages, p + 1))}
                    disabled={page === totalPages}
                    className={`px-3 py-2 rounded-md ${page === totalPages ? 'bg-gray-800 text-gray-600 cursor-not-allowed' : 'bg-gray-700 text-gray-200'}`}
                  >下一页</button>
                  <button
                    onClick={() => setPage(totalPages)}
                    disabled={page === totalPages}
                    className={`px-3 py-2 rounded-md ${page === totalPages ? 'bg-gray-800 text-gray-600 cursor-not-allowed' : 'bg-gray-700 text-gray-200'}`}
                  >末页</button>
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    </AdminLayout>
  )
}
