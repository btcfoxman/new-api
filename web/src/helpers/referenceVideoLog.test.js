import { test, expect } from 'bun:test';
import { referenceVideoLogView } from './referenceVideoLog';

const money = (quota) => `￥${(quota / 500000).toFixed(6)}`;
const t = (text) => text;
const old = {
  task_id: 'task_original', output_seconds: 4, input_video_seconds: 6,
  pre_consumed_quota: 480000, actual_quota: 1200000, quota_per_second: 120000,
};
const view = (other, type = 2, quota = 720000) =>
  referenceVideoLogView({ type, quota }, other, money, t);

test('existing adjustment rows display only extra seconds at the frozen rate', () => {
  const result = view(old);
  expect(result.segments[0].text).toBe('按秒计费 · 差额补扣');
  expect(result.segments[1].text).toBe('6s × ￥0.240000/s = ￥1.440000');
  expect(result.lines).toContain('输出时长 4s + 可信参考视频时长 6s = 10s');
  expect(result.lines).toContain('实际计费时长 10s − 已预扣时长 4s = 6s');
  expect(result.lines.join('\n')).not.toMatch(/token/i);
});

test('minimum estimate, differences and refunds share the per-second view', () => {
  expect(view({ ...old, pre_consumed_quota: 720000 }, 2, 480000).segments[1].text)
    .toBe('4s × ￥0.240000/s = ￥0.960000');
  const refund = view({ ...old, pre_consumed_quota: 2280000 }, 6, 1080000);
  expect(refund.segments[0].text).toBe('按秒计费 · 差额退款');
  expect(refund.segments[1].text).toBe('9s × ￥0.240000/s = ￥2.160000');
  expect(refund.lines).toContain('实际计费时长 10s − 已预扣时长 19s = -9s');
});

test('precharge and failure refund use reserved seconds, never token mode', () => {
  const reserved = {
    reference_video_billing: true, billing_mode: 'per_second', billing_phase: 'precharge',
    output_seconds: 4, input_video_seconds: 2, quota_per_second: 120000,
  };
  expect(view(reserved).segments[0].text).toBe('按秒计费 · 预扣');
  expect(view(reserved).segments[1].text).toBe('6s × ￥0.240000/s = ￥1.440000');
  expect(view({ ...reserved, billing_phase: 'failure_refund' }, 6).segments[0].text)
    .toBe('按秒计费 · 失败退款');
});

test('fractional verified seconds and already-applied group ratios are preserved', () => {
  const fractional = { ...old, input_video_seconds: 0.5, actual_quota: 540000,
    model_price: 999, group_ratio: 100, user_group_ratio: 100 };
  const result = view(fractional, 2, 60000);
  expect(result.lines).toContain('输出时长 4s + 可信参考视频时长 0.5s = 4.5s');
  expect(result.segments[1].text).toBe('0.5s × ￥0.240000/s = ￥0.120000');
});

test('free models remain per-second without division by zero', () => {
  const result = view({ reference_video_billing: true, output_seconds: 4,
    input_video_seconds: 0, quota_per_second: 0 }, 2, 0);
  expect(result.segments[1].text).toBe('4s × ￥0.000000/s = ￥0.000000');
});

test('ordinary token, per-call and malformed rows retain their existing display', () => {
  for (const row of [null, { task_id: 'task_tokens', model_price: -1 },
    { task_id: 'image', billing_mode: 'per_call' }, { ...old, quota_per_second: NaN },
    { ...old, output_seconds: -1 }, { ...old, input_video_seconds: null }]) {
    expect(view(row)).toBeNull();
  }
  expect(view(old, 5)).toBeNull();
});
