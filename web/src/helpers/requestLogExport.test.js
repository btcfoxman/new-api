import { expect, test } from 'bun:test';
import {
  downloadRequestLogs,
  logQueryParams,
  validLogExportRange,
} from './requestLogExport';

test('export clamps the next month in UTC+8 at second precision', () => {
  for (const [from, to] of [
    ['2024-01-31', '2024-02-29'],
    ['2025-01-31', '2025-02-28'],
    ['2025-02-01', '2025-03-01'],
    ['2025-12-01', '2026-01-01'],
  ]) {
    const start = Date.parse(from + 'T00:12:34+08:00') / 1000;
    const end = Date.parse(to + 'T00:12:34+08:00') / 1000;
    expect(validLogExportRange(start, end)).toBe(true);
    expect(validLogExportRange(start, end + 1)).toBe(false);
    expect(validLogExportRange(end, start)).toBe(false);
  }
  expect(validLogExportRange(NaN, 123)).toBe(false);
  expect(validLogExportRange(123, undefined)).toBe(false);
});

test('list and export share filters without admin fields on self requests', () => {
  const values = {
    username: 'alice',
    channel: '5',
    token_name: 'a&b',
    request_id: 'req#2',
    model_name: 'm_v1',
    logType: 5,
    start_timestamp: new Date(100000),
    end_timestamp: new Date(105999),
  };
  const params = logQueryParams(values, false);
  expect(params).toEqual({
    token_name: 'a&b',
    request_id: 'req#2',
    model_name: 'm_v1',
    type: 5,
    start_timestamp: 100,
    end_timestamp: 105,
  });
  expect(logQueryParams(values, true)).toEqual({
    ...params,
    username: 'alice',
    channel: '5',
  });
});

test('empty, unauthorized and interrupted downloads never create a file', async () => {
  const api = {
    get: async (path) => {
      expect(path).toBe('/api/log/self/export');
      return { status: 204 };
    },
  };
  expect(await downloadRequestLogs(api, false, {})).toBe(false);
  for (const data of [
    new Blob(['{}\n'], { type: 'application/json' }),
    new Blob(['header\nERROR: incomplete export'], { type: 'text/csv' }),
  ]) {
    api.get = async () => ({ status: 200, data });
    await expect(downloadRequestLogs(api, true, {})).rejects.toThrow(
      'Invalid request log export',
    );
  }
});

test('self exports open the HTTPS archive without an authenticated storage request', async () => {
  const url = 'https://files.example.com/history.xlsx?a=b&v=2';
  const response = (payload) => ({
    get: async () => ({
      status: 200,
      data: new Blob([JSON.stringify(payload)], { type: 'application/json' }),
    }),
  });
  const archive = (link) => response({ success: true, data: { archive_url: link } });
  const previous = globalThis.document;
  const clicks = [];
  globalThis.document = {
    createElement: () => ({
      click() {
        clicks.push([this.href, this.referrerPolicy]);
      },
    }),
  };
  try {
    expect(await downloadRequestLogs(archive(url), false, {})).toBe('archive');
    expect(
      await downloadRequestLogs(response({ code: 'log_archive_split' }), false, {}),
    ).toBe('split');
    for (const [link, admin] of [
      [url, true],
      ['javascript:alert(1)', false],
      ['https://user@example.com/file', false],
    ]) {
      await expect(downloadRequestLogs(archive(link), admin, {})).rejects.toThrow();
    }
    expect(clicks).toEqual([[url, 'no-referrer']]);
  } finally {
    if (previous === undefined) delete globalThis.document;
    else globalThis.document = previous;
  }
});
