import { useEffect, useState, useCallback } from 'react'
import AdminLayout from '../../components/admin/AdminLayout'
import { adminWithdrawRecordService } from '../../services/adminWithdrawRecordService'
import type { AdminWithdrawRecordItem } from '../../types/admin'

export default function WithdrawRecordManagementPage() {
  const formatAuditStatus = (v: number | null | undefined) => {
    if (v === 0) return '申请中'
    if (v === 1) return '通过'
    if (v === 2) return '未通过'
    return '-'
  }
  const [items, setItems] = useState<AdminWithdrawRecordItem[]>([])
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(1)
  const [limit, setLimit] = useState(20)
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [filterEmail, setFilterEmail] = useState('')
  const [filterAuditStatus, setFilterAuditStatus] = useState<string>('')
  const [startTime, setStartTime] = useState('')
  const [endTime, setEndTime] = useState('')

  // Active filters applied on search
  const [activeFilterEmail, setActiveFilterEmail] = useState('')
  const [activeFilterAuditStatus, setActiveFilterAuditStatus] = useState<string>('')
  const [activeStartTime, setActiveStartTime] = useState('')
  const [activeEndTime, setActiveEndTime] = useState('')

  const load = useCallback(async () => {
    setIsLoading(true)
    setError(null)
    try {
      const resp = await adminWithdrawRecordService.getWithdrawRecords({
        page,
        limit,
        email: activeFilterEmail || undefined,
        audit_status: activeFilterAuditStatus !== '' ? parseInt(activeFilterAuditStatus) : undefined,
        start_time: activeStartTime || undefined,
        end_time: activeEndTime || undefined,
      })
      setItems(resp.items)
      setTotal(resp.total)
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : '加载失败')
    } finally {
      setIsLoading(false)
    }
  }, [page, limit, activeFilterEmail, activeFilterAuditStatus, activeStartTime, activeEndTime])

  useEffect(() => { load() }, [load])

  const handleSearch = () => {
    setActiveFilterEmail(filterEmail)
    setActiveFilterAuditStatus(filterAuditStatus)
    setActiveStartTime(startTime)
    setActiveEndTime(endTime)
    setPage(1)
  }

  const handleReset = () => {
    setFilterEmail('')
    setFilterAuditStatus('')
    setStartTime('')
    setEndTime('')
    setActiveFilterEmail('')
    setActiveFilterAuditStatus('')
    setActiveStartTime('')
    setActiveEndTime('')
    setPage(1)
  }

  const totalPages = Math.max(1, Math.ceil(total / limit))

  return (
    <AdminLayout>
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <h1 className="text-xl font-semibold text-white">提现记录</h1>
        <div className="flex items-center gap-2">
          <input
            value={filterEmail}
            onChange={(e) => setFilterEmail(e.target.value)}
            placeholder="用户邮箱"
            className="px-3 py-2 bg-gray-700 border border-gray-600 rounded-md text-white w-72"
          />
          <input
            type="datetime-local"
            value={startTime}
            onChange={(e) => setStartTime(e.target.value)}
            className="px-3 py-2 bg-gray-700 border border-gray-600 rounded-md text-white"
          />
          <input
            type="datetime-local"
            value={endTime}
            onChange={(e) => setEndTime(e.target.value)}
            className="px-3 py-2 bg-gray-700 border border-gray-600 rounded-md text-white"
          />
          <select
            value={filterAuditStatus}
            onChange={(e) => setFilterAuditStatus(e.target.value)}
            className="px-3 py-2 bg-gray-700 border border-gray-600 rounded-md text-white"
          >
            <option value="">全部状态</option>
            <option value="0">申请中</option>
            <option value="1">通过</option>
            <option value="2">未通过</option>
          </select>
          <button
            onClick={handleSearch}
            className="px-3 py-2 rounded-md bg-indigo-600 text-white"
          >查询</button>
          <button
            onClick={handleReset}
            className="px-3 py-2 rounded-md bg-gray-700 text-gray-200 hover:bg-gray-600"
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
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-400">金额</th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-400">手续费</th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-400">实际到账</th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-400">审核状态</th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-400">失败原因</th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-400">到账时间</th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-400">创建时间</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-700">
                {items.map((item) => (
                  <tr key={item.id}>
                    <td className="px-4 py-3 text-gray-200">{item.user_email || '-'}</td>
                    <td className="px-4 py-3 text-gray-200">{item.value}</td>
                    <td className="px-4 py-3 text-gray-200">{item.poundage}</td>
                    <td className="px-4 py-3 text-gray-200">{item.actual_value}</td>
                    <td className="px-4 py-3 text-gray-300">{formatAuditStatus(item.audit_status ?? null)}</td>
                    <td className="px-4 py-3 text-gray-300">{item.failed_reason ?? '-'}</td>
                    <td className="px-4 py-3 text-gray-400">{item.arrived_time ? new Date(item.arrived_time).toLocaleString() : '-'}</td>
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
