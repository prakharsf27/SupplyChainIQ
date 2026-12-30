import { render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { BacktestPanel } from './BacktestPanel';
import { forecastsApi } from '../services/supplyChainApi';

vi.mock('../services/supplyChainApi', () => ({
  forecastsApi: {
    backtestOptions: vi.fn(),
    backtest: vi.fn(),
  },
}));

describe('BacktestPanel', () => {
  beforeEach(() => {
    vi.resetAllMocks();
    if (!globalThis.ResizeObserver) {
      globalThis.ResizeObserver = class {
        observe() {}
        unobserve() {}
        disconnect() {}
      };
    }
  });

  it('shows loading skeleton and then renders evaluation metrics and baseline comparison', async () => {
    vi.mocked(forecastsApi.backtestOptions).mockResolvedValueOnce({
      categories: ['bed_bath_table', 'health_beauty'],
      horizons: [
        { value: '7d', label: '7 days (1 week)', weeks: 1 },
        { value: '30d', label: '30 days (4 weeks)', weeks: 4 },
        { value: '90d', label: '90 days (13 weeks)', weeks: 13 },
      ],
      cutoffs: [
        {
          cutoff_date: '2018-05-21',
          train_weeks: 91,
          max_eval_weeks: 13,
          supported_horizons: ['7d', '30d', '90d'],
          eval_end_date: '2018-08-20',
        },
      ],
      dataset_span: {
        first_complete_week: '2016-08-29',
        last_complete_week: '2018-08-20',
        excluded_incomplete_weeks: ['2018-08-27', '2018-09-03'],
        excluded_incomplete_rows: 148,
        categories: 74,
        complete_weeks: 104,
        zero_demand_handling: 'Retained as genuine zeros.',
      },
      pooled_backtest_metrics: null,
      champion_reference: {
        champion_model: 'xgboost',
        overall_backtest_4w: { mae: 6.9, rmse: 14.1, wape: 0.2994, bias: -0.9, n_observations: 888 },
        naive_backtest_4w: null,
      },
      seasonality_note: 'Single Black Friday peak in 2017.',
      model_name: 'xgboost',
      baseline_name: 'naive_last_week',
    });

    vi.mocked(forecastsApi.backtest).mockResolvedValueOnce({
      cutoff_date: '2018-05-21',
      horizon_label: '30d',
      horizon_weeks: 4,
      eval_weeks: 4,
      category: null,
      metric_scope: 'all_categories_panel',
      model_name: 'xgboost',
      baseline_name: 'naive_last_week',
      dataset_span: {
        first_complete_week: '2016-08-29',
        last_complete_week: '2018-08-20',
        excluded_incomplete_weeks: ['2018-08-27', '2018-09-03'],
        excluded_incomplete_rows: 148,
        categories: 74,
        complete_weeks: 104,
        zero_demand_handling: 'Retained as genuine zeros.',
      },
      metrics: {
        n_observations: 296,
        n_zero_actuals: 60,
        total_actual: 6000,
        total_predicted: 5900,
        mae: 7.2,
        rmse: 15.1,
        wape: 0.3355,
        mape: 0.71,
        mape_n_nonzero: 236,
        mape_excluded_zeros: 60,
        bias: -0.34,
        normalized_score: 66.45,
        coverage_80: 0.7804,
        baseline_wape: 0.3829,
        wape_improvement_vs_baseline: 0.0474,
      },
      aggregate_weekly_metrics: null,
      overall_model_metrics: null,
      series: [
        {
          week_start_date: '2018-05-21',
          segment: 'train',
          horizon_step: null,
          actual: 1500,
          predicted: null,
          baseline_predicted: null,
          lower_80: null,
          upper_80: null,
          error: null,
          abs_error: null,
          in_interval_80: null,
        },
        {
          week_start_date: '2018-05-28',
          segment: 'eval',
          horizon_step: 1,
          actual: 1480,
          predicted: 1450,
          baseline_predicted: 1500,
          lower_80: 1200,
          upper_80: 1700,
          error: -30,
          abs_error: 30,
          in_interval_80: true,
        },
      ],
      seasonality_note: 'Single Black Friday peak in 2017.',
    });

    render(<BacktestPanel />);
    expect(screen.getByRole('status')).toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getByText('66.5')).toBeInTheDocument();
    });
    expect(screen.getByText(/Derived score — not statistical accuracy/i)).toBeInTheDocument();
    expect(screen.getByText('33.55%')).toBeInTheDocument();
    expect(screen.getByText(/Beats naive by \+4\.74% WAPE/i)).toBeInTheDocument();
    expect(screen.getByText('78.0%')).toBeInTheDocument();
    expect(screen.getByText(/236 used, 60 zero excluded/i)).toBeInTheDocument();
    expect(screen.getByText(/Weekly Forecast Error/i)).toBeInTheDocument();
  });

  it('renders error banner when backtest options fail to load', async () => {
    vi.mocked(forecastsApi.backtestOptions).mockRejectedValueOnce(new Error('Service Unavailable'));

    render(<BacktestPanel />);

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent('Service Unavailable');
    });
  });

  it('renders empty state when no backtest cutoffs exist', async () => {
    vi.mocked(forecastsApi.backtestOptions).mockResolvedValueOnce({
      categories: [],
      horizons: [],
      cutoffs: [],
      dataset_span: {
        first_complete_week: '2016-08-29',
        last_complete_week: '2018-08-20',
        excluded_incomplete_weeks: [],
        excluded_incomplete_rows: 0,
        categories: 0,
        complete_weeks: 0,
        zero_demand_handling: '',
      },
      pooled_backtest_metrics: null,
      champion_reference: null,
      seasonality_note: '',
      model_name: 'xgboost',
      baseline_name: 'naive_last_week',
    });

    render(<BacktestPanel />);

    await waitFor(() => {
      expect(screen.getByText('No backtest artifacts available')).toBeInTheDocument();
    });
  });
});
