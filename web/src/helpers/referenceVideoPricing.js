// Match the exact model/group contract used by the task billing backend.
// Never inherit default's reference policy into another group.
export const isReferenceVideoBilled = (record, groupName) => {
  const model = String(record?.model_name || '').trim().toLowerCase();
  if (model.startsWith('doubao-seedance-')) return false;
  const group = String(groupName || '').trim().toLowerCase();
  if (!group || group === 'all') return false;
  const rule = record?.group_pricing_rule?.[group];
  return rule?.billing_mode === 'per_second' &&
    rule?.reference_video?.mode === 'same_output';
};
