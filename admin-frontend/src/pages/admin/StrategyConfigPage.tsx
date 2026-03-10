import { useState, useEffect } from 'react';
import AdminLayout from '../../components/admin/AdminLayout';
import { strategyConfigService } from '../../services/strategyConfigService';
import type { StrategyConfigItem, StrategyConfigUpdate } from '../../types/strategyConfig';

export default function StrategyConfigPage() {
  const [config, setConfig] = useState<StrategyConfigItem | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Form state
  const [formData, setFormData] = useState<StrategyConfigUpdate>({});

  useEffect(() => {
    loadConfig();
  }, []);

  const loadConfig = async () => {
    setIsLoading(true);
    try {
      const data = await strategyConfigService.getConfig();
      setConfig(data);
      // Initialize form data
      setFormData({
        platform_type: data.platform_type,
        first_position: parseFloat(data.first_position),
        name: data.name || '',
        symbol: data.symbol || '',
        initial_position_decline: data.initial_position_decline ? parseFloat(data.initial_position_decline) : undefined,
        averaging_down_ratio: parseFloat(data.averaging_down_ratio),
        averaging_down_multiple: data.averaging_down_multiple,
        upside_ratio: parseFloat(data.upside_ratio),
        profit_taking_ratio: parseFloat(data.profit_taking_ratio),
        downside_ratio: parseFloat(data.downside_ratio),
        decline_type: data.decline_type,
        max_cycle: data.max_cycle,
        stop_buy_decline: parseFloat(data.stop_buy_decline),
        cycle_entry_decline: parseFloat(data.cycle_entry_decline),
        cycle_entry_callback: parseFloat(data.cycle_entry_callback),
        max_order: data.max_order,
        one_averaging_down: parseFloat(data.one_averaging_down),
        two_averaging_down: parseFloat(data.two_averaging_down),
        three_averaging_down: parseFloat(data.three_averaging_down),
        four_averaging_down: parseFloat(data.four_averaging_down),
        five_averaging_down: parseFloat(data.five_averaging_down),
        six_averaging_down: parseFloat(data.six_averaging_down),
        seven_averaging_down: parseFloat(data.seven_averaging_down),
        eight_averaging_down: parseFloat(data.eight_averaging_down),
        nine_averaging_down: parseFloat(data.nine_averaging_down),
        ten_averaging_down: parseFloat(data.ten_averaging_down),
      });
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : '加载配置失败');
    } finally {
      setIsLoading(false);
    }
  };

  const handleInputChange = (field: keyof StrategyConfigUpdate, value: string | number) => {
    setFormData(prev => ({
      ...prev,
      [field]: value
    }));
  };

  const handleSave = async () => {
    setIsSaving(true);
    try {
      await strategyConfigService.updateConfig(formData);
      alert('保存成功');
      loadConfig(); // Reload to ensure sync
    } catch (e: unknown) {
      alert(e instanceof Error ? e.message : '保存失败');
    } finally {
      setIsSaving(false);
    }
  };

  if (isLoading && !config) {
    return (
      <AdminLayout>
        <div className="text-gray-400">加载中...</div>
      </AdminLayout>
    );
  }

  if (error) {
    return (
      <AdminLayout>
        <div className="text-red-400">{error}</div>
      </AdminLayout>
    );
  }

  return (
    <AdminLayout>
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <h1 className="text-xl font-semibold text-white">策略配置</h1>
          <button
            onClick={handleSave}
            disabled={isSaving}
            className="px-4 py-2 rounded-md bg-indigo-600 text-white hover:bg-indigo-500 disabled:opacity-50"
          >
            {isSaving ? '保存中...' : '保存修改'}
          </button>
        </div>

        <div className="bg-gray-800 rounded-lg border border-gray-700 p-6 space-y-8">
          {/* 基础配置 */}
          <section>
            <h2 className="text-lg font-medium text-white mb-4 border-b border-gray-700 pb-2">基础配置</h2>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
              <FormItem label="名称">
                <input
                  type="text"
                  value={formData.name || ''}
                  onChange={(e) => handleInputChange('name', e.target.value)}
                  className="w-full px-3 py-2 bg-gray-700 border border-gray-600 rounded-md text-gray-200"
                />
              </FormItem>
              <FormItem label="币种符号">
                <input
                  type="text"
                  value={formData.symbol || ''}
                  onChange={(e) => handleInputChange('symbol', e.target.value)}
                  className="w-full px-3 py-2 bg-gray-700 border border-gray-600 rounded-md text-gray-200"
                />
              </FormItem>
              <FormItem label="平台类型">
                <select
                  value={formData.platform_type}
                  onChange={(e) => handleInputChange('platform_type', parseInt(e.target.value))}
                  className="w-full px-3 py-2 bg-gray-700 border border-gray-600 rounded-md text-gray-200"
                >
                  <option value={0}>欧易</option>
                  <option value={1}>火币</option>
                  <option value={2}>Gate.io</option>
                  <option value={3}>币安</option>
                </select>
              </FormItem>
            </div>
          </section>

          {/* 仓位与交易参数 */}
          <section>
            <h2 className="text-lg font-medium text-white mb-4 border-b border-gray-700 pb-2">仓位与交易参数</h2>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
              <FormItem label="首单仓位">
                <input
                  type="number"
                  step="0.01"
                  value={formData.first_position}
                  onChange={(e) => handleInputChange('first_position', parseFloat(e.target.value))}
                  className="w-full px-3 py-2 bg-gray-700 border border-gray-600 rounded-md text-gray-200"
                />
              </FormItem>
              {/* <FormItem label="初始建仓跌幅 (%)">
                <input
                  type="number"
                  step="0.01"
                  value={formData.initial_position_decline}
                  onChange={(e) => handleInputChange('initial_position_decline', parseFloat(e.target.value))}
                  className="w-full px-3 py-2 bg-gray-700 border border-gray-600 rounded-md text-gray-200"
                />
              </FormItem> */}
              <FormItem label="最大做单数">
                <input
                  type="number"
                  value={formData.max_order}
                  onChange={(e) => handleInputChange('max_order', parseInt(e.target.value))}
                  className="w-full px-3 py-2 bg-gray-700 border border-gray-600 rounded-md text-gray-200"
                />
              </FormItem>
              <FormItem label="补仓金额倍数">
                <input
                  type="number"
                  value={formData.averaging_down_multiple}
                  onChange={(e) => handleInputChange('averaging_down_multiple', parseInt(e.target.value))}
                  className="w-full px-3 py-2 bg-gray-700 border border-gray-600 rounded-md text-gray-200"
                />
              </FormItem>
              <FormItem label="补仓增幅 (%)">
                <input
                  type="number"
                  step="0.01"
                  value={formData.averaging_down_ratio}
                  onChange={(e) => handleInputChange('averaging_down_ratio', parseFloat(e.target.value))}
                  className="w-full px-3 py-2 bg-gray-700 border border-gray-600 rounded-md text-gray-200"
                />
              </FormItem>
              <FormItem label="停止买入跌幅 (%)">
                <input
                  type="number"
                  step="0.01"
                  value={formData.stop_buy_decline}
                  onChange={(e) => handleInputChange('stop_buy_decline', parseFloat(e.target.value))}
                  className="w-full px-3 py-2 bg-gray-700 border border-gray-600 rounded-md text-gray-200"
                />
              </FormItem>
            </div>
          </section>

          {/* 止盈止损配置 */}
          <section>
            <h2 className="text-lg font-medium text-white mb-4 border-b border-gray-700 pb-2">止盈止损配置</h2>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
              <FormItem label="止盈比例 (%)">
                <input
                  type="number"
                  step="0.01"
                  value={formData.profit_taking_ratio}
                  onChange={(e) => handleInputChange('profit_taking_ratio', parseFloat(e.target.value))}
                  className="w-full px-3 py-2 bg-gray-700 border border-gray-600 rounded-md text-gray-200"
                />
              </FormItem>
              <FormItem label="上调比例 (%)">
                <input
                  type="number"
                  step="0.01"
                  value={formData.upside_ratio}
                  onChange={(e) => handleInputChange('upside_ratio', parseFloat(e.target.value))}
                  className="w-full px-3 py-2 bg-gray-700 border border-gray-600 rounded-md text-gray-200"
                />
              </FormItem>
              <FormItem label="下调比例 (%)">
                <input
                  type="number"
                  step="0.01"
                  value={formData.downside_ratio}
                  onChange={(e) => handleInputChange('downside_ratio', parseFloat(e.target.value))}
                  className="w-full px-3 py-2 bg-gray-700 border border-gray-600 rounded-md text-gray-200"
                />
              </FormItem>
            </div>
          </section>

          {/* 循环策略配置 */}
          <section>
            <h2 className="text-lg font-medium text-white mb-4 border-b border-gray-700 pb-2">循环策略配置</h2>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
              <FormItem label="跌幅类型">
                <select
                  value={formData.decline_type}
                  onChange={(e) => handleInputChange('decline_type', parseInt(e.target.value))}
                  className="w-full px-3 py-2 bg-gray-700 border border-gray-600 rounded-md text-gray-200"
                >
                  <option value={0}>循环</option>
                  <option value={1}>单次</option>
                </select>
              </FormItem>
              <FormItem label="最大循环次数">
                <input
                  type="number"
                  value={formData.max_cycle}
                  onChange={(e) => handleInputChange('max_cycle', parseInt(e.target.value))}
                  className="w-full px-3 py-2 bg-gray-700 border border-gray-600 rounded-md text-gray-200"
                />
              </FormItem>
              <FormItem label="循环入单跌幅 (%)">
                <input
                  type="number"
                  step="0.01"
                  value={formData.cycle_entry_decline}
                  onChange={(e) => handleInputChange('cycle_entry_decline', parseFloat(e.target.value))}
                  className="w-full px-3 py-2 bg-gray-700 border border-gray-600 rounded-md text-gray-200"
                />
              </FormItem>
              <FormItem label="循环入单回调 (%)">
                <input
                  type="number"
                  step="0.01"
                  value={formData.cycle_entry_callback}
                  onChange={(e) => handleInputChange('cycle_entry_callback', parseFloat(e.target.value))}
                  className="w-full px-3 py-2 bg-gray-700 border border-gray-600 rounded-md text-gray-200"
                />
              </FormItem>
            </div>
          </section>

          {/* 补仓跌幅配置 */}
          <section>
            <h2 className="text-lg font-medium text-white mb-4 border-b border-gray-700 pb-2">补仓跌幅配置 (%)</h2>
            <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-6">
              {[
                { k: 'one_averaging_down', l: '第1次' },
                { k: 'two_averaging_down', l: '第2次' },
                { k: 'three_averaging_down', l: '第3次' },
                { k: 'four_averaging_down', l: '第4次' },
                { k: 'five_averaging_down', l: '第5次' },
                { k: 'six_averaging_down', l: '第6次' },
                { k: 'seven_averaging_down', l: '第7次' },
                { k: 'eight_averaging_down', l: '第8次' },
                { k: 'nine_averaging_down', l: '第9次' },
                { k: 'ten_averaging_down', l: '第10次' },
              ].map((item) => (
                <FormItem key={item.k} label={item.l}>
                  <input
                    type="number"
                    step="0.01"
                    value={formData[item.k as keyof StrategyConfigUpdate] as number}
                    onChange={(e) => handleInputChange(item.k as keyof StrategyConfigUpdate, parseFloat(e.target.value))}
                    className="w-full px-3 py-2 bg-gray-700 border border-gray-600 rounded-md text-gray-200"
                  />
                </FormItem>
              ))}
            </div>
          </section>
        </div>
      </div>
    </AdminLayout>
  );
}

function FormItem({ label, children }: { label: string, children: React.ReactNode }) {
  return (
    <div>
      <label className="block text-sm text-gray-400 mb-1">{label}</label>
      {children}
    </div>
  );
}
