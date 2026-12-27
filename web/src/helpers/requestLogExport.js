import dayjs from 'dayjs';
import utc from 'dayjs/plugin/utc';

dayjs.extend(utc);

export function logQueryParams(values, admin) {
  const { username, channel, logType, start_timestamp, end_timestamp, ...filters } =
    values;
  return {
    ...filters,
    ...(admin ? { username, channel } : {}),
    type: logType,
    start_timestamp: dayjs(start_timestamp).unix(),
    end_timestamp: dayjs(end_timestamp).unix(),
  };
}

export function validLogExportRange(start, end) {
  if (!Number.isInteger(start) || start <= 0 || !Number.isInteger(end) || end < start) {
    return false;
  }
  // Calculate calendar months in UTC+8, even in browsers in other time zones.
  const offset = 8 * 3600;
  const limit = dayjs.utc((start + offset) * 1000).add(1, 'month');
  return end + offset <= limit.unix();
}

export async function downloadRequestLogs(api, admin, params) {
  const path = admin ? '/api/log/export' : '/api/log/self/export';
  const { data, status } = await api.get(path, {
    params,
    responseType: 'blob',
    skipErrorHandler: true,
  });
  if (status === 204) return false;

  // A configured historical export points to the complete, static workbook.
  // Navigate directly so API headers and cookies are not sent to storage.
  if (!admin && data.type.startsWith('application/json')) {
    const result = JSON.parse(await data.text());
    if (result.code === 'log_archive_split') return 'split';
    const url = result.data?.archive_url;
    if (result.success === true && typeof url === 'string') {
      const target = new URL(url);
      if (target.protocol === 'https:' && !target.username && !target.password) {
        const link = document.createElement('a');
        link.href = url;
        link.rel = 'noreferrer noopener';
        link.referrerPolicy = 'no-referrer';
        link.download = '';
        link.click();
        return 'archive';
      }
    }
  }

  // Auth errors can have HTTP 200. Interrupted CSV streams lack the final LF.
  if (!data.type.startsWith('text/csv') || (await data.slice(-1).text()) !== '\n') {
    throw new Error('Invalid request log export');
  }
  const url = URL.createObjectURL(data);
  try {
    const link = document.createElement('a');
    link.href = url;
    link.download = `request-logs-${params.start_timestamp}-${params.end_timestamp}.csv`;
    link.click();
  } finally {
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  return true;
}
