#!/usr/bin/env python3
"""Summarise real code changes between the previous commit and HEAD (ignores lastChecked/lastSeen dates).

Prints the summary and writes changed=true/false to $GITHUB_OUTPUT; used to email only meaningful updates.
"""
import json
import os
import subprocess
import sys

PATH = 'data/heartopia-codes.json'


def codes(rev):
    raw = subprocess.run(['git', 'show', f'{rev}:{PATH}'], capture_output=True, text=True, encoding='utf8').stdout
    d = json.loads(raw) if raw.strip() else {}
    out = {}
    for group in ('active', 'expired'):
        for c in d.get(group, []) or []:
            if isinstance(c, dict) and c.get('code'):
                out[c['code']] = (group, c.get('reward', ''), c.get('expires', ''))
    return out


old, new = codes('HEAD~1'), codes('HEAD')
lines = []
for code, (g, reward, expires) in sorted(new.items()):
    if code not in old:
        lines.append(f'+ 新增{"有效" if g == "active" else "过期"}码 {code}（{reward}）')
    else:
        old_g, old_reward, old_expires = old[code]
        if old_g != g:
            lines.append(f'~ {code}：{"有效" if old_g == "active" else "过期"} → {"有效" if g == "active" else "过期"}')
        elif g == 'active':
            if old_reward != reward:
                lines.append(f'~ {code}：奖励更新（{old_reward or "无"} → {reward or "无"}）')
            if old_expires != expires:
                lines.append(f'~ {code}：截止时间更新（{old_expires or "无"} → {expires or "无"}）')
for code in sorted(set(old) - set(new)):
    lines.append(f'- 移除 {code}')
text = '\n'.join(lines)
print(text or 'No code changes (only check dates moved).')
if os.environ.get('GITHUB_OUTPUT'):
    with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf8') as f:
        f.write(f"changed={'true' if lines else 'false'}\n")
if len(sys.argv) > 1:
    open(sys.argv[1], 'w', encoding='utf8').write(text + '\n')
