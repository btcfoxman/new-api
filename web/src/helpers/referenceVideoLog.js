const finite = (value) => typeof value === 'number' && Number.isFinite(value);
const seconds = (value) => Number(value.toFixed(6)).toString();

// quota_per_second already includes the submitted group ratio. Never look up
// current pricing or apply that multiplier again when explaining old charges.
export function referenceVideoLogView(record, other, formatQuota, t) {
  if (![2, 6].includes(record?.type) || !other) return null;
  const legacy = other.task_id && finite(other.pre_consumed_quota) &&
    finite(other.actual_quota) && finite(other.input_video_seconds);
  if (other.reference_video_billing !== true && !legacy) return null;
  const rate = other.quota_per_second;
  const output = other.output_seconds;
  const input = other.input_video_seconds;
  if (![rate, output, input, record.quota].every(finite) ||
      [rate, output, input, record.quota].some((value) => value < 0)) return null;

  const total = output + input;
  const settlement = finite(other.pre_consumed_quota) && finite(other.actual_quota);
  const failureRefund = other.billing_phase === 'failure_refund';
  const action = t(settlement ? (record.type === 6 ? '差额退款' : '差额补扣') :
    failureRefund ? '失败退款' : '预扣');
  const billedSeconds = settlement && rate > 0 ? record.quota / rate : total;
  const unitPrice = `${formatQuota(rate, 6)}/s`;
  const formula = `${seconds(billedSeconds)}s × ${unitPrice} = ${formatQuota(record.quota, 6)}`;
  const lines = [
    t('按秒计费'),
    `${t('输出时长')} ${seconds(output)}s + ${t(settlement ? '可信参考视频时长' : '预估参考视频时长')} ${seconds(input)}s = ${seconds(total)}s`,
  ];
  if (settlement) {
    const pre = other.pre_consumed_quota;
    if (rate > 0) {
      lines.push(`${t('实际计费时长')} ${seconds(total)}s − ${t('已预扣时长')} ${seconds(pre / rate)}s = ${seconds((other.actual_quota - pre) / rate)}s`);
    }
    lines.push(`${t('最终费用')} ${formatQuota(other.actual_quota, 6)} − ${t('已预扣')} ${formatQuota(pre, 6)}`);
  }
  lines.push(`${action}：${formula}`);
  return {
    segments: [
      { text: `${t('按秒计费')} · ${action}`, tone: 'primary' },
      { text: formula, tone: 'secondary' },
    ],
    lines,
  };
}
