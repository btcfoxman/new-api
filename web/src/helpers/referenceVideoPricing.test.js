import { test, expect } from 'bun:test';
import { isReferenceVideoBilled } from './referenceVideoPricing';

const on = { billing_mode: 'per_second', reference_video: { mode: 'same_output' } };
const record = {
  model_name: 'sd-2-0',
  group_pricing_rule: {
    default: on,
    stable: { billing_mode: 'per_second', reference_video: null },
    official: on,
    output_only: { billing_mode: 'per_second' },
  },
};

test('reference billing badge follows the exact selected pricing group', () => {
  expect(isReferenceVideoBilled(record, 'default')).toBe(true);
  expect(isReferenceVideoBilled(record, 'stable')).toBe(false);
  expect(isReferenceVideoBilled(record, ' Official ')).toBe(true);
  for (const group of ['output_only', 'missing', 'all', undefined]) {
    expect(isReferenceVideoBilled(record, group)).toBe(false);
  }
});

test('legacy names and non-second rules never claim reference billing', () => {
  expect(isReferenceVideoBilled({ ...record, model_name: 'doubao-seedance-2-0-260128' }, 'default')).toBe(false);
  expect(isReferenceVideoBilled({ ...record, group_pricing_rule: { default: { ...on, billing_mode: 'per_call' } } }, 'default')).toBe(false);
  expect(isReferenceVideoBilled(null, 'default')).toBe(false);
  expect(isReferenceVideoBilled({ ...record, model_name: 'happywan' }, 'default')).toBe(true);
});
