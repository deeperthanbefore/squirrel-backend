import { adminApiClient } from './adminApiClient';
import type { StrategyConfigItem, StrategyConfigUpdate } from '../types/strategyConfig';

class StrategyConfigService {
  async getConfig(): Promise<StrategyConfigItem> {
    return adminApiClient.get<StrategyConfigItem>('/admin/strategy-config');
  }

  async updateConfig(data: StrategyConfigUpdate): Promise<StrategyConfigItem> {
    return adminApiClient.put<StrategyConfigItem>('/admin/strategy-config', data);
  }
}

export const strategyConfigService = new StrategyConfigService();
