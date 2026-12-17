from pathlib import Path
import sys

candidates = [
    Path(r'C:\Users\86157\miniconda3\envs\torch_env\Lib\site-packages'),
]

site = next((p for p in candidates if (p / 'm6anet').exists()), None)
if site is None:
    raise SystemExit('m6anet package not found in expected torch_env site-packages')

changed = []

p = site / 'm6anet' / 'utils' / 'data_utils.py'
s = p.read_text(encoding='utf-8')
old = "        with open(self.data_fpath, 'r') as f:"
new = "        with open(self.data_fpath, 'rb') as f:"
if old in s:
    p.write_text(s.replace(old, new), encoding='utf-8')
    changed.append(str(p))

p = site / 'm6anet' / 'scripts' / 'cross_validate.py'
s = p.read_text(encoding='utf-8')
old = '                final_test_df[selection_criterion].append(test_df)'
new = '                final_test_df[selection_criterion] = final_test_df[selection_criterion] + [test_df]'
if old in s:
    p.write_text(s.replace(old, new), encoding='utf-8')
    changed.append(str(p))

if changed:
    print('Patched:')
    for x in changed:
        print(' ', x)
else:
    print('No patch needed; files already compatible or patch markers not found.')
