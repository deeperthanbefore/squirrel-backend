export interface StrategyConfigItem {
  id: number;
  platform_type: number;
  first_position: string;
  name: string | null;
  symbol: string | null;
  initial_position_decline: string | null;
  averaging_down_ratio: string;
  averaging_down_multiple: number;
  upside_ratio: string;
  profit_taking_ratio: string;
  downside_ratio: string;
  decline_type: number;
  max_cycle: number;
  stop_buy_decline: string;
  cycle_entry_decline: string;
  cycle_entry_callback: string;
  max_order: number;
  one_averaging_down: string;
  two_averaging_down: string;
  three_averaging_down: string;
  four_averaging_down: string;
  five_averaging_down: string;
  six_averaging_down: string;
  seven_averaging_down: string;
  eight_averaging_down: string;
  nine_averaging_down: string;
  ten_averaging_down: string;
}

export interface StrategyConfigUpdate {
  platform_type?: number;
  first_position?: number;
  name?: string;
  symbol?: string;
  initial_position_decline?: number;
  averaging_down_ratio?: number;
  averaging_down_multiple?: number;
  upside_ratio?: number;
  profit_taking_ratio?: number;
  downside_ratio?: number;
  decline_type?: number;
  max_cycle?: number;
  stop_buy_decline?: number;
  cycle_entry_decline?: number;
  cycle_entry_callback?: number;
  max_order?: number;
  one_averaging_down?: number;
  two_averaging_down?: number;
  three_averaging_down?: number;
  four_averaging_down?: number;
  five_averaging_down?: number;
  six_averaging_down?: number;
  seven_averaging_down?: number;
  eight_averaging_down?: number;
  nine_averaging_down?: number;
  ten_averaging_down?: number;
}
