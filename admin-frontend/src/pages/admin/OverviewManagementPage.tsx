import { useEffect, useState } from 'react'
import AdminLayout from '../../components/admin/AdminLayout'
import { adminOverviewService } from '../../services/adminOverviewService'
import type { AdminOverviewResponse } from '../../types/admin'

export default function OverviewManagementPage() {
  const [data, setData] = useState<AdminOverviewResponse | null>(null)
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    const run = async () => {
      setIsLoading(true)
      setError(null)
      try {
        const resp = await adminOverviewService.getOverview()
        setData(resp)
      } catch (e: unknown) {
        setError(e instanceof Error ? e.message : '加载失败')
      } finally {
        setIsLoading(false)
      }
    }
    run()
  }, [])

  const Card = ({ title, value }: { title: string; value: string | number }) => (
    <div className="p-4 bg-gray-800 border border-gray-700 rounded-lg">
      <div className="text-sm text-gray-400">{title}</div>
      <div className="mt-2 text-2xl font-semibold text-white">{value}</div>
    </div>
  )

  return (
    <AdminLayout>
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <h1 className="text-xl font-semibold text-white">概览</h1>
        </div>

        {error && <div className="text-red-400">{error}</div>}
        {isLoading ? (
          <div className="text-gray-400">加载中...</div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            <Card title="总会员" value={data?.total_users ?? 0} />
            <Card title="今日注册会员" value={data?.today_users ?? 0} />
            <Card title="总充值" value={data?.total_recharge ?? '0.00'} />
            <Card title="今日充值" value={data?.today_recharge ?? '0.00'} />
            <Card title="总提现" value={data?.total_withdraw ?? '0.00'} />
            <Card title="今日提现" value={data?.today_withdraw ?? '0.00'} />
            <Card title="总盈利" value={data?.total_profit ?? '0.00'} />
            <Card title="今日盈利" value={data?.today_profit ?? '0.00'} />
          </div>
        )}
      </div>
    </AdminLayout>
  )
}

